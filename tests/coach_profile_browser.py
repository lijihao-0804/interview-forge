"""Local TestClient for the Chrome fixture. No listener and no real accounts."""
import json
import sys

from tests.test_coach_profile import CoachProfileTests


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
