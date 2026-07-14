from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any


class ProviderType(StrEnum):
    OPENAI_COMPATIBLE = "openai_compatible"
    MOCK = "mock"


class ProviderErrorCode(StrEnum):
    INVALID_CREDENTIALS = "invalid_credentials"
    INVALID_BASE_URL = "invalid_base_url"
    MODEL_NOT_FOUND = "model_not_found"
    CAPABILITY_UNSUPPORTED = "capability_unsupported"
    RATE_LIMITED = "rate_limited"
    CONTEXT_TOO_LARGE = "context_too_large"
    PROVIDER_TIMEOUT = "provider_timeout"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    INVALID_PROVIDER_RESPONSE = "invalid_provider_response"
    CANCELLED = "cancelled"
    UNKNOWN_PROVIDER_ERROR = "unknown_provider_error"


@dataclass(frozen=True)
class ModelCapabilities:
    streaming: bool
    structured_output: bool
    usage_reporting: bool
    context_window_tokens: int | None = None
    max_output_tokens: int | None = None
    source: str = "conservative"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ModelInfo:
    model_id: str
    display_name: str
    owned_by: str | None = None


@dataclass(frozen=True)
class ConnectionTestOutcome:
    model_info: ModelInfo
    capabilities: ModelCapabilities


@dataclass(frozen=True)
class Usage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(frozen=True)
class TextGenerationRequest:
    messages: list[dict[str, str]]
    temperature: float


@dataclass(frozen=True)
class TextGenerationResponse:
    text: str
    finish_reason: str | None
    usage: Usage | None


@dataclass(frozen=True)
class StreamChunk:
    text: str
    finish_reason: str | None = None
    usage: Usage | None = None


class ProviderError(Exception):
    def __init__(self, code: ProviderErrorCode, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
