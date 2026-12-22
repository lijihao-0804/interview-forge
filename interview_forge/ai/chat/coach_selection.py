"""Resolve an explicit, single-use UI selection to the owner's completed Coach turn."""
from __future__ import annotations

import json
import re
from contextlib import closing
from pathlib import Path

from interview_forge.ai.chat import coach_access, coach_client, coach_teaching
from interview_forge.ai.chat.coach_bindings import prepare_request
from interview_forge.ai.chat.coach_context import check_inputs
from interview_forge.ai.errors import AIServiceError
from interview_forge.core.runtime import server_runtime


def unsupported() -> AIServiceError:
    return AIServiceError("coach_selection_invalid", "请重新选择有效步骤，单独发送问题，不要混用其他操作或附件。", status=422)


def validate(event: object) -> None:
    """Only a site stream_message_id is public. Never accept platform identifiers."""
    required = {"message_id", "block", "frame"}
    if (type(event) is not dict or event.keys() not in (required, required | {"sample"}, required | {"cue"})
            or type(event["message_id"]) is not str or not re.fullmatch("[a-f0-9]{32}", event["message_id"])
            or not coach_teaching._index(event["block"], 4) or not coach_teaching._index(event["frame"], 4096)):
        raise unsupported()
    if "cue" in event:
        if not coach_teaching._label(event["cue"], 120):
            raise unsupported()
        check_inputs({"message": event["cue"]})
    if "sample" in event:
        sample = event["sample"]
        if (type(sample) is not dict or sample.get("type") != "example" or "input" not in sample
                or not coach_teaching.validated_interactive({"v": 1, "blocks": [sample]})):
            raise unsupported()
        if isinstance(sample["input"], str):
            check_inputs({"message": sample["input"]})


def _last_example_frame(block: dict) -> int:
    if "input" not in block:
        return 0  # An unparameterized preset identifies a topic only.
    data = block["input"]
    if block["kind"] != "binary_search":
        return len(data)
    left, right, count = 0, len(data) - 1, 0
    while left <= right:
        mid = (left + right) // 2
        count += 1
        if data[mid] == block["target"]:
            break
        if data[mid] < block["target"]:
            left = mid + 1
        else:
            right = mid - 1
    return count


def matches(view: dict, event: dict) -> bool:
    if event["block"] >= len(view["blocks"]):
        return False
    block = view["blocks"][event["block"]]
    kind, frame = block["type"], event["frame"]
    if "cue" in event and kind != "animation":
        return False
    if "sample" in event and (kind != "example" or event["sample"]["kind"] != block["kind"]):
        return False
    if kind == "animation":
        return frame == 0 or "cue" in event
    if kind == "example":
        return frame <= _last_example_frame(event.get("sample", block))
    field = {"trace": "frames", "graph": "steps", "table": "rows", "sequence": "items", "bars": "values"}[kind]
    return frame < len(block[field])


def _source(db: Path, sid: str, event: dict):
    with closing(server_runtime.connect(db)) as conn:
        rows = conn.execute(
            """SELECT r.client_request_id,r.payload_hash,r.result_json,m.metadata_json
               FROM chat_request_ledger r JOIN chat_messages m
                 ON m.session_id=r.session_id AND m.id=r.assistant_message_id AND m.role='assistant'
               WHERE r.session_id=? AND r.turn_id=? AND r.status='completed' LIMIT 2""",
            (sid, event["message_id"]),
        ).fetchall()
    if len(rows) != 1:
        raise coach_client.not_found()
    row = rows[0]
    try:
        meta = json.loads(row["metadata_json"], object_pairs_hook=coach_client._unique_fields)
        done = json.loads(row["result_json"], object_pairs_hook=coach_client._unique_fields)["done"]
        for item, field in ((meta, "stream_message_id"), (done, "message_id")):
            if item[field] != event["message_id"] or item["usage"]["backend"] != "agenthub":
                raise coach_client.not_found()
            if "teaching_view" in item or not coach_teaching.validated_interactive(item.get("interactive_view")):
                raise unsupported()
        if meta["interactive_view"] != done["interactive_view"]:
            raise coach_client.not_found()
    except (ValueError, KeyError, TypeError, AttributeError):
        raise coach_client.not_found() from None
    if not matches(meta["interactive_view"], event):
        raise unsupported()
    return row["client_request_id"], row["payload_hash"]


async def resolve(owner: int, db: Path, sid: str, event: dict) -> dict:
    # Existing-only lookup checks the original request hash, authenticated user,
    # active session, conversation and durable Run binding. It cannot create a thread.
    coach_access.check_session(owner, sid)
    key, fingerprint = _source(db, sid, event)
    source = await prepare_request(owner, sid, key, fingerprint, existing=True)
    coach_access.check_binding(source)
    if not source.run_id or not source.run_id.int or not source.turn_id or not source.version_id:
        raise coach_client.not_found()
    return {"run_id": str(source.run_id), **{k: v for k, v in event.items() if k != "message_id"}}
