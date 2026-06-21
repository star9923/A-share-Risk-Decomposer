from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from a_share_risk_domain.models import AnalysisSnapshot, InputBundle


CLAUDE_CODE_PRESET_MODELS = [
    {"id": "claude-opus-4-8", "name": "Claude Opus 4.8"},
    {"id": "claude-sonnet-4-6", "name": "Claude Sonnet 4.6"},
    {"id": "claude-haiku-4-5-20251001", "name": "Claude Haiku 4.5"},
    {"id": "claude-3-7-sonnet", "name": "Claude 3.7 Sonnet"},
    {"id": "claude-3-5-sonnet", "name": "Claude 3.5 Sonnet"},
]

KNOWN_COMPAT_SUFFIXES = [
    "/api/claudecode",
    "/api/anthropic",
    "/apps/anthropic",
    "/api/coding",
    "/claudecode",
    "/anthropic",
    "/step_plan",
    "/coding",
    "/claude",
]


def enhance_with_configured_ai(
    snapshot: AnalysisSnapshot,
    bundle: InputBundle,
    settings: dict[str, Any] | None = None,
) -> AnalysisSnapshot:
    config = configured_provider(settings)
    if config is None:
        return snapshot

    try:
        snapshot.ai_summary = request_ai_summary(
            api_key=config["api_key"],
            model=config["model"],
            api_endpoint=config["api_endpoint"],
            send_user_agent=bool(config["send_user_agent"]),
            snapshot=snapshot,
            bundle=bundle,
            timeout=float(config["timeout"]),
        )
        snapshot.ai_status = "ai_enhanced"
        snapshot.ai_model = config["model"]
        snapshot.ai_error = None
    except Exception as exc:  # pragma: no cover - real provider failures are environment-specific
        snapshot.ai_status = "ai_failed_fallback"
        snapshot.ai_model = config["model"]
        snapshot.ai_error = str(exc)
    return snapshot


def configured_provider(settings: dict[str, Any] | None) -> dict[str, Any] | None:
    if settings and settings.get("api_key") and settings.get("default_model"):
        return {
            "api_key": str(settings["api_key"]),
            "model": str(settings["default_model"]),
            "api_endpoint": normalize_chat_endpoint(str(settings.get("api_endpoint") or "")),
            "send_user_agent": bool(settings.get("send_user_agent")),
            "timeout": os.environ.get("A_SHARE_RISK_LLM_TIMEOUT", "20"),
        }

    api_key = os.environ.get("A_SHARE_RISK_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY")
    model = os.environ.get("A_SHARE_RISK_LLM_MODEL")
    if not api_key or not model:
        return None
    endpoint = os.environ.get("A_SHARE_RISK_LLM_API_ENDPOINT")
    if not endpoint:
        base_url = os.environ.get("A_SHARE_RISK_LLM_BASE_URL", "https://api.openai.com/v1")
        endpoint = normalize_chat_endpoint(base_url)
    return {
        "api_key": api_key,
        "model": model,
        "api_endpoint": normalize_chat_endpoint(endpoint),
        "send_user_agent": os.environ.get("A_SHARE_RISK_LLM_SEND_USER_AGENT") in {"1", "true", "True"},
        "timeout": os.environ.get("A_SHARE_RISK_LLM_TIMEOUT", "20"),
    }


def request_ai_summary(
    *,
    api_key: str,
    model: str,
    api_endpoint: str,
    send_user_agent: bool,
    snapshot: AnalysisSnapshot,
    bundle: InputBundle,
    timeout: float,
) -> str:
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是A股风险拆解助手。只做教育性风险分析，不给个性化买卖指令，不预测确定涨跌。"
                    "严格区分位置、性质、资金、逻辑、周期和三态对策；不要编造输入中没有的数据。"
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "symbol": snapshot.symbol,
                        "name": bundle.quote.name,
                        "as_of_date": snapshot.as_of_date,
                        "classification": snapshot.classification,
                        "risk_flags": snapshot.risk_flags,
                        "scores": snapshot.scores,
                        "features": snapshot.features,
                        "skill_context": snapshot.skill_context,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "temperature": 0.2,
    }
    raw = post_json(
        endpoint=api_endpoint,
        payload=payload,
        api_key=api_key,
        send_user_agent=send_user_agent,
        timeout=timeout,
    )
    data = json.loads(raw)
    content = extract_chat_content(data)
    if not content:
        raise RuntimeError("LLM response content is empty")
    return content


