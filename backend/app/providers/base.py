from collections.abc import AsyncIterator
from typing import Any, Protocol

from backend.app.providers.types import (
    ConnectionTestOutcome,
    ModelCapabilities,
    StreamChunk,
    TextGenerationRequest,
    TextGenerationResponse,
)


class ModelProvider(Protocol):
    @property
    def capabilities(self) -> ModelCapabilities: ...

    async def test_connection(self) -> ConnectionTestOutcome: ...

    async def generate_text(self, request: TextGenerationRequest) -> TextGenerationResponse: ...

    def stream_text(self, request: TextGenerationRequest) -> AsyncIterator[StreamChunk]: ...

    async def generate_structured(
        self,
        request: TextGenerationRequest,
        schema: dict[str, Any],
    ) -> dict[str, Any]: ...
