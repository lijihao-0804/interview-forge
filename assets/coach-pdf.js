// Local files only. Treat extracted text as untrusted plain text. The caller
// shows the original for review and owns any later, explicit selection.
(function () {
  "use strict";
  const maxBytes = 5 * 1024 * 1024;
  const maxPages = 20;
  const maxChars = 240000;
  const readError = "暂时无法读取文档，请检查文件是否完整、未加密。";
  const viewError = "暂时无法预览这一页，请对照原文件核对。";
  const sizeError = "请选择不超过 5 MiB 的 PDF 文件。";
  const pageError = "只支持 1 至 20 页的文档。";
  const previews = new WeakMap();

  function bounded(promise, ms) {
    let timer;
    const limit = new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error(readError)), ms);
    });
    return Promise.race([promise, limit]).finally(() => clearTimeout(timer));
  }

  // Reassemble fragments on the same baseline before looking for a gutter.
  function lines(boxes, width) {
    const rows = [];
    boxes.sort((a, b) => a.y - b.y || a.x - b.x);
    for (const box of boxes) {
      const row = rows.at(-1);
      if (row && box.y - row.y <= Math.max(1, Math.min(row.h, box.h) * .38)) {
        row.parts.push(box);
      } else {
        rows.push({y:box.y, h:box.h, parts:[box]});
      }
    }
    for (const row of rows) {
      row.parts.sort((a, b) => a.x - b.x);
      const chunks = [];
      for (const box of row.parts) {
        const last = chunks.at(-1);
        const gap = last && box.x - last.end;
        if (!last || gap > Math.max(width * .015, row.h * .9)) {
          chunks.push(box);
          continue;
        }
        const space = gap > row.h * .18 ||
          (gap > row.h * .07 && /[a-z0-9]$/i.test(last.text) && /^[a-z0-9]/i.test(box.text));
        last.text += (space ? " " : "") + box.text;
        last.end = Math.max(last.end, box.end);
      }
      row.parts = chunks;
      // A centred title can be shorter than the gutter between two
      // columns of short lines. Do not count it as an extra column row.
      const [only] = chunks;
      row.centered = chunks.length === 1 && only.x < width / 2 && only.end > width / 2 &&
        Math.abs(only.x + only.end - width) < width * .10;
    }
    return rows;
  }

  function gutter(rows, width) {
    let best = null, bestScore = -Infinity;
    // Require repeated baselines on both sides with an overlapping vertical
    // range. A single right-aligned date or an indented list isn't a column.
    for (let pct = 23; pct <= 77; pct++) {
      const x = width * pct / 100, margin = width * .008;
      let left = 0, right = 0, across = 0, pairs = 0;
      let firstLeft, firstRight, lastLeft, lastRight;
      for (const {parts, y, centered} of rows) {
        if (centered) continue;
        if (parts.some(p => p.x < x + margin && p.end > x - margin)) {
          across++;
          continue;
        }
        const l = parts[0].x < x, r = parts.at(-1).x >= x;
        if (l) { left++; firstLeft ??= y; lastLeft = y; }
        if (r) { right++; firstRight ??= y; lastRight = y; }
        if (l && r) pairs++;
      }
      if (left < 2 || right < 2 || Math.max(firstLeft, firstRight) > Math.min(lastLeft, lastRight) ||
          across > Math.max(2, rows.length / 3)) continue;
      const score = Math.min(left, right) + pairs - across * 2 - Math.abs(pct - 50) / 100;
      if (score > bestScore) { best = x; bestScore = score; }
    }
    return best;
  }

  function readingOrder(boxes, width) {
    const rows = lines(boxes, width);
    const cut = gutter(rows, width);
    const text = [], right = [];
    const join = parts => parts.map(p => p.text).join(" ");
    for (const {parts, centered} of rows) {
      // A full-width line ends a band. Keep headings and footers in place.
      if (cut === null || centered || parts.some(p => p.x < cut && p.end > cut)) {
        text.push(...right, join(parts));
        right.length = 0;
      } else {
        const a = join(parts.filter(p => p.x < cut));
        const b = join(parts.filter(p => p.x >= cut));
        if (a) text.push(a);
        if (b) right.push(b);
      }
    }
    text.push(...right);
    return {text:text.join("\n"), columns:cut !== null};
  }

  async function extract(page, lib, remaining) {
    const view = page.getViewport({scale:1, rotation:0});
    const unit = Math.abs(view.transform[0]);
    const reader = page.streamTextContent().getReader();
    const boxes = [];
    let count = 0, length = 0;
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      for (const item of value.items) {
        length += item.str.length;
        if (++count > 10000 || length > Math.min(60000, remaining)) throw new Error(readError);
        const text = item.str.replace(/[\u0000-\u001f\u007f\u200b\u202a-\u202e\u2066-\u2069\ufeff]/g, "").trim();
        if (!text) continue;
        const [x, y] = view.convertToViewportPoint(item.transform[4], item.transform[5]);
        boxes.push({x, y, h:unit * Math.abs(item.height), end:x + unit * Math.abs(item.width), text});
      }
    }
    const result = readingOrder(boxes, view.width);
    const body = result.text.replace(/\s/g, "");
    // Keep page numbers and any recoverable text even if the page needs OCR.
    let needsOCR = !/[\p{L}\p{N}]/u.test(body) || /[\ufffd\ue000-\uf8ff]/u.test(body) ||
      /^(?:第)?\d+(?:\/\d+)?页?$/.test(body);
    if (!needsOCR && body.length < 80) {
      // A scan may have a searchable header but no text layer over the body.
      const ops = await page.getOperatorList({annotationMode:lib.AnnotationMode.DISABLE});
      needsOCR = ops.fnArray.some((op, i) => {
        if (op !== lib.OPS.paintImageXObject) return false;
        const [, w, h] = ops.argsArray[i];
        return w * h >= 250000;
      });
    }
    return {page:page.pageNumber, ...result, needsOCR};
  }

  async function parse(file) {
    if (!(file instanceof Blob) || !file.size || file.size > maxBytes) throw new Error(sizeError);
    let port, worker, loading, doc, lib, closed = false;
    const canvases = new Map();
    function destroy() {
      if (closed) return;
      closed = true;
      for (const [canvas, job] of canvases) {
        if (previews.get(canvas) !== job) continue;
        job.task?.cancel();
        canvas.width = canvas.height = 0;
        previews.delete(canvas);
      }
      canvases.clear();
      // Allow PDF.js to release page resources. A stuck worker is still terminated.
      bounded(loading?.destroy(), 500).catch(() => {}).finally(() => {
        worker?.destroy();
        port?.terminate();
        port = worker = loading = doc = null;
      });
    }

    async function render(pageNumber, canvas) {
      if (closed || !Number.isInteger(pageNumber) || pageNumber < 1 || pageNumber > doc.numPages ||
          !(canvas instanceof HTMLCanvasElement)) throw new Error(viewError);
      for (const [old, prior] of canvases) {
        if (old!==canvas && !old.isConnected && previews.get(old)===prior) {
          prior.task?.cancel();
          old.width=old.height=0;
          previews.delete(old); canvases.delete(old);
        }
      }
      previews.get(canvas)?.task?.cancel();
      const job = {};
      previews.set(canvas, job);
      canvases.set(canvas, job);
      canvas.width = canvas.height = 0;
      let page;
      try {
        page = await bounded(doc.getPage(pageNumber), 10000);
        if (closed || previews.get(canvas) !== job) return;
        const {width, height} = page.getViewport({scale:1});
        if (![width, height].every(n => Number.isFinite(n) && n > 0)) throw new Error(viewError);
        const viewport = page.getViewport({scale:Math.min(2, 2048 / Math.max(width, height))});
        canvas.width = Math.ceil(viewport.width);
        canvas.height = Math.ceil(viewport.height);
        job.task = page.render({canvas, viewport, annotationMode:lib.AnnotationMode.DISABLE});
        await bounded(job.task.promise, 15000);
      } catch {
        if (closed || previews.get(canvas) !== job) return;
        job.task?.cancel();
        canvas.width = canvas.height = 0;
        throw new Error(viewError);
      } finally {
        job.task = null;
        page?.cleanup();
      }
    }

    try {
      const data = new Uint8Array(await file.arrayBuffer());
      if (data.byteLength !== file.size || String.fromCharCode(...data.subarray(0, 5)) !== "%PDF-") {
        throw new Error(readError);
      }
      lib = await bounded(import("/assets/vendor/pdfjs/pdf.min.js?v=6.5.438"), 15000);
      // A dedicated same-origin module worker, never a main-thread fallback.
      port = new Worker(new URL("/assets/vendor/pdfjs/pdf.worker.min.js?v=6.5.438", location.origin),
        {type:"module"});
      const failed = new Promise((_, reject) => {
        port.onerror = event => { event.preventDefault(); reject(new Error(readError)); };
      });
      worker = new lib.PDFWorker({port, verbosity:0});
      let missingMap = false;
      loading = lib.getDocument({
        data, worker, verbosity:0, enableXfa:false, isEvalSupported:false, useWasm:false,
        useWorkerFetch:false, disableFontFace:true, useSystemFonts:false, disableWorkerRendering:true,
        disableRange:true, disableStream:true, disableAutoFetch:true,
        maxImageSize:12000000, canvasMaxAreaInBytes:32 * 1024 * 1024,
        BinaryDataFactory:class {
          async fetch({kind}) {
            if (kind === "cMapUrl") missingMap = true;
            throw new Error(readError);
          }
        }
      });
      doc = await bounded(Promise.race([loading.promise, failed]), 15000);
      if (!Number.isInteger(doc.numPages) || doc.numPages < 1 || doc.numPages > maxPages) {
        throw new Error(pageError);
      }
      const pages = [];
      let remaining = maxChars;
      const deadline = performance.now() + 30000;
      for (let i = 1; i <= doc.numPages; i++) {
        missingMap = false;
        const page = await bounded(doc.getPage(i), Math.min(10000, deadline - performance.now()));
        const entry = await bounded(extract(page, lib, remaining), Math.min(10000, deadline - performance.now()));
        if (missingMap) entry.needsOCR = true; // A reduced text layer may still contain a heading.
        remaining -= entry.text.length;
        if (remaining < 0 || performance.now() > deadline) throw new Error(readError);
        pages.push(entry);
        page.cleanup();
      }
      return {pages, render, destroy};
    } catch (error) {
      destroy();
      throw new Error(error?.message === pageError ? pageError : readError);
    }
  }

  window.ForgeCoachPDF = Object.freeze({parse});
})();
