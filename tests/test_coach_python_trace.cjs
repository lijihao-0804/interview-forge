"use strict";

// No external source, stdin, network or IF service. Only the literal fixtures below run.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const path = require("node:path");
const { crc32 } = require("node:zlib");
const local = path.resolve(__dirname, "../.venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const python = process.argv[2] || (require("node:fs").existsSync(local) ? local : "python");
global.window = {};
require("../assets/coach-python-trace.js");
const { wrap, parse, clear } = window.ForgePythonTrace;
delete global.window;

function fixture(source, status = 0) {
  const script = wrap(source);
  assert.ok(Buffer.byteLength(script) <= 65536);
  const run = spawnSync(python, ["-I", "-B", "-X", "utf8", "-"], {
    shell: false, windowsHide: true, input: script, encoding: "utf8",
    timeout: 3000, maxBuffer: 65536,
  });
  assert.ifError(run.error);
  assert.equal(run.status, status, run.stderr.slice(-250));
  return { stdout: run.stdout.replace(/\r\n/g, "\n"), stderr: run.stderr };
}

test("original lines, before execution, one print and no wrapper variables", () => {
  const src = "# example\r\n\r\na = 2\r\na += 3\r\nprint(a)";
  const out = fixture(src);
  assert.equal(out.stdout, "5\n");
  assert.deepEqual(parse(out.stderr, src), { stderr: "", frames: [
    { line: 3, values: "" }, { line: 4, values: "a=2" }, { line: 5, values: "a=5" },
  ] });
  assert.deepEqual(parse(out.stderr, src), { stderr: out.stderr, frames: [] });
});

test("nested local scope, no module or generated code frames, preserve stderr", () => {
  const src = [
    "from __future__ import annotations", "import sys", "outer = 99",
    "def twice(n):", "    x = n * 2", "    return x", "print(twice(4))",
    "exec('hidden = 123', {})", "sys.stderr.write('notice')",
  ].join("\n");
  const out = fixture(src);
  const result = parse(out.stderr, src);
  assert.equal(out.stdout, "8\n");
  assert.equal(result.stderr, "notice");
  assert.deepEqual(result.frames.map(f => f.line), [1, 2, 3, 4, 7, 5, 6, 8, 9]);
  assert.equal(result.frames.find(f => f.line === 6).values, "n=4, x=8");
});

test("no user repr or subclass coercion, bounded scalars, original unicode", () => {
  const src = [
    "class Bad(str):", "    def __repr__(self): raise AssertionError()",
    "    def __str__(self): raise AssertionError()", "obj = Bad('no')",
    "items = [obj]", "big = 10**5000", "s = '学' * 1000", "好 = True",
    "flag = None", "q = 0.25", "z = float('inf')", "print('🧪')",
  ].join("\n");
  const out = fixture(src);
  assert.equal(out.stdout, "🧪\n");
  const { frames } = parse(out.stderr, src);
  assert.equal(frames.at(-1).values, 's="' + "学".repeat(24) + '…", 好=True, flag=None, q=0.25');
});

test("quotes, backslashes and template delimiters stay data", () => {
  const src = String.raw`s = """'\\n\` $ { } </script>"""
print(len(s) > 0)`;
  assert.ok(!wrap(src).includes("</script>"));
  const out = fixture(src);
  assert.equal(out.stdout, "True\n");
  assert.equal(parse(out.stderr, src).frames.length, 2);
});

test("60 frames maximum; subsequent user code still finishes once", () => {
  const src = "s = 0\nfor i in range(1000):\n    s += 1\nprint(s)";
  const out = fixture(src);
  assert.equal(out.stdout, "1000\n");
  const { frames } = parse(out.stderr, src);
  assert.equal(frames.length, 60);
  assert.deepEqual(frames.slice(0, 5).map(f => f.line), [1, 2, 3, 2, 3]);
});

test("total diagnostic budget holds even for escaped non-BMP data", () => {
  const src = "a = b = c = d = e = '🧪'*50\nfor i in range(200):\n    pass\nprint(1)";
  const out = fixture(src);
  assert.ok(Buffer.byteLength(out.stderr) < 12288);
  const { frames } = parse(out.stderr, src);
  assert.ok(frames.length > 1 && frames.length < 60);
  assert.equal(out.stdout, "1\n");
});

test("exceptions retain ordinary diagnostics, syntax errors create no frames", () => {
  const src = "import sys\nprint('note', file=sys.stderr)\nx = 1 / 0";
  const out = fixture(src, 1);
  const parsed = parse(out.stderr, src);
  assert.deepEqual(parsed.frames.map(f => f.line), [1, 2, 3]);
  assert.match(parsed.stderr, /^note\r?\nTraceback/);
  assert.match(parsed.stderr, /<practice>", line 3/);
  assert.match(parsed.stderr, /ZeroDivisionError/);
  const bad = "if :";
  const err = fixture(bad, 1).stderr;
  assert.match(err, /SyntaxError/);
  assert.deepEqual(parse(err, bad), { stderr: err, frames: [] });
});

test("bad or stale records stay plain diagnostics, with no partial acceptance", () => {
  const src = "x = 1\n\nprint(x)";
  const good = fixture(src).stderr;
  const reject = (stderr, source = src) =>
    assert.deepEqual(parse(stderr, source), { stderr, frames: [] });
  reject(good, src + " ");
  wrap(src);
  reject(good);
  wrap(src);
  reject("\n@@IF_PYTRACE_1:" + "0".repeat(32) + ":[[1,[]]]\n");
  const damaged = fixture(src).stderr;
  const altered = damaged.replace('["x",1]', '["x",2]');
  assert.notEqual(altered, damaged);
  reject(altered);
  function malformed(body) {
    const tag = wrap(src).match(/@@IF_PYTRACE_1:[a-f0-9]{32}:/)[0];
    reject("\n" + tag + crc32(body).toString(16).padStart(8, "0") + ":" + body + "\n");
  }
  for (const row of [
    [0, []], [2, []], [4, []], [true, []], [1.5, []], [1, [], 0],
    [1, [["x", {}]]], [1, [["x", "a".repeat(26)]]], [1, [["x", "x\ny"]]],
    [1, [["__name__", 1]]], [1, [["x", 1], ["x", 2]]], [1, [["<b>", 1]]],
  ]) {
    malformed(JSON.stringify([[1, []], row]));
  }
  for (const body of ["[", "null", "[]", " ".repeat(13000),
    JSON.stringify(Array(61).fill([1, []]))]) {
    malformed(body);
  }
  const dup = fixture(src).stderr;
  reject(dup + dup);
  reject(fixture(src).stderr.trimEnd());
  reject("学".repeat(22000) + fixture(src).stderr);
});

test("input limits count Unicode scalars and cap UTF-8 program size", () => {
  for (const bad of ["", null, 123, " ", "\0", "\ud800", "a".repeat(8001)]) {
    assert.throws(() => wrap(bad), RangeError);
  }
  assert.ok(Buffer.byteLength(wrap("🧪".repeat(8000))) <= 65536);
});

test("clearing an interrupted request releases its correlation without consuming a future one", () => {
  const src = "n = 1\nprint(n)";
  const raw = fixture(src).stderr;
  clear();
  assert.deepEqual(parse(raw, src), {stderr: raw, frames: []});
  const next = fixture(src);
  assert.equal(parse(next.stderr, src).frames.length, 2);
});
