"""Content-free receipts for a single turn. Never infer access from the model's answer."""

from __future__ import annotations

_SOURCES = (
    "problem",
    "page",
    "selection",
    "excerpt",
    "code",
    "frame",
    "project",
    "progress",
    "queue",
    "profile1",
    "profile7",
    "profile30",
)
_STATES = (
    "not_requested",
    "planned_missing",
    "invalid",
    "delivered",
    "unsupported",
    "not_offered",
    "unavailable",
    "site_invalid",
)


def capture(fields: dict, facts: dict | None, requested: bool) -> dict:
    """Snapshot exactly what the site is about to send, not what the browser offered."""
    selected = []
    page = fields.get("page_context")
    if page:
        selected.append("problem" if "problem_id" in page else "page")
        if "selected_text" in page:
            selected.append("selection")
        if "chapter_excerpt" in page:
            selected.append("excerpt")
    if "practice_snapshot" in fields:
        selected.append("code")
    if "view_event" in fields:
        selected.append("frame")
    if "learning_context" in fields and facts:
        selected.extend(key for key in ("progress", "queue", "project") if key in facts)
        if "profile" in facts:
            days = facts["profile"]["days"]
            if type(days) is not int or days not in (1, 7, 30):
                raise ValueError("画像周期无效。")
            selected.append(f"profile{days}")
    return {
        "sources": selected,
        "requested": requested,
        "offered": fields.get("presentation") == "interactive-v1",
    }


def _valid(item: object) -> bool:
    return (
        type(item) is dict
        and type(item.get("sources")) is list
        and len(item["sources"]) <= len(_SOURCES)
        and all(type(x) is str and x in _SOURCES for x in item["sources"])
        and len(set(item["sources"])) == len(item["sources"])
        and type(item.get("requested")) is bool
        and type(item.get("offered")) is bool
    )


def receipt(snapshot: object, run: dict, view: dict) -> dict | None:
    # Pre-upgrade turns have no snapshot. Do not reconstruct one using today's rules.
    if not _valid(snapshot) or set(snapshot) != {"sources", "requested", "offered"}:
        return None
    status = run.get("presentation_status")
    if not snapshot["offered"]:
        result = "not_offered" if snapshot["requested"] else "not_requested"
    elif view.get("interactive_view"):
        result = "delivered"
    elif run.get("interactive_view") is not None or status == "delivered":
        result = "site_invalid"
    elif type(status) is str and status in ("planned_missing", "invalid", "unsupported", "not_requested"):
        result = status
    else:
        result = "unavailable"
    return {**snapshot, "status": result}


def sanitize(data: dict, allowed: bool) -> None:
    data.pop("_dispatch_basis", None)
    item = data.pop("turn_basis", None)
    if not allowed or not _valid(item) or set(item) != {"sources", "requested", "offered", "status"}:
        return
    if type(item["status"]) is not str or item["status"] not in _STATES:
        return
    if item["status"] == "delivered" and not data.get("interactive_view"):
        item = {**item, "status": "site_invalid"}
    data["turn_basis"] = item
