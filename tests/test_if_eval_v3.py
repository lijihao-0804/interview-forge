"""Synthetic operator ingress, leave-once and redaction tests. No external services."""

import hashlib
import json
import sqlite3
import uuid
from contextlib import closing
from unittest.mock import Mock

import pytest

from interview_forge.core.web_access import is_sensitive_path
from tests import test_coach_turns as turns
from tools.if_eval_v3 import batch, browser
from tools.if_eval_v3.receipts import Roster


def row():
    return {"case_key": str(uuid.uuid4()), "width": 1280, "kind": "text", "prompt": "合成样例"}


def plan(folder, rows):
    obj = {"v": 3, "run_key": uuid.uuid4().hex, "cases": rows}
    target = folder / (obj["run_key"] + ".json")
    return target, batch.persist(target, obj)


def test_scope():
    for url in [
        "/output/if-eval-v3/dev-links.json",
        "/output/if-eval-v5/dev-links.json",
        "/tools/if_eval_v3/playback.js",
        "/output/if-eval-v3/batch-x/example/playback.wav",
    ]:
        assert is_sensitive_path(url)


def test_scheduled_samples_only_allow_bounded_leading_digital_silence():
    # Byte-level fixture, including a quiet onset below the activity threshold.
    pcm = b"\x01\x00\x00\x00\xff\x7f\x00\x00"
    queue = {"bytes": len(pcm), "pcm_sha256": batch.digest(pcm)}
    assert browser.queue_matches(pcm, queue)
    assert browser.queue_matches(bytes(2880) + pcm, queue)
    assert not browser.queue_matches(bytes(2882) + pcm, queue)
    assert not browser.queue_matches(b"\x01\x00" + pcm, queue)
    assert not browser.queue_matches(pcm[:-2], queue)
    assert not browser.queue_matches(pcm[2:] + bytes(2), queue)
    assert not browser.queue_matches(pcm + bytes(2), queue)


def test_internal_quiet_excludes_both_edges():
    quiet = bytes(320)
    block = b"\xff\x00" * 160
    result = browser.activity(quiet * 3 + block + quiet * 2 + block + quiet * 5, 16000)
    assert result == {"duration_ms": 120, "onset_ms": 30, "last_end_ms": 70, "longest_quiet_ms": 20}
    assert browser.activity(quiet, 16000)["longest_quiet_ms"] is None


@pytest.mark.parametrize(
    "extra",
    [
        {"subject_id": str(uuid.uuid4())},
        {"conversation_id": "anything"},
        {"expected_answer": "anything"},
        {"kind": "voice", "wav": "../other.wav"},
        {"case_key": "other"},
        {"width": 390},
        {"width": 1280.0},
        {"prompt": " leading"},
        {"prompt": "x\r\ny"},
        {"prompt": "bad "},
        {"kind": "code"},
    ],
)
def test_reject_before_activation(tmp_path, extra):
    invoke = Mock()
    with pytest.raises((batch.Refused, ValueError)):
        batch.run(tmp_path, *plan(tmp_path, [row() | extra]), invoke)
    invoke.assert_not_called()
    assert not list(tmp_path.glob("*.activation"))


def test_approval_is_batch_specific(tmp_path):
    invoke = Mock()
    path, digest = plan(tmp_path, [row()])
    for approval in (("mismatch", "text", 1), (path.stem, "voice", 1), (path.stem, "text", 12)):
        with pytest.raises(batch.Refused, match="scope"):
            batch.run(tmp_path, path, digest, invoke, approved_batch=approval)
    invoke.assert_not_called()


def channel_cases(channel, count):
    cases = []
    for i in range(count):
        item = row() | {"width": (1280, 390)[i % 2]}
        if channel in {"project", "oral"}:
            del item["prompt"]
            item.update(kind="voice", wav="clip.wav", sha256="a" * 64)
            if channel == "project":
                item["brief"] = {"style": "project", "role": "测试员", "material": f"合成片段{i}"}
        else:
            item["kind"] = channel
        cases.append(item)
    return cases


