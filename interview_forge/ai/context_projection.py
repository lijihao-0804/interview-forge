"""LLMContext v2 projection and model-preparation observability helpers.

The functions here intentionally depend on the facade only at call time for
legacy patch points such as _messages and model_key.
"""
from __future__ import annotations

from interview_forge.ai.runtime import facade
from interview_forge.ai.config import AIConfig
from interview_forge.ai.errors import AIServiceError
from interview_forge.ai.token_counting import StructuredRequestBudget, estimate_text_tokens

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from interview_forge.ai.prompts import (
    CONTEXT_SCHEMA_VERSION,
    LLM_CONTEXT_VERSION,
    MAX_CONTEXT_PREVIEW_CHARS,
)



def _messages(context_json: str, repair: bool = False):
    return facade()._messages(context_json, repair=repair)


def model_key(config=None):
    return facade().model_key(config)

def _prune_empty(value: Any) -> Any:
    """Recursively remove empty transport noise while preserving zero and false."""
    if isinstance(value, Mapping):
        result = {str(k): _prune_empty(v) for k, v in value.items()}
        return {k: v for k, v in result.items() if v not in (None, "", [], {})}
    if isinstance(value, (list, tuple)):
        result = [_prune_empty(item) for item in value]
        return [item for item in result if item not in (None, "", [], {})]
    return value


def _compact_fact_for_case(case: Mapping[str, Any], trace: Mapping[str, Any]) -> dict[str, Any]:
    fact = trace.get("semantic_fact", {})
    fact = fact if isinstance(fact, Mapping) else {}
    case_type = str(case.get("case_type", ""))
    common = {"problem_id", "module_id", "content_id", "title", "module_title", "category", "difficulty"}
    dynamic = {
        "due_overdue": {"due", "overdue", "overdue_days", "next_due_date", "content_due_date", "problem_round_count", "content_round_count", "last_activity_at"},
        "repeat_wa": {"wa_count", "submit_count", "ever_ac", "last_wa_at", "last_activity_at"},
        "wa_after_ac": {"wa_after_ac_count", "wa_after_latest_ac_count", "last_ac_at", "last_wa_at", "last_submission_status"},
        "view_without_ac": {"view_count", "view_days", "ever_ac", "last_activity_at"},
        "stalled_module": {"module_completion_ratio", "module_due_count", "module_overdue_count", "module_last_activity_at"},
    }.get(case_type, {"last_activity_at"})
    result = {"ref": str(case.get("ref")), "case_type": case_type}
    for key in sorted(common | dynamic):
        if key in fact:
            result[key] = fact[key]
    if not result.get("title") and trace.get("label"):
        result["title"] = str(trace.get("label"))[:160]
    return _prune_empty(result)


def _semantic_coverage(digest: Mapping[str, Any]) -> dict[str, Any]:
    coverage = digest.get("coverage", {})
    coverage = coverage if isinstance(coverage, Mapping) else {}
    source = coverage.get("source_data_missing", {})
    source = source if isinstance(source, Mapping) else {}
    omitted = coverage.get("context_budget_omitted", {})
    omitted = omitted if isinstance(omitted, Mapping) else {}
    source_missing = bool(source.get("tables") or source.get("schema_incompatible"))
    details_sampled = any(isinstance(v, (int, float)) and v > 0 for v in omitted.values())
    return {
        "source_missing": source_missing,
        "source_missing_note": "部分源数据不可用，结论覆盖受限。" if source_missing else "",
        "representative_cases_only": True,
        "details_sampled": details_sampled,
        "context_budget_omitted": details_sampled,
    }


