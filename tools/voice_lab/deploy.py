"""Operator-only launch. All endpoints are private. Do not put keys on command lines."""

import json
import os
import re
import secrets
import shlex
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parents[1] / "output" / "voice-lab"
HOST = "hstgr-cloud"
PORT = 19587
PORTS = {"direct": 19588, "proxy": 19589}
TTL = 330


def safe_env():
    keep = {
        "HOMEPATH",
        "HOMEDRIVE",
        "SYSTEMDRIVE",
        "PROGRAMDATA",
        "ALLUSERSPROFILE",
        "WINDOWS",
        "USERNAME",
        "OS",
        "PATHEXT",
        "PUBLIC",
        "USERDOMAIN",
        "PATH",
        "TEMP",
        "TMP",
        "WINDIR",
        "SYSTEMROOT",
        "LOCALAPPDATA",
        "PROGRAMFILES",
        "USERPROFILE",
        "APPDATA",
        "PROGRAMFILES(X86)",
        "COMSPEC",
        "HTTPS_PROXY",
    }
    return {k: v for k, v in os.environ.items() if k.upper() in keep}


def ticket():
    return secrets.token_urlsafe(32)


def ssh(route):
    cmd = [
        "ssh",
        "-F",
        str(Path.home() / ".ssh" / "config"),
        "-T",
        "-o",
        "BatchMode=yes",
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "ConnectTimeout=9",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "UpdateHostKeys=no",
        "-o",
        "ExitOnForwardFailure=yes",
        "-o",
        "ServerAliveInterval=8",
        "-o",
        "ServerAliveCountMax=2",
        "-o",
        "ControlMaster=no",
        "-o",
        "ControlPath=none",
        "-L",
        f"127.0.0.1:{PORTS[route]}:127.0.0.1:{PORT}",
    ]
    if route == "proxy":
        proxy_cmd = subprocess.list2cmdline(
            [sys.executable, "-IBu", str(ROOT / "ssh_connect.py"), "%h", "%p"]
        )
        cmd += ["-o", "ProxyCommand=" + proxy_cmd]
    else:
        cmd += ["-o", "ProxyCommand=none"]
    return cmd


def get_lease():
    host = os.environ.pop("VOICE_LAB_HOST")
    if not re.fullmatch(r"ws-[a-z0-9]+\.cn-beijing\.maas\.aliyuncs\.com", host):
        raise RuntimeError("Beijing endpoint required")
    with httpx.Client(trust_env=False, timeout=7, follow_redirects=False) as c:
        r = c.post(
            f"https://{host}/api/v1/tokens?expire_in_seconds={TTL + 20}",
            headers={"Authorization": "Bearer " + os.environ.pop("VOICE_LAB_KEY")},
        )
    if r.status_code != 200 or not r.json().get("token", "").startswith("st-"):
        raise RuntimeError("No temporary provider grant. HTTP " + str(r.status_code))
    return host, r.json()["token"]


class Overseas:
    def __init__(self, plan, live=True):
        if len(plan) > 16 or not plan or any(k not in ("pcm", "sdp") for _, k in plan):
            raise ValueError("1..16 single-use synthetic grants")
        self.live = live
        self.subjects = {who: ticket() for who in ("alpha", "beta")}
        self.tickets = {ticket(): pair for pair in plan}
        self.procs = []

    def deploy(self):
        source = (ROOT / "server.py").read_bytes()
        unit = "if-voice-lab-" + secrets.token_hex(5)
        path = "/run/" + unit + "/lab.py"
        program = (
            f"import sys,pathlib,runpy;"
            f"f=pathlib.Path({path!r});"
            f"f.write_bytes(sys.stdin.buffer.read({len(source)}));"
            "runpy.run_path(str(f),run_name='__main__')"
        )
        remote = [
            "systemd-run",
            "--pipe",
            "--wait",
            "--quiet",
            "--collect",
            "--unit=" + unit,
            "-p",
            "DynamicUser=yes",
            "-p",
            "RuntimeDirectory=" + unit,
            "-p",
            "RuntimeDirectoryMode=0700",
            "-p",
            "RuntimeMaxSec=370",
            "-p",
            "TimeoutStopSec=3",
            "-p",
            "PrivateTmp=yes",
            "-p",
            "NoNewPrivileges=yes",
            "-p",
            "ProtectHome=yes",
            "-p",
            "ProtectSystem=strict",
            "-p",
            "InaccessiblePaths=-/opt/interview-forge/data -/srv/interview-forge-private",
            "-p",
            "MemoryMax=256M",
            "-p",
            "UMask=0077",
            "-p",
            "LimitCORE=0",
            "/opt/interview-forge/.venv/bin/python",
            "-IBu",
            "-c",
            program,
        ]
        inspect_only = not self.live
        host, lease = (
            get_lease()
            if not inspect_only
            else ("ws-lab.cn-beijing.maas.aliyuncs.com", "st-no-network")
        )
        config = {
            "host": host,
            "temporary": lease,
            "subjects": self.subjects,
            "tickets": self.tickets,
            "ttl": TTL,
        }
        print("transient", unit, "live", self.live, flush=True)
        for route in PORTS:
            cmd = ssh(route) + (
                [HOST, shlex.join(remote)] if route == "direct" else ["-N", HOST]
            )
            p = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, env=safe_env()
            )
            self.procs.append(p)
            if route == "direct":
                p.stdin.write(
                    source + json.dumps(config, separators=(",", ":")).encode() + b"\n"
                )
                p.stdin.flush()
        with httpx.Client(timeout=1.6, trust_env=False) as c:
            for i, (route, port) in enumerate(PORTS.items()):
                base = "http://127.0.0.1:" + str(port)
                for _ in range(28):
                    if self.procs[i].poll() is not None:
                        raise RuntimeError(route + " link failed")
                    try:
                        t = time.perf_counter()
                        r = c.get(base + "/")
                        if (
                            r.status_code == 200
                            and r.text == "InterviewForge Voice Lab"
                        ):
                            print(
                                route,
                                "ready",
                                round(1000 * (time.perf_counter() - t)),
                                flush=True,
                            )
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.25)
                else:
                    raise RuntimeError(route + " not ready")
                # Foreign actor cannot consume a valid invitation; malformed offer never reaches provider.
                key = next(k for k, v in self.tickets.items() if v[1] == "sdp")
                other = "beta" if self.tickets[key][0] == "alpha" else "alpha"
                h = {
                    "content-type": "application/sdp",
                    "origin": base,
                    "x-lab-auth": self.subjects[other],
                    "x-lab-grant": key,
                }
                if (
                    c.post(base + "/sdp", content=b"wrong", headers=h).status_code
                    != 403
                ):
                    raise RuntimeError("admission check failed")
                h["x-lab-auth"] = self.subjects[self.tickets[key][0]]
                h["origin"] = "https://invalid.example"
                if (
                    c.post(base + "/sdp", content=b"wrong", headers=h).status_code
                    != 403
                ):
                    raise RuntimeError("admission check failed")
                print(route, "isolation passed", flush=True)

    def close(self):
        for p in self.procs:
            try:
                p.stdin.close()
            except OSError:
                pass
        for i, p in enumerate(self.procs):
            if i and p.poll() is None:
                p.terminate()
            try:
                p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                p.terminate()
                p.wait(timeout=4)
        if self.procs:
            print("private server exit", self.procs[0].returncode, flush=True)


if __name__ == "__main__":
    context = Overseas([("alpha", "sdp")], live=False)
    try:
        context.deploy()
    finally:
        context.close()