def test_chat_connection(
    *,
    api_key: str,
    model: str,
    api_endpoint: str,
    send_user_agent: bool = False,
    timeout: float = 20.0,
) -> dict[str, str]:
    endpoint = normalize_chat_endpoint(api_endpoint)
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "请只回复 OK 两个字符，用于测试模型连接。"}],
        "temperature": 0,
        "max_tokens": 32,
    }
    raw = post_json(
        endpoint=endpoint,
        payload=payload,
        api_key=api_key,
        send_user_agent=send_user_agent,
        timeout=timeout,
    )
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("LLM test response is not valid JSON") from exc
    reply = extract_chat_content(data)
    if not reply:
        raise RuntimeError("LLM test response content is empty")
    return {"status": "ok", "reply": reply[:200], "model": model, "endpoint": endpoint}


def post_json(
    *,
    endpoint: str,
    payload: dict[str, Any],
    api_key: str,
    send_user_agent: bool,
    timeout: float,
) -> str:
    request = Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=model_request_headers(api_key, send_user_agent=send_user_agent),
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8")
    except HTTPError as exc:
        raise RuntimeError(f"LLM request failed: HTTP {exc.code}: {read_http_error_body(exc)}") from exc
    except URLError as exc:
        raise RuntimeError(f"LLM request failed: {exc.reason}") from exc


def extract_chat_content(data: Any) -> str:
    if not isinstance(data, dict):
        return ""
    choices = data.get("choices") or []
    if choices and isinstance(choices[0], dict):
        message = choices[0].get("message") or {}
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, str):
                return content.strip()
        text = choices[0].get("text")
        if isinstance(text, str):
            return text.strip()
    content = data.get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "\n".join(parts).strip()
    return ""


