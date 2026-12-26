"""Local TestClient for the Chrome fixture. No listener and no real accounts."""
import json
import sqlite3
import sys
from contextlib import closing
from datetime import timedelta

from tests.test_coach_profile import CoachProfileTests


def add_stack_evidence(case, step):
    """Keep the three self-reported independent problems fixed across A/B."""
    independent = (20, 155, 232)
    assisted = 394
    yesterday = (case.day - timedelta(days=1)).isoformat()
    if step == "base":
        rows = [(pid, status, case.today) for pid in independent for status in ("wa", "ac")]
        rows.append((assisted, "ac", case.today))
    elif step == "repeat":
        rows = [(assisted, "ac", case.today)] * 8
    elif step == "other":
        # A pass without a label, and yesterday's superseded label for the same problem.
        rows = [(739, "ac", case.today), (assisted, "ac", yesterday)]
    else:
        raise ValueError("Unknown attribution fixture")
    with closing(sqlite3.connect(case.site.db)) as db, db:
        db.executemany("INSERT INTO submissions(problem_id,status,submitted_at) VALUES(?,?,?)",
                       [(pid, status, day + "T09:00:00+08:00") for pid, status, day in rows])
    if step == "base":
        for pid in (*independent, assisted):
            mode = "assisted" if pid == assisted else "independent"
            response = case.record(case.panel()["revision"], problem_id=pid, completion=mode, error="none")
            case.assertEqual(response.status_code, 200)
    elif step == "other":
        response = case.record(case.panel()["revision"], problem_id=assisted, date=yesterday,
                               completion="independent", error="none")
        case.assertEqual(response.status_code, 200)


def main():
    case = CoachProfileTests()
    case.setUp()
    try:
        case.seed()
        # A second ordinary session remains available after withdrawal.
        case.client.post("/api/chat/sessions", json={})
        for line in sys.stdin:
            request = json.loads(line)
            path = request["path"]
            if path == "/fixture/counts":
                reply = {"status":200,"text":json.dumps([case.site.counts(),len(case.site.hub.sent)])}
            elif path == "/fixture/attribution" and request["method"] == "POST":
                add_stack_evidence(case, request["body"]["step"])
                reply = {"status": 200, "text": "{}"}
            else:
                assert path.startswith("/api/chat/") or path == "/api/me"
                kwargs = {"json":request["body"]} if request.get("body") is not None else {}
                response = case.client.request(request["method"], path, follow_redirects=False, **kwargs)
                reply = {"status":response.status_code,"text":response.text}
            print(json.dumps(reply),flush=True)
    finally:
        case.doCleanups()


if __name__ == "__main__":
    main()
