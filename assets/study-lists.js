/* Bind personal lists to one verified session. Reject late responses after a switch. */
(function () {
  "use strict";
  window.bindStudyView = function ({ clear, load, signedOut }) {
    let owner = "", epoch = 0, suspended = false;
    const identity = user => user?.username ? JSON.stringify([user.id, user.username]) : "";
    let timer;
    function expectSession() {
      clearTimeout(timer);
      timer = setTimeout(() => update({status:"error"}), 11500);
    }
    function invalidate() {
      epoch++;
      owner = "";
      clear();
    }
    function update(session) {
      if (suspended) return;
      const key = session?.status === "authenticated" && session.reason !== "cached" ?
        identity(session.user) : "";
      const pending = session?.status === "checking" || session?.reason === "cached";
      if (pending) expectSession();
      else clearTimeout(timer);
      if (key && key === owner) return;
      invalidate();
      if (!key) {
        if (!pending) signedOut(session);
        return;
      }
      owner = key;
      const generation = epoch;
      load(() => generation === epoch && owner === key);
    }
    function onChange(event) { update(event.detail); }
    document.addEventListener("interviewforge:auth-change", onChange);
    guardStudyPage(
      () => (window.InterviewForgeAuth || window.InterviewForgeGuestAuth)?.getState()?.user,
      () => { suspended = true; clearTimeout(timer); invalidate(); }
    );
    expectSession();
    const auth = window.InterviewForgeAuth;
    if (auth) update(auth.getState());
    else if (window.InterviewForgeGuestAuth) {
      window.InterviewForgeGuestAuth.ready().then(session => {
        if (!window.InterviewForgeAuth) update(session);
      });
    }
    return () => {
      const session = window.InterviewForgeAuth?.getState() || window.InterviewForgeGuestAuth?.getState();
      invalidate();
      if (session?.status !== "authenticated" || session.reason === "cached") {
        location.reload();
        return;
      }
      update(session);
    };
  };
})();