@pytest.mark.parametrize("channel,cap", [("text", 10), ("ui", 10), ("project", 8), ("oral", 6)])
def test_operator_channel_caps_and_single_reservation(tmp_path, monkeypatch, channel, cap):
    monkeypatch.setattr(batch, "audio", lambda *_: bytes(3200))
    cases = channel_cases(channel, cap)
    kind = cases[0]["kind"]
    file, sha = plan(tmp_path, cases)
    call = Mock(return_value=None)
    with pytest.raises(batch.Refused, match="scope"):
        batch.run(tmp_path, file, sha, call, round_channel=channel)
    with pytest.raises(batch.Refused, match="count"):
        batch.read_plan(*plan(tmp_path, channel_cases(channel, cap + 1)), round_channel=channel)
    with pytest.raises(batch.Refused, match="scope"):
        batch.run(tmp_path, file, sha, call, approved_batch=(file.stem, kind, cap - 1), round_channel=channel)
    assert not list(tmp_path.glob("*.reserved")) and not list(tmp_path.glob("*.activation"))
    call.assert_not_called()
    results = batch.run(tmp_path, file, sha, call, approved_batch=(file.stem, kind, cap), round_channel=channel)
    assert len(results) == cap == call.call_count
    other, sha = plan(tmp_path, channel_cases(channel, 1))
    with pytest.raises(FileExistsError):
        batch.run(tmp_path, other, sha, call, approved_batch=(other.stem, kind, 1), round_channel=channel)
    with pytest.raises(batch.Refused, match="scope"):
        batch.run(tmp_path, other, sha, call)
    assert call.call_count == cap


def test_distinct_round_channels_share_the_activation_spool(tmp_path, monkeypatch):
    monkeypatch.setattr(batch, "audio", lambda *_: bytes(3200))
    call = Mock(return_value=None)
    for channel in ("text", "ui", "project", "oral"):
        cases = channel_cases(channel, 2)
        file, sha = plan(tmp_path, cases)
        batch.run(tmp_path, file, sha, call, approved_batch=(file.stem, cases[0]["kind"], 2), round_channel=channel)
    assert call.call_count == 8 and len(list(tmp_path.glob("*.reserved"))) == 4


def test_old_caps_and_voice_channel_separation(tmp_path, monkeypatch):
    monkeypatch.setattr(batch, "audio", lambda *_: bytes(3200))
    for channel, count in (("ui", 8), ("project", 6), ("oral", 6), ("text", 12)):
        assert len(batch.read_plan(*plan(tmp_path, channel_cases(channel, count)))[1]) == count
        with pytest.raises(batch.Refused, match="kind"):
            batch.read_plan(*plan(tmp_path, channel_cases(channel, count + 1)))
    for original, wrong in (("project", "oral"), ("oral", "project")):
        cases = channel_cases(original, 2)
        cases[-1] = channel_cases(wrong, 2)[1]
        with pytest.raises(batch.Refused, match="scope"):
            batch.read_plan(*plan(tmp_path, cases), round_channel=original)
    with pytest.raises(batch.Refused, match="scope"):
        batch.read_plan(*plan(tmp_path, [row()]), round_channel="voice")
    with pytest.raises(batch.Refused):
        batch.read_plan(*plan(tmp_path, [row() | {"round_channel": "text"}]))


def test_operator_budget_failure_stops_and_preserves_channel_reservation(tmp_path):
    file, sha = plan(tmp_path, channel_cases("ui", 2))
    call = Mock(side_effect=batch.Refused("budget"))
    kwargs = {"round_channel": "ui", "approved_batch": (file.stem, "ui", 2)}
    rows = batch.run(tmp_path, file, sha, call, **kwargs)
    assert len(rows) == 1 and rows[0]["error"] == "budget"
    assert len(list(tmp_path.glob("*.activation"))) == 1
    assert (tmp_path / "v4-ui.reserved").is_file()
    with pytest.raises(FileExistsError):
        batch.run(tmp_path, file, sha, call, **kwargs)
    call.assert_called_once()


