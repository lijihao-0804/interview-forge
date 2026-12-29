(function () {
  "use strict";

  function problemKey(value) {
    if (value === null || value === undefined) return "";
    const match = String(value).trim().match(/^(?:hot100:)?0*(\d+)$/i);
    return match ? "hot100:" + match[1].padStart(4, "0") : "";
  }

  function normalizeHot100Path(value, manifestUrl) {
    if (typeof value !== "string") return "";
    const raw = value.trim();
    if (!raw) return "";
    const candidate = /^(?:\.\.\/)?books\//.test(raw)
      ? "/" + raw.replace(/^\.\.\//, "")
      : raw;
    try {
      const base = new URL(manifestUrl);
      const target = new URL(candidate, base);
      if (target.origin !== base.origin) return "";
      let pathname = decodeURI(target.pathname);
      if (pathname.startsWith("/pages/books/")) pathname = pathname.slice("/pages".length);
      if (!pathname.startsWith("/books/hot100/") || /[%\\\u0000-\u001f\u007f]/.test(pathname)) return "";
      if (pathname.split("/").slice(1).some(part => !part || part === "." || part === "..")) return "";
      return pathname + target.search + target.hash;
    } catch (_) {
      return "";
    }
  }

  window.InterviewForgeLearningRecord = { problemKey, normalizeHot100Path };
})();
