/* Shared by the cockpit and the standalone reader. Never store report data. */
(function () {
  "use strict";
  function year(now = new Date()) {
    // Keep the December edition available through the following November.
    const local = new Date(now.getTime() + 8 * 3600000);
    return String(Math.max(2026, local.getUTCFullYear() - (local.getUTCMonth() === 11 ? 0 : 1)));
  }
  const key = (user, edition) => {
    const id = user?.id || user?.username;
    return id && /^\d{4}$/.test(edition) ? "if:annual:seen:" + edition + ":" + encodeURIComponent(id) : "";
  };
  function seen(user, edition) {
    const k = key(user, edition);
    if (!k) return true;
    try { return localStorage.getItem(k) === "1"; }
    catch { try { return sessionStorage.getItem(k) === "1"; } catch { return true; } }
  }
  function markSeen(user, edition) {
    const k = key(user, edition);
    if (!k) return;
    try { localStorage.setItem(k, "1"); }
    catch { try { sessionStorage.setItem(k, "1"); } catch { /* private browsing */ } }
  }
  function hasData(d) {
    if (!d || d.error) return false;
    return [d.active_days, d.total_seconds, d.total_problems, d.total_contents, d.total_submissions,
      d.total_reviews, d.favorites, d.mock_exams, d.submission_stats?.total, d.gym?.total,
      d.top_keywords?.length].some(n => Number(n) > 0) || !!d.latest_activity ||
      Object.values(d.daily_calendar || {}).some(n => n > 0) ||
      Object.values(d.module_distribution || {}).some(n => n > 0) ||
      Object.values(d.firsts || {}).some(Boolean);
  }
  window.ForgeAnnual = {year, seen, markSeen, hasData};
})();
