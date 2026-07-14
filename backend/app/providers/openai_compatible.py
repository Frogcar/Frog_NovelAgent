import json
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import urlparse

import httpx

from backend.app.providers.types import (
    ConnectionTestOutcome,
    ModelCapabilities,
    ModelInfo,
    ProviderError,
    ProviderErrorCode,
    StreamChunk,
    TextGenerationRequest,
    TextGenerationResponse,
    Usage,
)

CONSERVATIVE_CAPABILITIES = ModelCapabilities(
    streaming=True,
    structured_output=False,
    usage_reporting=True,
)


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.strip().rstrip("/")
        self._api_key = api_key.strip()
        self._model = model.strip()
        self._transport = transport

    @property
    def capabilities(self) -> ModelCapabilities:
        return CONSERVATIVE_CAPABILITIES

    async def test_connection(self) -> ConnectionTestOutcome:
        self._validate_configuration()
        payload = await self._request_json("GET", "/models", endpoint_kind="models")
        models = payload.get("data")
        if not isinstance(models, list):
            raise ProviderError(
                ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                "模型服务返回了无法识别的模型列表。",
            )

        matched = next((item for item in models if isinstance(item, dict) and item.get("id") == self._model), None)
        if matched is None:
            raise ProviderError(ProviderErrorCode.MODEL_NOT_FOUND, "服务可连接，但没有找到填写的模型名。")

        return ConnectionTestOutcome(
            model_info=ModelInfo(
                model_id=self._model,
                display_name=str(matched.get("name") or self._model),
                owned_by=str(matched["owned_by"]) if matched.get("owned_by") else None,
            ),
            capabilities=self.capabilities,
        )

    async def generate_text(self, request: TextGenerationRequest) -> TextGenerationResponse:
        payload = await self._chat_completion(request, stream=False)
        try:
            choice = payload["choices"][0]
            text = choice["message"]["content"]
            if not isinstance(text, str):
                raise TypeError
        except (KeyError, IndexError, TypeError):
            raise ProviderError(
                ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                "模型服务返回了无法识别的文本响应。",
            ) from None
        return TextGenerationResponse(
            text=text,
            finish_reason=choice.get("finish_reason"),
            usage=_read_usage(payload.get("usage")),
        )

    async def stream_text(self, request: TextGenerationRequest) -> AsyncIterator[StreamChunk]:
        self._validate_configuration()
        try:
            async with self._client() as client:
                async with client.stream(
                    "POST",
                    f"{self._base_url}/chat/completions",
                    json=self._chat_payload(request, stream=True),
                ) as response:
                    await self._raise_for_status(response, endpoint_kind="chat")
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            return
                        yield _read_stream_chunk(data)
        except httpx.TimeoutException as error:
            raise ProviderError(
                ProviderErrorCode.PROVIDER_TIMEOUT,
                "模型服务响应超时，请检查网络后重试。",
                retryable=True,
            ) from error
        except httpx.RequestError as error:
            raise ProviderError(
                ProviderErrorCode.PROVIDER_UNAVAILABLE,
                "无法连接模型服务，请检查网络和 Base URL。",
                retryable=True,
            ) from error

    async def generate_structured(
        self,
        request: TextGenerationRequest,
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        del request, schema
        raise ProviderError(
            ProviderErrorCode.CAPABILITY_UNSUPPORTED,
            "当前兼容模型尚未确认支持结构化输出。",
        )

    async def _chat_completion(self, request: TextGenerationRequest, *, stream: bool) -> dict[str, Any]:
        self._validate_configuration()
        return await self._request_json(
            "POST",
            "/chat/completions",
            endpoint_kind="chat",
            json_body=self._chat_payload(request, stream=stream),
        )

    def _chat_payload(self, request: TextGenerationRequest, *, stream: bool) -> dict[str, Any]:
        return {
            "model": self._model,
            "messages": request.messages,
            "temperature": request.temperature,
            "stream": stream,
        }

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        endpoint_kind: str,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            async with self._client() as client:
                response = await client.request(method, f"{self._base_url}{path}", json=json_body)
                await self._raise_for_status(response, endpoint_kind=endpoint_kind)
                payload = response.json()
        except httpx.TimeoutException as error:
            raise ProviderError(
                ProviderErrorCode.PROVIDER_TIMEOUT,
                "模型服务响应超时，请检查网络后重试。",
                retryable=True,
            ) from error
        except httpx.RequestError as error:
            raise ProviderError(
                ProviderErrorCode.PROVIDER_UNAVAILABLE,
                "无法连接模型服务，请检查网络和 Base URL。",
                retryable=True,
            ) from error
        except (json.JSONDecodeError, ValueError) as error:
            raise ProviderError(
                ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                "模型服务返回的内容不是有效 JSON。",
            ) from error
        if not isinstance(payload, dict):
            raise ProviderError(ProviderErrorCode.INVALID_PROVIDER_RESPONSE, "模型服务返回了无法识别的响应。")
        return payload

    async def _raise_for_status(self, response: httpx.Response, *, endpoint_kind: str) -> None:
        if response.is_success:
            return
        message = _safe_error_message(response)
        code, user_message, retryable = _map_http_error(response.status_code, message, endpoint_kind)
        raise ProviderError(code, user_message, retryable=retryable)

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            headers={"Authorization": f"Bearer {self._api_key}", "Accept": "application/json"},
            timeout=None,
            transport=self._transport,
            follow_redirects=False,
        )

    def _validate_configuration(self) -> None:
        parsed = urlparse(self._base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise ProviderError(
                ProviderErrorCode.INVALID_BASE_URL,
                "Base URL 必须是有效的 HTTP(S) 地址，且不能包含用户名或密码。",
            )
        if not self._api_key:
            raise ProviderError(ProviderErrorCode.INVALID_CREDENTIALS, "API Key 尚未配置。")
        if not self._model:
            raise ProviderError(ProviderErrorCode.MODEL_NOT_FOUND, "模型名不能为空。")


def _map_http_error(status: int, message: str, endpoint_kind: str) -> tuple[ProviderErrorCode, str, bool]:
    normalized = message.lower()
    if status in {401, 403}:
        return ProviderErrorCode.INVALID_CREDENTIALS, "API Key 无效或没有访问权限。", False
    if status == 404:
        if endpoint_kind == "chat":
            return ProviderErrorCode.MODEL_NOT_FOUND, "服务可连接，但没有找到填写的模型名。", False
        return ProviderErrorCode.INVALID_BASE_URL, "Base URL 未提供兼容的模型列表接口。", False
    if status == 429:
        return ProviderErrorCode.RATE_LIMITED, "模型服务正在限流，请稍后重试。", True
    if status in {408, 504}:
        return ProviderErrorCode.PROVIDER_TIMEOUT, "模型服务响应超时。", True
    if status >= 500:
        return ProviderErrorCode.PROVIDER_UNAVAILABLE, "模型服务暂时不可用。", True
    if status == 400 and any(term in normalized for term in ("context", "token", "maximum")):
        return ProviderErrorCode.CONTEXT_TOO_LARGE, "请求内容超过模型上下文限制。", False
    return ProviderErrorCode.UNKNOWN_PROVIDER_ERROR, "模型服务拒绝了请求，请检查配置。", False


def _safe_error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return ""
    if not isinstance(payload, dict):
        return ""
    error = payload.get("error")
    if isinstance(error, dict):
        return str(error.get("message") or "")[:500]
    return str(payload.get("message") or "")[:500]


def _read_usage(value: object) -> Usage | None:
    if not isinstance(value, dict):
        return None
    return Usage(
        input_tokens=_optional_int(value.get("prompt_tokens")),
        output_tokens=_optional_int(value.get("completion_tokens")),
        total_tokens=_optional_int(value.get("total_tokens")),
    )


def _optional_int(value: object) -> int | None:
    return value if isinstance(value, int) else None


def _read_stream_chunk(data: str) -> StreamChunk:
    try:
        payload = json.loads(data)
        if not isinstance(payload, dict):
            raise TypeError
        usage = _read_usage(payload.get("usage"))
        choices = payload.get("choices")
        if not isinstance(choices, list):
            raise TypeError
        if not choices:
            return StreamChunk(text="", usage=usage)
        choice = choices[0]
        if not isinstance(choice, dict):
            raise TypeError
        delta = choice.get("delta") or {}
        if not isinstance(delta, dict):
            raise TypeError
        content = delta.get("content")
        if content is None:
            text = ""
        elif isinstance(content, str):
            text = content
        else:
            raise TypeError
        return StreamChunk(
            text=text,
            finish_reason=choice.get("finish_reason"),
            usage=usage,
        )
    except (json.JSONDecodeError, IndexError, TypeError, AttributeError) as error:
        raise ProviderError(
            ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
            "模型服务返回了无法识别的流式数据。",
        ) from error
