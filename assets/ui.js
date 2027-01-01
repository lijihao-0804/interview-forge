(function (root) {
  "use strict";

  // All three solution collections and the book reader already load this file.
  // Resolve siblings here so both nested chapters and offline exports work.
  var uiSource = root.document.currentScript?.src;
  function initCompactReader() {
    var doc = root.document;
    if (uiSource && doc.querySelector('body[data-forge-page="catalog"] #problemGrid')) {
      var catalog = doc.createElement("script");
      catalog.src = new URL("mobile-catalog.js?v=20261228-1", uiSource).href;
      doc.head.append(catalog);
      return;
    }
    if (!uiSource || !doc.querySelector(".hot100-solution, .chapter-shell .reader-body")) return;
    var compact = root.matchMedia("(max-width: 1150px)");
    function load() {
      if (!compact.matches || doc.getElementById("mobile-reader-source")) return;
      compact.removeEventListener("change", load);
      var style = doc.createElement("link");
      style.rel = "stylesheet";
      style.href = new URL("mobile-reader.css?v=20270101-wrap", uiSource).href;
      var script = doc.createElement("script");
      script.id = "mobile-reader-source";
      script.src = new URL("mobile-reader.js?v=20270101-wrap", uiSource).href;
      doc.head.append(style, script);
    }
    compact.addEventListener("change", load);
    load();
  }

  function showToast(element, message, kind, duration) {
    if (!element) return;
    element.textContent = String(message || "");
    element.className = "toast show" + (kind === "success" ? " success" : kind === "error" ? " error" : "");
    element.setAttribute("role", kind === "error" ? "alert" : "status");
    if (element._ifToastTimer) root.clearTimeout(element._ifToastTimer);
    if (duration !== 0) {
      element._ifToastTimer = root.setTimeout(function () {
        element.textContent = "";
        element.className = "toast";
      }, Number(duration) > 0 ? Number(duration) : (kind === "error" ? 5000 : 2500));
    }
  }

  function renderError(container, message, retryLabel, onRetry) {
    if (!container) return;
    var panel = root.document.createElement("div");
    panel.className = "ui-error";
    var text = root.document.createElement("span");
    text.textContent = String(message || "暂时无法加载，请稍后重试。");
    panel.appendChild(text);
    if (typeof onRetry === "function") {
      var button = root.document.createElement("button");
      button.type = "button";
      button.className = "round-button";
      button.textContent = String(retryLabel || "重试");
      button.setAttribute("data-retry", "");
      button.addEventListener("click", onRetry);
      panel.appendChild(button);
    }
    container.replaceChildren(panel);
  }

  function renderSkeleton(container, count, className) {
    if (!container) return;
    var fragment = root.document.createDocumentFragment();
    var size = Math.max(1, Math.min(12, Number(count) || 1));
    for (var i = 0; i < size; i += 1) {
      var item = root.document.createElement("div");
      item.className = className || "skeleton";
      item.setAttribute("aria-hidden", "true");
      fragment.appendChild(item);
    }
    container.replaceChildren(fragment);
  }

  function initInteractions() {
    var document = root.document;
    if (!document || !document.body) return;
    initCompactReader();
    var phone = root.matchMedia("(max-width: 600px)");
    var placements = Array.from(document.querySelectorAll("[data-phone-before]")).flatMap(function (element) {
      var destination = document.getElementById(element.dataset.phoneBefore);
      if (!destination) return [];
      var originalPosition = document.createComment("original layout position");
      element.before(originalPosition);
      return [{ element: element, destination: destination, originalPosition: originalPosition }];
    });
    if (placements.length) {
      var phoneLayout = false;
      var applyPhoneLayout = function () {
        if (phone.matches === phoneLayout) return;
        phoneLayout = phone.matches;
        var focused = document.activeElement;
        placements.forEach(function (placement) {
          if (phoneLayout) placement.destination.before(placement.element);
          else placement.originalPosition.after(placement.element);
        });
        if (focused && focused !== document.activeElement && focused.isConnected) {
          focused.focus({ preventScroll: true });
        }
      };
      applyPhoneLayout();
      root.addEventListener("resize", applyPhoneLayout, { passive: true });
    }
    var reducedMotion = root.matchMedia("(prefers-reduced-motion: reduce)");
    var interactiveSelector = [
      "button",
      "summary",
      ".entry",
      ".hero-cta",
      ".lc-button",
      ".chip",
      ".round-button",
      ".btn",
      ".card h3 a",
      ".practice-links a",
      ".page-nav a",
      ".dashboard-nav a",
      ".study-nav a",
      ".nav-menu a",
      ".guest-mode-actions a",
      ".weather-actions button",
      ".launch-search button",
      "[role='tab']",
      "[role='button']"
    ].join(",");
    var trackSelector = [
      ".study-nav",
      ".dashboard-nav .nav-primary",
      ".catalog-tools [role='group']",
      "[role='tablist']",
      "#moduleFilters",
      "body[data-forge-page='favorites'] .toolbar"
    ].join(",");
    var boundTracks = new WeakSet();
    var visibleChoices = new WeakMap();
    var surfaces = [];

    function directChoices(track) {
      if (track.matches("body[data-forge-page='favorites'] .toolbar")) {
        return Array.prototype.slice.call(track.querySelectorAll(":scope > .chip"));
      }
      return Array.prototype.filter.call(track.children, function (child) {
        if (child.classList.contains("if-choice-surface")) return false;
        return child.matches("a,button,[role='tab'],.chip");
      });
    }

    function activeChoice(items) {
      return items.find(function (item) {
        return item.classList.contains("active") ||
          item.getAttribute("aria-pressed") === "true" ||
          item.getAttribute("aria-selected") === "true" ||
          item.getAttribute("aria-current") === "true" ||
          item.getAttribute("aria-current") === "location" ||
          item.getAttribute("aria-current") === "page";
      });
    }

    function paintChoice(track, surface, items) {
      var active = activeChoice(items);
      items.forEach(function (item) {
        if (item === active) item.setAttribute("data-if-active", "true");
        else item.removeAttribute("data-if-active");
      });
      if (!active || !active.getClientRects().length) {
        surface.classList.remove("is-ready");
        return;
      }
      // Measure layout coordinates so the button's press transform cannot shrink the pill.
      var x = active.offsetLeft;
      var y = active.offsetTop;
      if (track.classList.contains("study-nav") && visibleChoices.get(track) !== active) {
        visibleChoices.set(track, active);
        var left = track.scrollLeft;
        var end = x + active.offsetWidth;
        var nextLeft = Math.min(x, Math.max(left, end - track.clientWidth));
        if (nextLeft !== left) {
          track.scrollTo({ left: nextLeft, behavior: reducedMotion.matches ? "auto" : "smooth" });
        }
      }
      surface.style.width = active.offsetWidth + "px";
      surface.style.height = active.offsetHeight + "px";
      surface.style.transform = "translate3d(" + x + "px," + y + "px,0)";
      surface.classList.add("is-ready");
    }

    function bindTrack(track) {
      if (boundTracks.has(track)) return;
      boundTracks.add(track);
      track.classList.add("if-choice-track");
      var surface = document.createElement("span");
      var updateScheduled = false;
      surface.className = "if-choice-surface";
      surface.setAttribute("aria-hidden", "true");
      track.appendChild(surface);

      function update() {
        updateScheduled = false;
        if (surface.parentNode !== track) track.appendChild(surface);
        var items = directChoices(track);
        items.forEach(function (item) {
          item.classList.add("if-choice-item");
        });
        paintChoice(track, surface, items);
      }

      function scheduleUpdate() {
        if (updateScheduled) return;
        updateScheduled = true;
        root.requestAnimationFrame(update);
      }

      function stateMutation(record) {
        if (record.type === "childList") return true;
        if (record.attributeName !== "class") return true;
        function withoutPressClasses(value) {
          return String(value || "").replace(/\b(is-pressing|if-choice-item)\b/g, "").trim();
        }
        return withoutPressClasses(record.oldValue) !== withoutPressClasses(record.target.className);
      }

      update();
      surfaces.push(update);
      if (typeof root.MutationObserver === "function") {
        var observer = new root.MutationObserver(function (records) {
          if (records.some(stateMutation)) scheduleUpdate();
        });
        observer.observe(track, {
          attributes: true,
          attributeOldValue: true,
          attributeFilter: ["class", "aria-pressed", "aria-selected", "aria-current"],
          childList: true,
          subtree: true
        });
        track._ifChoiceObserver = observer;
      }
      if (typeof root.ResizeObserver === "function") {
        var resizeObserver = new root.ResizeObserver(scheduleUpdate);
        resizeObserver.observe(track);
        track._ifChoiceResizeObserver = resizeObserver;
      }
    }

    function scanChoices(scope) {
      (scope || document).querySelectorAll(trackSelector).forEach(bindTrack);
    }

    function repaintChoices() {
      surfaces.slice().forEach(function (paint) {
        paint();
      });
    }

    scanChoices(document);
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(repaintChoices).catch(function () {});
    }
    root.addEventListener("resize", repaintChoices, { passive: true });

    function springTarget(target) {
      if (!(target instanceof root.Element)) return null;
      var control = target.closest(interactiveSelector);
      return control && !control.matches(":disabled,[aria-disabled='true']") ? control : null;
    }

    var pointerPresses = new Map();
    var keyboardPresses = new Map();
    var releaseAnimations = new WeakMap();

    function hasPress(control) {
      return Array.from(pointerPresses.values()).includes(control) ||
        Array.from(keyboardPresses.values()).includes(control);
    }

    function releaseControl(control) {
      if (control && !hasPress(control)) control.classList.remove("is-pressing");
    }

    function releasePointer(pointerId) {
      var control = pointerPresses.get(pointerId);
      pointerPresses.delete(pointerId);
      releaseControl(control);
    }

    function releaseKeyboard(target) {
      var control = keyboardPresses.get(target);
      keyboardPresses.delete(target);
      releaseControl(control);
    }

    function releaseAllPresses() {
      pointerPresses.forEach(function (control) {
        control.classList.remove("is-pressing");
      });
      keyboardPresses.forEach(function (control) {
        control.classList.remove("is-pressing");
      });
      pointerPresses.clear();
      keyboardPresses.clear();
    }

    document.addEventListener("pointerdown", function (event) {
      if (event.button !== 0) return;
      var control = springTarget(event.target);
      if (control) {
        releaseAnimations.get(control)?.cancel();
        pointerPresses.set(event.pointerId, control);
        control.classList.add("is-pressing");
      }
    }, { passive: true });
    document.addEventListener("pointerup", function (event) {
      releasePointer(event.pointerId);
    }, { passive: true });
    document.addEventListener("pointercancel", function (event) {
      releasePointer(event.pointerId);
    }, { passive: true });
    document.addEventListener("click", function (event) {
      if (!event.isTrusted || reducedMotion.matches) return;
      var control = springTarget(event.target);
      if (!control || typeof control.animate !== "function") return;
      releaseAnimations.get(control)?.cancel();
      var bounce = control.animate([
        { scale: ".94", easing: "cubic-bezier(.15,.8,.3,1)" },
        { scale: "1.035", offset: .55, easing: "ease-out" },
        { scale: "1" }
      ], { duration: 265 });
      releaseAnimations.set(control, bounce);
    });
    document.addEventListener("keydown", function (event) {
      if (event.key !== " " && event.key !== "Enter") return;
      var control = springTarget(event.target);
      if (control) {
        keyboardPresses.set(event.target, control);
        control.classList.add("is-pressing");
      }
    });
    document.addEventListener("keyup", function (event) {
      if (event.key !== " " && event.key !== "Enter") return;
      releaseKeyboard(event.target);
    });
    document.addEventListener("focusout", function (event) {
      releaseKeyboard(event.target);
    }, true);
    root.addEventListener("blur", releaseAllPresses);
    root.addEventListener("pagehide", releaseAllPresses);

    document.addEventListener("keydown", function (event) {
      if (event.key !== "Escape") return;
      var openNav = document.querySelector(".nav-more[open]");
      if (!openNav) return;
      openNav.open = false;
      var summary = openNav.querySelector("summary");
      if (summary) summary.focus();
    });
    document.addEventListener("pointerdown", function (event) {
      var openNav = document.querySelector(".nav-more[open]");
      if (!openNav || openNav.contains(event.target)) return;
      openNav.open = false;
    }, { passive: true });
  }

  if (root.document.readyState === "loading") {
    root.document.addEventListener("DOMContentLoaded", initInteractions, { once: true });
  } else {
    initInteractions();
  }

  root.InterviewForgeUI = Object.freeze({
    showToast: showToast,
    renderError: renderError,
    renderSkeleton: renderSkeleton
  });
})(window);