def _build_llm_context(
    context: Mapping[str, Any],
    *,
    include_user_request: bool = True,
) -> dict[str, Any]:
    if not isinstance(context, Mapping) or context.get("context_schema_version") != CONTEXT_SCHEMA_VERSION:
        raise ValueError("上下文协议不正确")
    if context.get("task") != "learning_diagnosis":
        raise ValueError("当前模型投影只支持学习诊断")
    digest = context.get("diagnostic_digest", {})
    digest = digest if isinstance(digest, Mapping) else {}
    trace_map = context.get("trace_map", {})
    trace_map = trace_map if isinstance(trace_map, Mapping) else {}
    cases = [item for item in digest.get("representative_cases", []) if isinstance(item, Mapping)]
    compact_facts = [
        _compact_fact_for_case(case, trace_map[str(case.get("ref"))])
        for case in cases
        if str(case.get("ref")) in trace_map and isinstance(trace_map[str(case.get("ref"))], Mapping)
    ]
    fact_refs = {str(fact.get("ref")) for fact in compact_facts}
    clean_cases = [
        {key: item.get(key) for key in ("ref", "case_type", "severity", "title")}
        for item in cases
        if str(item.get("ref")) in fact_refs
    ]
    anomalies: list[dict[str, Any]] = []
    for item in digest.get("anomalies", []) if isinstance(digest.get("anomalies"), list) else []:
        if not isinstance(item, Mapping):
            continue
        clean = dict(item)
        clean["example_refs"] = [
            str(ref) for ref in item.get("example_refs", []) if str(ref) in fact_refs
        ][:3]
        anomalies.append(_prune_empty(clean))
    quality_notes = digest.get("data_quality_notes", [])
    quality = {"status": "attention", "notes": quality_notes} if quality_notes else {"status": "ok"}
    profile = context.get("profile")
    preferences = {key: profile[key] for key in ("learning_goal", "available_minutes", "preferred_language")
                   if isinstance(profile, Mapping) and key in profile}
    result = {
        "llm_context_version": LLM_CONTEXT_VERSION,
        "task": "learning_diagnosis",
        "as_of": context.get("data_as_of"),
        "diagnostic_digest": {
            "overview": digest.get("overview"),
            "review_backlog": digest.get("review_backlog"),
            "overdue_distribution": digest.get("overdue_distribution"),
            "round_distribution": digest.get("round_distribution"),
            "representative_cases": clean_cases,
        },
        "compact_facts": compact_facts,
        "anomalies": anomalies,
        "coverage": _semantic_coverage(digest),
        "data_quality": quality,
        "profile": preferences,
    }
    if include_user_request:
        result["user_request"] = context.get("user_request")
    return _prune_empty(result)


CHAT_CONTEXT_VERSION = "learning-chat-context-v1"

_CHAT_FACT_KEYS = frozenset(
    {
        "entity_type",
        "problem_id",
        "title",
        "module_title",
        "category",
        "difficulty",
        "mark",
        "due",
        "overdue",
        "overdue_days",
        "next_due_date",
        "content_due_date",
        "problem_round_count",
        "content_round_count",
        "last_activity_at",
        "last_completed_at",
        "last_submission_status",
        "wa_count",
        "submit_count",
        "ever_ac",
        "wa_after_ac_count",
        "wa_after_latest_ac_count",
        "last_wa_at",
        "last_ac_at",
        "view_count",
        "view_days",
        "pass_rate",
        "module_total_contents",
        "module_started_contents",
        "module_completed_contents",
        "module_completion_ratio",
        "module_due_count",
        "module_overdue_count",
        "module_last_activity_at",
        "started",
        "completed",
        "confidence",
    }
)
_CHAT_SIGNAL_KEYS = frozenset(
    {
        "signal_type",
        "entity_type",
        "problem_id",
        "severity",
        "confidence",
        "window",
        "window_end",
        "reason_code",
    }
)
_CHAT_PROFILE_KEYS = frozenset({"learning_goal", "available_minutes", "preferred_language"})
_CHAT_FORBIDDEN_KEYS = frozenset(
    {
        "trace_map",
        "evidence",
        "evidence_ids",
        "metric_ids",
        "selection_reasons",
        "rule_version",
        "signal_id",
        "snapshot_hash",
        "omitted",
        "meta",
    }
)


