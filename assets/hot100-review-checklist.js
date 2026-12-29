/* Local-only persistence for every section of the Hot 100 review checklist. */
(function () {
  "use strict";

  var STORAGE_KEY = "forge.hot100.review-checklist.v1";
  var DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
  var root = document.querySelector(".review-checklist-page");
  if (!root) return;

  var status = root.querySelector("[data-review-checklist-status]");
  var defaultStatus = status ? status.textContent : "";
  var items = Array.prototype.slice.call(root.querySelectorAll(".review-checklist-item"));
  var storageAvailable = true;
  var state = {};

  function isValidDate(value) {
    if (typeof value !== "string" || !DATE_PATTERN.test(value)) return false;
    var parts = value.split("-").map(Number);
    var date = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
    return date.getUTCFullYear() === parts[0]
      && date.getUTCMonth() === parts[1] - 1
      && date.getUTCDate() === parts[2];
  }

  function itemKey(item, index) {
    return item.getAttribute("data-review-key") || "item-" + (index + 1);
  }

  function itemTitle(item) {
    var title = item.getAttribute("data-review-title");
    if (title) return title;
    var checkbox = item.querySelector("[data-review-check]");
    var label = checkbox ? checkbox.getAttribute("aria-label") || "" : "";
    return label.replace(/：已复习$/, "");
  }

  function normalizeEntry(entry) {
    if (!entry || typeof entry !== "object" || Array.isArray(entry)) return null;
    var checked = entry.checked === true;
    var sourceDates = Array.isArray(entry.dates) ? entry.dates : [entry.date];
    var uniqueDates = [];
    sourceDates.forEach(function (value) {
      if (isValidDate(value) && uniqueDates.indexOf(value) === -1) uniqueDates.push(value);
    });
    var dates = uniqueDates.sort();
    if (!checked && dates.length === 0) return null;
    return { checked: checked, dates: dates };
  }

  function normalizeState(value) {
    var normalized = {};
    if (!value || typeof value !== "object" || Array.isArray(value)) return normalized;
    Object.keys(value).forEach(function (key) {
      var entry = normalizeEntry(value[key]);
      if (entry) normalized[key] = entry;
    });
    return normalized;
  }

  function readState() {
    var raw;
    try {
      raw = window.localStorage.getItem(STORAGE_KEY);
    } catch (error) {
      storageAvailable = false;
      updateStorageNotice();
      return {};
    }
    if (!raw) return {};
    try {
      return normalizeState(JSON.parse(raw));
    } catch (error) {
      // Corrupt JSON is ignored; the next interaction replaces it with valid data.
      return {};
    }
  }

  function saveState() {
    state = normalizeState(state);
    if (!storageAvailable) return;
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (error) {
      storageAvailable = false;
      updateStorageNotice();
    }
  }

  function updateStorageNotice() {
    if (!status) return;
    status.textContent = storageAvailable
      ? defaultStatus
      : "浏览器本地存储不可用；勾选和日期仅在当前页面有效，刷新后会丢失。";
    status.classList.toggle("is-warning", !storageAvailable);
  }

  function getEntry(key, checkedFallback) {
    var entry = state[key];
    if (entry) return { checked: entry.checked, dates: entry.dates.slice() };
    return { checked: !!checkedFallback, dates: [] };
  }

  function persistEntry(key, entry) {
    var normalized = normalizeEntry(entry);
    if (normalized) state[key] = normalized;
    else delete state[key];
    saveState();
  }

  function itemControls(item) {
    return {
      checkbox: item.querySelector("[data-review-check]"),
      date: item.querySelector("[data-review-date]"),
      add: item.querySelector("[data-review-add-date]"),
      history: item.querySelector("[data-review-date-history]")
    };
  }

  function renderHistory(item, index) {
    var controls = itemControls(item);
    var history = controls.history;
    if (!history) return;
    var entry = state[itemKey(item, index)];
    var dates = entry ? entry.dates : [];
    var title = itemTitle(item);
    history.replaceChildren();
    history.hidden = dates.length === 0;
    dates.forEach(function (date) {
      var chip = document.createElement("li");
      chip.className = "review-date-chip";
      var value = document.createElement("time");
      value.dateTime = date;
      value.textContent = date;
      var remove = document.createElement("button");
      remove.type = "button";
      remove.className = "review-date-remove";
      remove.setAttribute("data-review-remove-date", date);
      remove.setAttribute("aria-label", "移除「" + title + "」的复习日期 " + date);
      remove.title = "移除该日期";
      remove.textContent = "×";
      chip.append(value, remove);
      history.append(chip);
    });
  }

  function applyItem(item, index) {
    var controls = itemControls(item);
    if (!controls.checkbox) return;
    var entry = state[itemKey(item, index)];
    controls.checkbox.checked = !!(entry && entry.checked);
    item.classList.toggle("is-completed", controls.checkbox.checked);
    renderHistory(item, index);
  }

  function applyAll(nextState) {
    state = nextState;
    items.forEach(function (item, index) {
      applyItem(item, index);
    });
  }

  items.forEach(function (item, index) {
    var controls = itemControls(item);
    if (!controls.checkbox || !controls.date || !controls.add || !controls.history) return;
    var key = itemKey(item, index);

    function syncAddButton() {
      controls.add.disabled = !isValidDate(controls.date.value);
    }

    controls.checkbox.addEventListener("change", function () {
      var entry = getEntry(key, controls.checkbox.checked);
      entry.checked = controls.checkbox.checked;
      persistEntry(key, entry);
      item.classList.toggle("is-completed", controls.checkbox.checked);
    });

    controls.date.addEventListener("input", syncAddButton);
    controls.date.addEventListener("change", syncAddButton);
    controls.date.addEventListener("keydown", function (event) {
      if (event.key !== "Enter" || controls.add.disabled) return;
      event.preventDefault();
      controls.add.click();
    });

    controls.add.addEventListener("click", function () {
      var date = controls.date.value;
      if (!isValidDate(date)) {
        syncAddButton();
        return;
      }
      var entry = getEntry(key, controls.checkbox.checked);
      if (entry.dates.indexOf(date) === -1) {
        entry.dates.push(date);
        entry.dates.sort();
        persistEntry(key, entry);
        renderHistory(item, index);
      }
      controls.date.value = "";
      syncAddButton();
      controls.date.focus();
    });

    controls.history.addEventListener("click", function (event) {
      var button = event.target.closest("[data-review-remove-date]");
      if (!button || !controls.history.contains(button)) return;
      var date = button.getAttribute("data-review-remove-date");
      var entry = getEntry(key, controls.checkbox.checked);
      entry.dates = entry.dates.filter(function (value) {
        return value !== date;
      });
      persistEntry(key, entry);
      renderHistory(item, index);
      controls.date.focus();
    });
  });

  applyAll(readState());

  window.addEventListener("storage", function (event) {
    if (event.key !== STORAGE_KEY && event.key !== null) return;
    applyAll(readState());
  });

  window.addEventListener("pageshow", function (event) {
    if (event.persisted) applyAll(readState());
  });
})();