def test_identity_and_checksum(tmp_path):
    item = row()
    file, digest = plan(tmp_path, [item, item | {"width": 390}])
    with pytest.raises(batch.Refused, match="case_key"):
        batch.read_plan(file, digest)
    file.write_bytes(file.read_bytes() + b"\n")
    with pytest.raises(batch.Refused, match="manifest"):
        batch.read_plan(file, digest)
    with pytest.raises(batch.Refused, match="identity"):
        Roster(tmp_path, tmp_path, ((1, "normal"), (2, "other")))


def test_one_attempt_even_if_missing_or_crashed(tmp_path):
    item = row()
    call = Mock(side_effect=RuntimeError("credential-never-log-this"))
    rows = batch.run(tmp_path, *plan(tmp_path, [item]), call)
    assert len(rows) == 1 and rows[0]["error"] == "operator_error"
    assert not any("credential-never-log-this" in p.read_text("utf8") for p in tmp_path.rglob("*.json"))
    with pytest.raises(FileExistsError):
        batch.run(tmp_path, *plan(tmp_path, [item]), call)
    call.assert_called_once()
    item = row()
    crash = Mock(side_effect=KeyboardInterrupt)
    with pytest.raises(KeyboardInterrupt):
        batch.run(tmp_path, *plan(tmp_path, [item]), crash)
    with pytest.raises(FileExistsError):
        batch.run(tmp_path, *plan(tmp_path, [item]), crash)
    crash.assert_called_once()


def test_no_component_is_distinct_from_render_timeout(tmp_path):
    page = Mock()
    with pytest.raises(batch.Refused, match="^no_component$"):
        browser.exercise_ui(page, tmp_path, {"interactive_view": None})
    page.locator.assert_not_called()
    cards = page.locator.return_value.locator.return_value
    cards.nth.return_value.wait_for.side_effect = browser.PlaywrightTimeout("private")
    with pytest.raises(batch.Refused, match="^component_render_timeout$"):
        browser.exercise_ui(page, tmp_path, {"interactive_view": {"blocks": [{"type": "graph"}]}})


@pytest.mark.parametrize("geometry,issue", [(None, "offscreen_component"), ({"full": False}, "component_clipped")])
def test_invisible_selection_is_never_counted_as_success(tmp_path, geometry, issue):
    card, page = Mock(), Mock()
    card.locator.return_value.evaluate.return_value = geometry
    page.screenshot.return_value = b"synthetic-frame"
    with pytest.raises(batch.Refused, match="^" + issue + "$"):
        browser.capture_surface(page, tmp_path, card, {"block": 0, "type": "graph"}, "before")
    assert (tmp_path / "block-0-before.png").read_bytes() == b"synthetic-frame"


def test_independent_component_failures_do_not_burn_the_next_case(tmp_path):
    items = [row() | {"kind": "ui", "width": (1280, 390)[i % 2]} for i in range(4)]
    codes = ["no_component", "no_component", "component_render_timeout"]
    call = Mock(side_effect=[*(batch.Refused(code) for code in codes), None])
    rows = batch.run(tmp_path, *plan(tmp_path, items), call)
    assert [r.get("error") for r in rows] == [*codes, None]
    assert call.call_count == 4 and rows[-1]["status"] == "ok"


@pytest.mark.parametrize("code", ["identity", "scope", "isolation", "revoke", "duplicate", "budget"])
def test_batch_stops_on_isolation(tmp_path, code):
    call = Mock(side_effect=batch.Refused(code))
    rows = batch.run(tmp_path, *plan(tmp_path, [row(), row() | {"width": 390}]), call)
    call.assert_called_once()
    assert len(rows) == 1 and rows[0]["status"] == "failed" and rows[0]["error"] == code
    assert len(list(tmp_path.glob("*.activation"))) == 1
    evidence = next(tmp_path.rglob("evidence.json"))
    assert hashlib.sha256(evidence.read_bytes()).hexdigest() == rows[0]["files"]["evidence.json"]


