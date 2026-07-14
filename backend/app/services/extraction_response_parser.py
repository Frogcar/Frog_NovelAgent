import json
import re
from typing import Any

from backend.app.schemas.extraction import PROJECT_PLAN_FIELDS, ExtractionResult


def parse_extraction_response(text: str) -> ExtractionResult:
    """Parse model JSON and repair harmless schema variations."""
    payload = _extract_json_object(text)
    candidates = payload.get("candidates")
    if not isinstance(candidates, list):
        raise ValueError("提炼结果缺少 candidates 数组")

    normalized = [_normalize_candidate(candidate) for candidate in candidates]
    return ExtractionResult.model_validate({"candidates": normalized})


def _extract_json_object(text: str) -> dict[str, Any]:
    value = text.strip()
    if value.startswith("```"):
        value = value.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        parsed = _decode_embedded_object(value)
    if not isinstance(parsed, dict):
        raise ValueError("提炼结果不是对象")
    return parsed


def _decode_embedded_object(value: str) -> Any:
    start = value.find("{")
    if start < 0:
        raise ValueError("提炼结果中没有 JSON 对象")
    parsed, _ = json.JSONDecoder().raw_decode(value[start:])
    return parsed


def _normalize_candidate(candidate: object) -> object:
    if not isinstance(candidate, dict):
        return candidate

    normalized = dict(candidate)
    payload = normalized.get("structuredPayload")
    if payload is None:
        payload = {}
    if isinstance(payload, dict):
        normalized["structuredPayload"] = {
            str(key): _stringify_payload_value(value) for key, value in payload.items() if value is not None
        }

    # Some OpenAI-compatible models merge the overall project concept into one
    # project_plan candidate and omit the destination field. Preserve it as
    # extraNotes instead of rejecting every otherwise valid candidate.
    if normalized.get("targetType") == "project_plan" and isinstance(normalized.get("structuredPayload"), dict):
        normalized["structuredPayload"]["field"] = resolve_project_plan_field(normalized["structuredPayload"])
    if normalized.get("targetType") == "stage" and isinstance(normalized.get("structuredPayload"), dict):
        chapter_count = normalized["structuredPayload"].get("expectedChapterCount")
        if chapter_count:
            normalized["structuredPayload"]["expectedChapterCount"] = str(_first_non_negative_int(chapter_count))
    return normalized


def resolve_project_plan_field(payload: dict[str, str]) -> str:
    requested = payload.get("field")
    embedded_fields = [field for field in PROJECT_PLAN_FIELDS if field in payload]
    if requested in PROJECT_PLAN_FIELDS and not (
        requested == "extraNotes" and any(field != "extraNotes" for field in embedded_fields)
    ):
        return requested
    if len(embedded_fields) == 1:
        return embedded_fields[0]
    return "extraNotes"


def _stringify_payload_value(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _first_non_negative_int(value: object) -> int:
    match = re.search(r"\d+", str(value))
    return int(match.group()) if match else 0
