"""No live GitHub access. The optional pinned Windows binary only sees loopback fixtures."""
import hashlib
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from interview_forge.services import github_mcp as mcp

EXE = Path(__file__).resolve().parents[1] / "output/github-space/bin/github-mcp-server.exe"
PIN = "45b2c613d9dc1fc333973b7e89808c983d892e344891b50b205a34de4965d5bf"
TOKEN = "ghu_synthetic_" + secrets.token_hex(12)
BASE = {"owner":"sample", "repo":"demo-box", "page":1, "perPage":10}
COMMITS = {**BASE, "sha":"a"*40}
PULLS = {**BASE, "state":"all", "sort":"updated", "direction":"desc"}


@contextmanager
def loopback(port, token=TOKEN):
    """Test-only launch adapter. Supply a synthetic ghu_synthetic_ token to the site fixture."""
    if type(port) is not int or not 1 <= port <= 65535 or not token.startswith("ghu_synthetic_"):
        raise ValueError("Expected synthetic loopback fixture")

    def launch(argv, **kwargs):
        if kwargs["env"]["GITHUB_PERSONAL_ACCESS_TOKEN"] != token:
            raise ValueError("Unexpected fixture login")
        # Fail closed for any non-loopback HTTP(S) attempt by the test executable.
        kwargs["env"].update(HTTP_PROXY="http://127.0.0.1:1", HTTPS_PROXY="http://127.0.0.1:1")
        return subprocess.Popen([*argv, "--gh-host", f"http://127.0.0.1:{port}"], **kwargs)

    with patch.dict(os.environ, IF_GITHUB_MCP_BINARY=str(EXE), IF_GITHUB_MCP_SHA256=PIN), \
            patch.object(mcp, "Popen", launch):
        yield


# A real child with pipes exercises stalls, partial frames, redaction and reaping.
CHILD = r"""
import json,os,sys,time
scenario=sys.argv[1]
token=os.environ["GITHUB_PERSONAL_ACCESS_TOKEN"]
def read():
    line=sys.stdin.buffer.readline()
    assert token.encode() not in line
    return json.loads(line)
def send(i,result):
    print(json.dumps({"jsonrpc":"2.0","id":i,"result":result}),flush=True)
hello=read()
assert hello['method']=='initialize' and hello['jsonrpc']=='2.0' and hello['params']['capabilities']=={}
if scenario=='stall':
    time.sleep(60)
send(hello['id'],{'serverInfo':{'name':'github-mcp-server','version':'2.4.2'},
     'protocolVersion':'old' if scenario=='protocol' else hello['params']['protocolVersion'],
     'capabilities':{'tools':{}}})
assert read()=={'jsonrpc':'2.0','method':'notifications/initialized'}
call=read()
assert call['method']=='tools/call' and call['params']['name']==sys.argv[2]
i=call['id']
if scenario=='ok':
    send(i,{'content':[{'type':'text','text':json.dumps([call['params']['arguments']])}]})
elif scenario=='structured':
    send(i,{'structuredContent':[{'number':1}],'content':[]})
elif scenario=='error':
    print(token,file=sys.stderr)
    print(json.dumps({'jsonrpc':'2.0','id':i,'error':{'code':-1,'message':token}}))
elif scenario=='cancel':
    print(json.dumps({'jsonrpc':'2.0','method':'notifications/cancelled','params':{'requestId':i}}))
elif scenario=='leak':
    send(i,{'content':[{'type':'text','text':json.dumps([{'s':token}]).replace('g',r'\u0067')}]})
elif scenario=='isError':
    send(i,{'isError':True,'content':[{'type':'text','text':'[]'}]})
elif scenario=='id':
    send(i+1,{'structuredContent':[]})
elif scenario=='duplicate':
    print('{"jsonrpc":"2.0","id":1,"id":2,"result":{"structuredContent":[]}}')
elif scenario=='oversize':
    sys.stdout.buffer.write(b' '*131072)
elif scenario=='truncated':
    sys.stdout.write('{"jsonrpc":"2.0","id":2,"result":{"structuredContent":[]}}')
    sys.exit()
elif scenario=='bad_utf8':
    sys.stdout.buffer.write(b'\xff\n')
time.sleep(60)
"""


class GithubMCPTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.exe = directory / mcp._NAME
        self.exe.write_bytes(b"fixture")
        self.exe.chmod(0o700)
        self.enterContext(patch.dict(os.environ, IF_GITHUB_MCP_BINARY=str(self.exe),
                                     IF_GITHUB_MCP_SHA256=hashlib.sha256(b"fixture").hexdigest(),
                                     GH_HOST="ignored.invalid", GITHUB_HOST="ignored.invalid",
                                     GITHUB_TOKEN="ignored", GITHUB_TOOLSETS="all",
                                     HTTPS_PROXY="http://ignored.invalid", IF_SECRET="never-inherit"))
        self.children = []
        self.scenario = "ok"
        self.spawn = self.enterContext(patch.object(mcp, "Popen", side_effect=self.spawn_child))

    def spawn_child(self, argv, **kwargs):
        child = subprocess.Popen(
            [sys.executable, "-I", "-B", "-S", "-u", "-c", CHILD, self.scenario, argv[-1]], **kwargs
        )
        self.children.append(child)
        return child

    def tearDown(self):
        for child in self.children:
            self.assertIsNotNone(child.poll())
            self.assertTrue(child.stdin.closed and child.stdout.closed)

    def denied(self, args=COMMITS, tool="list_commits", token=TOKEN, timeout=3):
        with self.assertRaises(ValueError) as caught:
            mcp.call(token, tool, args, timeout=timeout)
        self.assertEqual(str(caught.exception), mcp._ERROR)
        self.assertIsNone(caught.exception.__context__)

    def test_requires_exact_path_name_digest_and_rechecks_each_call(self):
        self.assertTrue(mcp.enabled())
        renamed = self.exe.with_name("alternate.exe")
        renamed.write_bytes(b"fixture")
        renamed.chmod(0o700)
        for key, value in (("BINARY", ""), ("BINARY", self.exe.name), ("BINARY", str(renamed)),
                           ("SHA256", ""), ("SHA256", "f"*64), ("SHA256", "z"*64)):
            with patch.dict(os.environ, {"IF_GITHUB_MCP_"+key:value}):
                self.assertFalse(mcp.enabled())
                self.denied()
        self.exe.write_bytes(b"changed")
        self.denied()
        self.spawn.assert_not_called()

    def test_exact_scope_before_spawn(self):
        for tool in ("get_commit","pull_request_read","search_commits","list_commits --tools all",None):
            self.denied(tool=tool)
        for token in ("",None,"ghp_"+"a"*38,TOKEN+"\n",TOKEN+" "):
            self.denied(token=token)
        for timeout in (-1,0,True,31,float("nan"),float("inf")):
            self.denied(timeout=timeout)
        for changes in ({"owner":"https://github.com/a"}, {"owner":"-x"}, {"repo":".."}, {"repo":"a/b"},
                        {"repo":"repo?url=x"}, {"owner":"foo bar"}, {"repo":TOKEN}, {"sha":"main"},
                        {"sha":"a"*39}, {"sha":None}, {"page":True}, {"page":0}, {"page":6},
                        {"page":1.0}, {"perPage":10.0}, {"perPage":11}, {"per_page":10},
                        {"url":"https://example.invalid/"}, {"path":"a"}, {"fields":["sha"]}):
            self.denied({**COMMITS, **changes})
        for changes in ({"state":"open"}, {"sort":"created"}, {"direction":"asc"}, {"head":"dev"}):
            self.denied({**PULLS, **changes}, "list_pull_requests")
        for tool, args in (("list_commits", COMMITS), ("list_pull_requests", PULLS)):
            for key in args:
                self.denied({k:v for k,v in args.items() if k != key}, tool)
        self.spawn.assert_not_called()

    def test_one_tool_isolated_process_and_handshake(self):
        for tool, args in (("list_commits", COMMITS), ("list_pull_requests", {**PULLS, "page":5})):
            self.assertEqual(mcp.call(TOKEN, tool, args), [args])
            argv = self.spawn.call_args.args[0]
            options = self.spawn.call_args.kwargs
            self.assertEqual(argv, [str(self.exe), "stdio", "--read-only", "--tools", tool])
            self.assertFalse(options["shell"])
            self.assertTrue(options["close_fds"])
            self.assertFalse(Path(options["cwd"]).exists())
            self.assertEqual(options["stderr"], subprocess.DEVNULL)
            self.assertEqual(set(options["env"]) - {"SystemRoot"}, {"GITHUB_PERSONAL_ACCESS_TOKEN"})
            self.assertTrue(options["env"]["GITHUB_PERSONAL_ACCESS_TOKEN"] == TOKEN)
        self.scenario = "structured"
        self.assertEqual(mcp.call(TOKEN,"list_pull_requests",PULLS), [{"number":1}])
        self.assertEqual(self.spawn.call_count, 3)

    def test_malformed_and_private_responses_fail_closed(self):
        with patch.object(mcp, "_MAX_BYTES", 4096):
            for case in ("cancel","protocol","id","bad_utf8","error","isError","duplicate",
                         "oversize","truncated","leak"):
                with self.subTest(case=case):
                    self.scenario = case
                    self.denied()
        self.assertEqual(self.spawn.call_count, 10)
        for data in ({}, {"isError":0,"structuredContent":[]}, {"content":[{"type":"image"}]},
                     {"content":[{},{}]}, {"structuredContent":TOKEN}, {"structuredContent":[TOKEN]},
                     {"structuredContent":[{"s":"ghp_" + "a"*36}]}):
            with self.assertRaises(ValueError):
                mcp._result(data,TOKEN)
        for text in ('{"a":1,"a":2}', '[] []', 'null', '"text"', '[NaN]', '[1e900]', r'["\ud800"]'):
            with self.assertRaises(ValueError):
                mcp._result({"content":[{"type":"text","text":text}]},TOKEN)
        self.assertEqual(mcp._result({"structuredContent":{"result":[]}},TOKEN), [])
        self.assertEqual(mcp._result({"content":[{"type":"text","text":'{"count":0}'}]},TOKEN), {"count":0})
        self.spawn.side_effect = OSError(TOKEN)
        self.denied()

    def test_timeout_and_caller_interrupt_reap_without_retry(self):
        self.scenario = "stall"
        started = time.monotonic()
        self.denied(timeout=0.2)
        self.assertLess(time.monotonic() - started, 3)
        join = threading.Thread.join
        calls = []

        def interrupt(worker, timeout):
            if not calls:
                calls.append(True)
                raise KeyboardInterrupt
            return join(worker, timeout)

        with patch.object(threading.Thread,"join",interrupt), self.assertRaises(KeyboardInterrupt):
            mcp.call(TOKEN,"list_commits",COMMITS)
        self.assertEqual(len(self.children), 2)