def test_subject_is_scoped_even_with_valid_session_id(tmp_path):
    path = tmp_path / "synthetic.db"
    accounts = ((1, "ifev3_" + "a" * 18), (2, "ifev3_" + "b" * 18))
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE users (id,username,is_active,role);
            CREATE TABLE coach_subjects (user_id,subject);
            CREATE TABLE coach_conversations (user_id,session_id,conversation_id,thread_id);
            CREATE TABLE coach_learning_sessions (session_id);
            CREATE TABLE coach_requests (session_id);
        """)
        db.executemany("INSERT INTO users VALUES (?,?,1,'user')", accounts)
        sid = "coach_" + uuid.uuid4().hex
        db.execute("INSERT INTO coach_subjects VALUES (1,?)", (str(uuid.uuid4()),))
        db.execute("INSERT INTO coach_conversations VALUES (1,?,?,NULL)", (sid, str(uuid.uuid4())))
    scope = Roster(path, tmp_path, accounts)
    assert scope.read(accounts[0][1], sid=sid)["subject_id"]
    with pytest.raises(batch.Refused, match="scope"):
        scope.read(accounts[1][1], sid=sid)
    with pytest.raises(batch.Refused, match="identity"):
        scope.read("ifev3_" + "c" * 18, sid=sid)


@pytest.mark.parametrize(
    "extra",
    [
        {"style": "mixed"},
        {"style": "fundamentals"},
        {"consent": True},
        {"role": " 岗位"},
        {"material": "可信摘要\n其他内容"},
        {"role": " "},
        {"material": "身份证 123456789012345678"},
        {"material": "角色" * 401},
        {"material": False},
        {"history": []},
    ],
)
def test_interview_rejects_ambiguous_or_private_fields(extra):
    with pytest.raises(batch.Refused, match="brief"):
        batch.Brief.parse({"style": "project", "role": "岗位", "material": "合成摘要"} | extra)


def test_brief_evidence_is_derived_once_from_exact_pre_audio_consent():
    spec = {"style": "project", "role": "测试工程师", "material": "两班交接，验收“重复处理”"}
    brief = batch.Brief.parse(spec)
    wire = {"consent": True, "type": "interview", **spec}
    initial = {"ready": 1, "up_bytes": 0, "commit": 0}
    for wrong in (
        {"consent": 1},
        {"consent": False},
        {"material": "另一项目"},
        {"history": []},
        {"role": "其他岗位"},
    ):
        with pytest.raises(batch.Refused):
            batch.verify_brief(wire | wrong, brief, initial, {})
    for changed in ({"ready": 0}, {"up_bytes": 2}, {"commit": 1}):
        with pytest.raises(batch.Refused):
            batch.verify_brief(wire, brief, initial | changed, {})
    evidence = {}
    batch.verify_brief(wire, brief, initial, evidence)
    raw = json.dumps(spec, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf8")
    assert evidence == {"brief_sha256": hashlib.sha256(raw).hexdigest(), "brief_consent": True}
    assert spec["material"] not in repr(brief)
    with pytest.raises(batch.Refused):
        batch.verify_brief(wire, brief, initial, evidence)
    with pytest.raises(batch.Refused):
        batch.verify_brief(wire, None, initial, {})


def test_browser_cannot_request_evaluation_or_specify_bindings():
    site = turns.CoachTurnTests()
    try:
        site.setUp()
        for key in (
            "case_key",
            "subject_id",
            "conversation_id",
            "run_id",
            "version_id",
            "eval",
            "eval_run_id",
            "dataset",
            "round_channel",
            "approved_batch",
            "score",
            "manifest",
            "activation_id",
            "voice_singleton",
            "provider",
        ):
            assert site.send(**{key: "synthetic"}).status_code == 400
            assert site.client.post("/api/chat/sessions", json={key: "synthetic"}).status_code == 400
        assert site.counts() == (0, 0, 0)
    finally:
        site.doCleanups()
