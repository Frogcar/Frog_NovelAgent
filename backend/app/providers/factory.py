from dataclasses import dataclass

from backend.app.providers.base import ModelProvider
from backend.app.providers.mock import MockProvider
from backend.app.providers.openai_compatible import OpenAICompatibleProvider
from backend.app.providers.types import ProviderError, ProviderErrorCode, ProviderType


@dataclass(frozen=True)
class ProviderConfig:
    provider_type: str
    base_url: str
    api_key: str
    model: str


def create_provider(config: ProviderConfig) -> ModelProvider:
    if config.provider_type == ProviderType.MOCK:
        return MockProvider(model=config.model)
    if config.provider_type in {ProviderType.OPENAI_COMPATIBLE, "custom"}:
        return OpenAICompatibleProvider(
            base_url=config.base_url,
            api_key=config.api_key,
            model=config.model,
        )
    raise ProviderError(
        ProviderErrorCode.CAPABILITY_UNSUPPORTED,
        "当前版本不支持此 Provider 类型。",
    )