@unittest.skipUnless(os.name == "nt" and EXE.is_file(), "requires the local pinned Windows release")
class OfficialBinaryTests(unittest.TestCase):
    def test_pinned_server_with_local_github_api_only(self):
        requests = []
        commit_url = "https://github.com/sample/demo-box/commit/" + COMMITS["sha"]
        pull_url = "https://github.com/sample/demo-box/pull/21"

        class API(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                parsed = urlsplit(self.path)
                requests.append((parsed.path, parse_qs(parsed.query),
                                 self.headers.get("Authorization", "").split(" ")[-1] == TOKEN))
                item = ({"sha":COMMITS["sha"], "commit":{"message":"synthetic"}, "html_url":commit_url}
                        if parsed.path.endswith("commits")
                        else {"number":21, "title":"synthetic", "state":"open", "html_url":pull_url})
                data = json.dumps([item]).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        with HTTPServer(("127.0.0.1", 0), API) as server, loopback(server.server_port):
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                self.assertTrue(mcp.enabled())
                commit = mcp.call(TOKEN, "list_commits", COMMITS)[0]
                pull = mcp.call(TOKEN, "list_pull_requests", PULLS)[0]
                self.assertEqual((commit["sha"], commit["html_url"]), (COMMITS["sha"], commit_url))
                self.assertEqual((pull["number"], pull["html_url"]), (21, pull_url))
            finally:
                server.shutdown()
                worker.join(3)
        pages = {"page":["1"],"per_page":["10"]}
        self.assertEqual(requests, [
            ("/api/v3/repos/sample/demo-box/commits", {**pages, "sha":[COMMITS["sha"]]}, True),
            ("/api/v3/repos/sample/demo-box/pulls", {**pages,"state":["all"],"direction":["desc"],"sort":["updated"]}, True),
        ])