def _safe_chat_value(value: Any, *, depth: int = 0) -> Any:
    """Copy only bounded, non-trace material into the chat projection."""
    if depth > 4:
        return None
    if isinstance(value, Mapping):
        result: dict[str, Any] = {}
        for raw_key, raw_value in list(value.items())[:40]:
            key = str(raw_key)
            if key in _CHAT_FORBIDDEN_KEYS or key.endswith("_ids"):
                continue
            child = _safe_chat_value(raw_value, depth=depth + 1)
            if child not in (None, "", [], {}):
                result[key[:80]] = child
        return result
    if isinstance(value, (list, tuple)):
        return [
            child
            for child in (
                _safe_chat_value(item, depth=depth + 1) for item in list(value)[:32]
            )
            if child not in (None, "", [], {})
        ]
    if isinstance(value, str):
        return value[:500]
    if isinstance(value, (bool, int, float)):
        return value
    return None


def _safe_chat_fact(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        return {}
    return _prune_empty(
        {
            key: _safe_chat_value(value.get(key))
            for key in _CHAT_FACT_KEYS
            if key in value
        }
    )


def _safe_chat_signal(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        return {}
    return _prune_empty(
        {
            key: _safe_chat_value(value.get(key))
            for key in _CHAT_SIGNAL_KEYS
            if key in value
        }
    )


def _safe_chat_digest(value: Any) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        return {}
    allowed = {
        "version",
        "overview",
        "review_backlog",
        "overdue_distribution",
        "round_distribution",
        "coverage",
        "representative_cases",
        "anomalies",
        "data_quality_notes",
    }
    return _prune_empty(
        {
            key: _safe_chat_value(value.get(key))
            for key in allowed
            if key in value
        }
    )


def _trim_chat_projection(projection: dict[str, Any], max_chars: int) -> dict[str, Any]:
    """Fit the public projection without dropping data-quality disclosure."""
    limit = max(256, int(max_chars))

    def serialized() -> str:
        return json.dumps(projection, ensure_ascii=False, separators=(",", ":"))

    # The related list is a subset of the ranked facts. Discard duplicates
    # before evicting a higher-ranked module, content item, or problem.
    for key in ("related_problem_facts", "signals", "selected_facts"):
        while len(serialized()) > limit and projection.get(key):
            projection[key].pop()
    digest = projection.get("diagnostic_digest")
    if isinstance(digest, dict):
        for key in ("anomalies", "representative_cases"):
            while len(serialized()) > limit and digest.get(key):
                digest[key].pop()
    if len(serialized()) <= limit:
        return projection

    # The remaining fields are deliberately small, but a hostile title or
    # profile value must not defeat the hard projection bound.
    projection["selected_facts"] = []
    projection["related_problem_facts"] = []
    projection["signals"] = []
    projection["diagnostic_digest"] = {}
    projection["profile"] = {}
    if len(serialized()) <= limit:
        return projection

    quality = projection.get("data_quality")
    status = quality.get("status") if isinstance(quality, Mapping) else None
    projection["data_quality"] = {"status": str(status or "unknown")[:48]}
    if len(serialized()) <= limit:
        return projection

    # This branch is only reachable for an unusually tiny caller-supplied
    # limit.  Keep the contract markers and quality status rather than
    # returning an oversized string.
    task = str(projection.get("task", ""))[:64]
    projection.clear()
    projection.update(
        {
            "llm_context_version": CHAT_CONTEXT_VERSION,
            "task": task,
            "data_quality": {"status": str(status or "unknown")[:48]},
        }
    )
    return projection


def project_learning_context_for_chat(
    context: Mapping[str, Any],
    *,
    include_user_request: bool = False,
    max_chars: int = 12_000,
) -> dict[str, Any]:
    """Project compiler output into bounded, untrusted chat context.

    The compiler remains the source of truth.  This adapter intentionally
    sends only human-meaningful facts and diagnostics to chat; trace maps,
    evidence objects, internal IDs, and debug metadata stay server-side.
    """
    if not isinstance(context, Mapping) or context.get("context_schema_version") != CONTEXT_SCHEMA_VERSION:
        raise ValueError("上下文协议不正确")
    task = str(context.get("task") or "")
    if not task:
        raise ValueError("上下文任务不正确")

    if task == "learning_diagnosis":
        base = _build_llm_context(context, include_user_request=include_user_request)
        digest = base.get("diagnostic_digest", {})
    else:
        digest = context.get("diagnostic_digest")
        if not isinstance(digest, Mapping) or not digest:
            digest = {"overview": context.get("summary", {})}
    facts = [
        safe
        for raw in context.get("facts", [])
        if (safe := _safe_chat_fact(raw))
    ]
    signals = [
        safe
        for raw in context.get("signals", [])
        if (safe := _safe_chat_signal(raw))
    ]
    projection: dict[str, Any] = {
        "llm_context_version": CHAT_CONTEXT_VERSION,
        "task": task,
        "as_of": context.get("data_as_of"),
        "diagnostic_digest": _safe_chat_digest(digest),
        "selected_facts": facts,
        "related_problem_facts": [
            fact for fact in facts if fact.get("entity_type") == "problem"
        ],
        "signals": signals,
        "data_quality": _safe_chat_value(context.get("data_quality", {})),
        "profile": _safe_chat_value(
            {
                key: context.get("profile", {}).get(key)
                for key in _CHAT_PROFILE_KEYS
                if isinstance(context.get("profile"), Mapping)
                and key in context.get("profile", {})
            }
        ),
    }
    if include_user_request:
        projection["user_request"] = _safe_chat_value(context.get("user_request"))
    return _trim_chat_projection(_prune_empty(projection), max_chars)


def _projection_json(projection: Mapping[str, Any]) -> str:
    from interview_forge.ai.chat.coach_context import contains_private_text

    if contains_private_text(projection):
        raise ValueError("学习资料包含疑似凭据或个人标识，请移除后重试。")
    serialized = json.dumps(projection, ensure_ascii=False, separators=(",", ":"))
    forbidden = ("evidence:", "signal:", "metric:", '"trace_map"', '"selection_reasons"', '"rule_version"')
    # A quoted user request may legitimately ask what “metric:” means. It
    # cannot expose a server trace. Continue checking all server-derived
    # fields before any of them reach a model or compatibility caller.
    server_data = (
        json.dumps({k: v for k, v in projection.items() if k != "user_request"}, ensure_ascii=False)
        if "user_request" in projection else serialized
    )
    if any(token in server_data for token in forbidden):
        raise ValueError("模型上下文包含内部追溯字段")
    # Include escaping in the token budget for both original and repair calls.
    # JSON round-trips the exact text without letting a title close the data tag.
    return serialized.replace("<", "\\u003c").replace(">", "\\u003e")


def _context_json(context: Mapping[str, Any]) -> str:
    serialized = _projection_json(_build_llm_context(context))
    if len(serialized) > MAX_CONTEXT_PREVIEW_CHARS:
        raise ValueError("上下文超出允许范围")
    return serialized


@dataclass(frozen=True)
class DiagnosisRequest:
    context_json: str
    visible_refs: frozenset[str]
    messages: list[tuple[str, str]]
    repair_messages: list[tuple[str, str]]
    prompt_tokens: int
    repair_tokens: int


def prepare_diagnosis_request(
    context: Mapping[str, Any], budget: StructuredRequestBudget, schema: Mapping[str, Any] | None,
) -> DiagnosisRequest:
    """Keep the request, coverage and evidence closure intact in both model attempts."""
    omitted = context.get("omitted") or {}
    request_omission = omitted.get("user_request") or {}
    if request_omission.get("truncated_chars"):
        raise AIServiceError("context_budget_exceeded", "本次分析要求未能完整保留，请缩短后重试。")
    profile_omission = omitted.get("profile") or {}
    if profile_omission.get("truncated_chars") or profile_omission.get("budget_omitted_fields"):
        raise AIServiceError("context_budget_exceeded", "本次学习目标或限制未能完整保留，请缩短后重试。")

    projection = _build_llm_context(context)
    summary = projection.setdefault("diagnostic_digest", {})
    cases = summary.pop("representative_cases", [])
    facts = projection.pop("compact_facts", [])
    anomalies = projection.pop("anomalies", [])

    def prepare(candidate: dict[str, Any]) -> DiagnosisRequest | None:
        text = _projection_json(_prune_empty(candidate))
        if len(text) > MAX_CONTEXT_PREVIEW_CHARS:
            return None
        repair_messages = _messages(text, repair=True)
        repair_tokens = budget.estimate(repair_messages, schema)
        if not budget.fits(repair_tokens):
            return None
        messages = _messages(text)
        prompt_tokens = budget.estimate(messages, schema)
        if not budget.fits(prompt_tokens):
            return None
        refs = frozenset(fact["ref"] for fact in candidate.get("compact_facts", []))
        return DiagnosisRequest(text, refs, messages, repair_messages, prompt_tokens, repair_tokens)

    complete = prepare({
        **projection, "diagnostic_digest": {**summary, "representative_cases": cases},
        "compact_facts": facts, "anomalies": anomalies,
    })
    if complete is not None:
        return complete

    # The overview, quality status, real source coverage, profile and complete
    # user request have priority. The compiler already ranks representative
    # cases by type and severity. Admit entire cases, never fragments of JSON.
    aggregate_sections = {
        key: summary.pop(key) for key in ("review_backlog", "overdue_distribution", "round_distribution")
        if key in summary
    }
    projection["coverage"].update(details_sampled=True, context_budget_omitted=True)
    admitted = prepare(projection)
    if admitted is None:
        raise AIServiceError("context_budget_exceeded", "当前模型窗口无法容纳完整的分析要求、资料范围及输出，请缩短要求或使用规则分析。")

    selected_cases: list[dict[str, Any]] = []
    selected_facts: list[dict[str, Any]] = []
    # Some entities have several signal types with different observed values.
    # Match cases to their own facts rather than treating a shared ref as a
    # unique case or joining an omitted case's measurements to another type.
    for case, fact in zip(cases, facts, strict=True):
        summary["representative_cases"] = selected_cases + [case]
        projection["compact_facts"] = selected_facts + [fact]
        trial = prepare(projection)
        if trial is not None:
            selected_cases.append(case)
            selected_facts.append(fact)
            admitted = trial
    summary["representative_cases"] = selected_cases
    projection["compact_facts"] = selected_facts
    if facts and not selected_facts:
        raise AIServiceError("context_budget_exceeded", "当前模型窗口无法完整容纳分析要求与一组案例依据，已保留规则分析。")
    for key, section in aggregate_sections.items():
        summary[key] = section
        trial = prepare(projection)
        if trial is None:
            del summary[key]
        else:
            admitted = trial
    selected_anomalies = []
    for item in anomalies:
        refs = [ref for ref in item.get("example_refs", []) if ref in admitted.visible_refs]
        if item.get("example_refs") and not refs:
            continue
        anomaly = {**item, "example_refs": refs}
        projection["anomalies"] = selected_anomalies + [anomaly]
        trial = prepare(projection)
        if trial is not None:
            selected_anomalies.append(anomaly)
            admitted = trial
    return admitted


def _model_projection_debug(context: Mapping[str, Any], context_json: str, config: AIConfig) -> dict[str, Any]:
    """Return non-sensitive observability fields for the final model projection."""
    included: dict[str, int] = {}
    projection = json.loads(context_json)
    for key in ("diagnostic_digest", "compact_facts", "anomalies", "coverage", "data_quality", "profile", "user_request"):
        value = projection.get(key)
        if isinstance(value, (list, tuple, dict)):
            included[key] = len(value)
        elif value not in (None, ""):
            included[key] = 1
        else:
            included[key] = 0
    model_context_hash = hashlib.sha256(context_json.encode("utf-8")).hexdigest()
    first_messages = _messages(context_json, repair=False)
    prompt_material = json.dumps(
        [{"role": role, "content": content} for role, content in first_messages],
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )
    return {
        "final_context_chars": len(context_json),
        "estimated_tokens": estimate_text_tokens(prompt_material),
        "included_sections": included,
        "prompt_hash": hashlib.sha256(prompt_material.encode("utf-8")).hexdigest(),
        "context_hash": model_context_hash,
        "model_key": model_key(config),
        "llm_context_version": LLM_CONTEXT_VERSION,
        "sections_not_sent": ["summary", "facts", "signals", "evidence", "selection_reasons", "trace_map", "omitted", "meta"],
    }
