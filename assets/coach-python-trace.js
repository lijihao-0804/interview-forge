// Single-flight adapter for the practice page. No transport, storage or automatic execution.
(function () {
  "use strict";
  const marker = "@@IF_PYTRACE_1:";
  const encoder = new TextEncoder();
  let pending = null;

  function wrap(source) {
    pending = null;
    if (typeof source !== "string" || source.length > 16000 || !source.trim() ||
        [...source].length > 8000 || /[\0\uD800-\uDFFF]/u.test(source)) {
      throw new RangeError("请提供完整的 Python 源码，最多 8000 个字符。");
    }
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    const tag = marker + Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("") + ":";
    const encoded = btoa(String.fromCharCode(...encoder.encode(source)));
    // Only base64 and a locally generated tag enter literals. Compile the original
    // text separately so future imports, indentation and line numbers are preserved.
    const script = String.raw`import sys, json, base64, binascii, math

def _walk(source):
    program = compile(source, "<practice>", "exec", dont_inherit=True)
    scope = {"__name__": "__main__", "__file__": "<practice>"}
    owned = set()
    def register(code):
        owned.add(id(code))
        for item in code.co_consts:
            if type(item) is type(program):
                register(item)
    register(program)
    frames = []
    budget = 12000
    write = sys.stderr.write
    trace = sys.settrace
    dumps = json.dumps
    finite = math.isfinite
    crc32 = binascii.crc32

    def step(frame, event, arg):
        nonlocal budget
        if frame.f_globals is not scope or id(frame.f_code) not in owned:
            return None
        if event != "line" or frame.f_lineno < 1:
            return step
        pairs = []
        try:
            local = frame.f_locals
            # Skip custom class namespaces. Optimized function locals may be a
            # CPython frame proxy rather than a dict on 3.13+.
            if type(local) is dict or frame.f_code.co_flags & 1:
                for i, (name, value) in enumerate(local.items()):
                    if i >= 32 or len(pairs) >= 5:
                        break
                    if type(name) is not str or len(name) > 20 or name.startswith("_") or not name.isidentifier():
                        continue
                    t = type(value)
                    if t is str:
                        value = value[:24] + ("…" if len(value) > 24 else "")
                        if not value.isprintable():
                            continue
                    elif t is int:
                        if value.bit_length() > 53:
                            continue
                    elif t is float:
                        if not finite(value):
                            continue
                    elif t is not bool and value is not None:
                        continue
                    pairs.append((name, value))
            row = dumps([frame.f_lineno, pairs], separators=(",", ":"), allow_nan=False)
            if len(row) + 1 <= budget:
                frames.append(row)
                budget -= len(row) + 1
            else:
                budget = 0
        except Exception:
            budget = 0
        if len(frames) >= 60 or budget <= 0:
            trace(None)
            return None
        return step

    trace(step)
    try:
        exec(program, scope)
    finally:
        trace(None)
        if frames:
            body = "[" + ",".join(frames) + "]"
            try:
                write("\n${tag}%08x:%s\n" % (crc32(body.encode("ascii")), body))
            except (OSError, ValueError):
                pass

_source = base64.b64decode("${encoded}").decode("utf-8")
_walk(_source)
`;
    if (encoder.encode(script).length > 65536) throw new RangeError("追踪程序过长。");
    pending = { source, tag };
    return script;
  }

  // CRC-32 detects accidental edits to the ASCII record. It is not authentication.
  function checksum(body) {
    let crc = -1;
    for (let i = 0; i < body.length; i++) {
      crc ^= body.charCodeAt(i);
      for (let bit = 0; bit < 8; bit++) crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
    }
    return ((~crc) >>> 0).toString(16).padStart(8, "0");
  }

  function display(value) {
    if (value === null) return "None";
    if (typeof value === "boolean") return value ? "True" : "False";
    if (typeof value === "number" && Number.isFinite(value)) return String(value);
    if (typeof value === "string" && [...value].length <= 25 &&
        !/[\p{C}\p{Zl}\p{Zp}]/u.test(value)) return JSON.stringify(value);
    throw new TypeError();
  }

  // Correlation only: code in the same interpreter can tamper with diagnostics.
  // Render only as text, never as evidence, model context, commands or markup.
  function parse(stderr, source) {
    const run = pending;
    pending = null;
    const raw = { stderr: typeof stderr === "string" ? stderr : "", frames: [] };
    if (!run || source !== run.source || typeof stderr !== "string" ||
        stderr.length > 65536 || encoder.encode(stderr).length > 65536) return raw;
    const pos = stderr.indexOf(marker);
    if (pos < 1 || stderr[pos - 1] !== "\n" || !stderr.startsWith(run.tag, pos) ||
        stderr.lastIndexOf(marker) !== pos) return raw;
    const start = pos + run.tag.length + 9;
    const end = stderr.indexOf("\n", start);
    if (end < 0 || end - start > 12003) return raw;
    const body = stderr.slice(start, end).replace(/\r$/, "");
    if (!/^[\x20-\x7e]+$/.test(body) ||
        stderr.slice(start - 9, start) !== checksum(body) + ":") return raw;
    const lines = source.split(/\r\n?|\n/);
    try {
      const rows = JSON.parse(body);
      if (!Array.isArray(rows) || !rows.length || rows.length > 60) return raw;
      const frames = [];
      for (const row of rows) {
        if (!Array.isArray(row) || row.length !== 2) return raw;
        const [line, pairs] = row;
        if (!Number.isInteger(line) || line < 1 || !lines[line - 1]?.trim() ||
            !Array.isArray(pairs) || pairs.length > 5) return raw;
        const vars = new Map();
        for (const pair of pairs) {
          if (!Array.isArray(pair) || pair.length !== 2) return raw;
          const [key, value] = pair;
          if (typeof key !== "string" || !/^\p{ID_Start}\p{ID_Continue}{0,19}$/u.test(key) ||
              vars.has(key)) return raw;
          vars.set(key, display(value));
        }
        const values = Array.from(vars, ([k, v]) => k + "=" + v).join(", ");
        if (values.length > 512) return raw;
        frames.push({ line, values });
      }
      const before = stderr.slice(0, stderr[pos - 2] === "\r" ? pos - 2 : pos - 1);
      return { stderr: before + stderr.slice(end + 1), frames };
    } catch {
      return raw;
    }
  }

  function clear() { pending = null; }
  window.ForgePythonTrace = Object.freeze({ wrap, parse, clear });
})();