def fetch_model_list(
    *,
    api_key: str,
    api_endpoint: str,
    models_endpoint: str = "",
    send_user_agent: bool = False,
    timeout: float = 20.0,
) -> list[dict[str, str]]:
    errors: list[str] = []
    for endpoint in candidate_models_endpoints(api_endpoint=api_endpoint, models_endpoint=models_endpoint):
        request = Request(
            endpoint,
            headers=model_request_headers(api_key, send_user_agent=send_user_agent),
            method="GET",
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                raw = response.read().decode("utf-8")
        except HTTPError as exc:
            errors.append(f"{endpoint} -> HTTP {exc.code}: {read_http_error_body(exc)}")
            continue
        except URLError as exc:
            errors.append(f"{endpoint} -> {exc.reason}")
            continue
        try:
            payload = json.loads(raw)
            return sorted(parse_model_list(payload), key=lambda model: model["id"])
        except json.JSONDecodeError:
            errors.append(f"{endpoint} -> response is not valid JSON")
        except RuntimeError as exc:
            errors.append(f"{endpoint} -> {exc}")
    detail = "；".join(errors) if errors else "no candidate model list endpoints"
    raise RuntimeError(f"model list request failed after trying candidates: {detail}")


def parse_model_list(payload: Any) -> list[dict[str, str]]:
    raw_models = extract_model_items(payload)

    models: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in raw_models:
        if isinstance(item, str):
            model_id = item.strip()
            name = model_id
        elif isinstance(item, dict):
            model_id = str(
                item.get("id")
                or item.get("model")
                or item.get("model_id")
                or item.get("modelId")
                or item.get("model_name")
                or item.get("modelName")
                or item.get("name")
                or ""
            ).strip()
            name = str(
                item.get("display_name")
                or item.get("displayName")
                or item.get("label")
                or item.get("title")
                or item.get("name")
                or model_id
            ).strip()
        else:
            continue
        if not model_id or model_id in seen:
            continue
        seen.add(model_id)
        models.append({"id": model_id, "name": name or model_id})
    if not models:
        raise RuntimeError("model list response has no usable models")
    return models


def model_request_headers(api_key: str, *, send_user_agent: bool) -> dict[str, str]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if send_user_agent:
        headers["User-Agent"] = "A-share-Risk-Decomposer/0.1"
    return headers


def normalize_chat_endpoint(value: str) -> str:
    endpoint = value.rstrip("/")
    if endpoint.endswith("/chat/completions") or endpoint.endswith("/chat"):
        return endpoint
    return f"{endpoint}/chat/completions"


def normalize_models_endpoint(value: str) -> str:
    endpoint = value.rstrip("/")
    if endpoint.endswith("/models"):
        return endpoint
    if endpoint.endswith("/chat/completions"):
        return f"{endpoint.removesuffix('/chat/completions')}/models"
    if endpoint.endswith("/chat"):
        return f"{endpoint.removesuffix('/chat')}/models"
    if endpoint.endswith("/responses"):
        return f"{endpoint.removesuffix('/responses')}/models"
    return f"{endpoint}/models"


def candidate_models_endpoints(*, api_endpoint: str, models_endpoint: str = "") -> list[str]:
    candidates: list[str] = []

    def add(value: str) -> None:
        endpoint = value.strip().rstrip("/")
        if endpoint and endpoint not in candidates:
            candidates.append(endpoint)

    if models_endpoint.strip():
        add(models_endpoint)
        return candidates

    endpoint = api_endpoint.strip().rstrip("/")
    if not endpoint:
        return candidates

    if looks_like_full_generation_endpoint(endpoint):
        for candidate in full_endpoint_model_candidates(endpoint):
            add(candidate)
        return candidates

    if ends_with_version_segment(endpoint):
        add(f"{endpoint}/models")
        if not endpoint.endswith("/v1"):
            add(f"{endpoint}/v1/models")
    else:
        add(f"{endpoint}/v1/models")

    stripped = strip_compat_suffix(endpoint)
    if stripped:
        root = stripped.rstrip("/")
        if root and "://" in root:
            add(f"{root}/v1/models")
            add(f"{root}/models")
    return candidates


def looks_like_full_generation_endpoint(endpoint: str) -> bool:
    generation_suffixes = (
        "/chat/completions",
        "/chat",
        "/messages",
        "/responses",
    )
    return endpoint.endswith(generation_suffixes) or "/v1/" in endpoint


def full_endpoint_model_candidates(endpoint: str) -> list[str]:
    candidates: list[str] = []
    if "/v1/" in endpoint:
        candidates.append(f"{endpoint.split('/v1/', 1)[0]}/v1/models")
        return candidates
    for suffix in ("/chat/completions", "/chat", "/messages", "/responses"):
        if endpoint.endswith(suffix):
            root = endpoint.removesuffix(suffix)
            candidates.append(f"{root}/v1/models")
            candidates.append(f"{root}/models")
            return candidates
    return candidates


def ends_with_version_segment(endpoint: str) -> bool:
    last = endpoint.rsplit("/", 1)[-1]
    return len(last) > 1 and last.startswith("v") and last[1:].isdigit()


def strip_compat_suffix(endpoint: str) -> str | None:
    for suffix in KNOWN_COMPAT_SUFFIXES:
        if endpoint.endswith(suffix):
            return endpoint[: -len(suffix)]
    return None


def extract_model_items(payload: Any) -> list[Any]:
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    for key in ("data", "models", "items", "list", "records"):
        value = payload.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            nested = extract_model_items(value)
            if nested:
                return nested
    return []


def read_http_error_body(exc: HTTPError) -> str:
    try:
        body = exc.read().decode("utf-8", errors="replace").strip()
    except Exception:
        body = ""
    if len(body) > 220:
        return f"{body[:220]}..."
    return body or exc.reason


def fallback_model_catalog(api_endpoint: str, existing_models: Any = None, default_model: str = "") -> list[dict[str, str]]:
    endpoint = api_endpoint.lower()
    presets: list[dict[str, str]] = []
    if "one.iflytek.com" in endpoint or "claude" in endpoint:
        presets.extend(CLAUDE_CODE_PRESET_MODELS)

    models = merge_model_lists(normalize_existing_models(existing_models), presets)
    if default_model and all(model["id"] != default_model for model in models):
        models.insert(0, {"id": default_model, "name": default_model})
    return [model for model in models if not is_placeholder_openai_model(model, endpoint)]


def normalize_existing_models(value: Any) -> list[dict[str, str]]:
    try:
        return parse_model_list(value)
    except RuntimeError:
        return []


def merge_model_lists(*groups: list[dict[str, str]]) -> list[dict[str, str]]:
    models: list[dict[str, str]] = []
    seen: set[str] = set()
    for group in groups:
        for model in group:
            model_id = str(model.get("id") or "").strip()
            if not model_id or model_id in seen:
                continue
            seen.add(model_id)
            models.append({"id": model_id, "name": str(model.get("name") or model_id).strip() or model_id})
    return models


def is_placeholder_openai_model(model: dict[str, str], endpoint: str) -> bool:
    return "one.iflytek.com" in endpoint and model["id"] == "gpt-4.1-mini"
