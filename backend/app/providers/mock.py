import asyncio
import json
import re
from collections.abc import AsyncIterator
from typing import Any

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

MOCK_CAPABILITIES = ModelCapabilities(
    streaming=True,
    structured_output=True,
    usage_reporting=True,
    context_window_tokens=32768,
    max_output_tokens=8192,
    source="mock",
)

MOCK_ERRORS = {
    "mock-invalid-key": (ProviderErrorCode.INVALID_CREDENTIALS, "Mock：API Key 无效。", False),
    "mock-invalid-url": (ProviderErrorCode.INVALID_BASE_URL, "Mock：Base URL 无效。", False),
    "mock-model-missing": (ProviderErrorCode.MODEL_NOT_FOUND, "Mock：模型不存在。", False),
    "mock-rate-limited": (ProviderErrorCode.RATE_LIMITED, "Mock：模型服务正在限流。", True),
    "mock-timeout": (ProviderErrorCode.PROVIDER_TIMEOUT, "Mock：模型服务响应超时。", True),
}


class MockProvider:
    def __init__(self, *, model: str) -> None:
        self._model = model.strip()

    @property
    def capabilities(self) -> ModelCapabilities:
        return MOCK_CAPABILITIES

    async def test_connection(self) -> ConnectionTestOutcome:
        self._raise_configured_error()
        return ConnectionTestOutcome(
            model_info=ModelInfo(
                model_id=self._model or "mock-model",
                display_name="内置 Mock 模型",
                owned_by="novel-agent",
            ),
            capabilities=self.capabilities,
        )

    async def generate_text(self, request: TextGenerationRequest) -> TextGenerationResponse:
        self._raise_configured_error()
        if self._model == "mock-invalid-json":
            return TextGenerationResponse(text="{invalid", finish_reason="stop", usage=_usage(request))
        if any("conversation_extraction" in message.get("content", "") for message in request.messages):
            if any("给出大致阶段" in message.get("content", "") for message in request.messages):
                return TextGenerationResponse(
                    text=json.dumps(
                        {
                            "candidates": [
                                {
                                    "targetType": "project_plan",
                                    "title": "一句话梗概",
                                    "category": "planning",
                                    "summary": "梦境邮差寻找现实出口。",
                                    "content": "梦境邮差必须在代价失控前找到现实出口。",
                                    "structuredPayload": {"field": "oneSentenceSummary"},
                                },
                                {
                                    "targetType": "story_thread",
                                    "title": "寻找现实出口",
                                    "category": "main",
                                    "summary": "主角追查梦境与现实的连接。",
                                    "content": "主角沿着旧钥匙追查现实出口。",
                                    "structuredPayload": {},
                                },
                                {
                                    "targetType": "character",
                                    "title": "梦境邮差",
                                    "category": "protagonist",
                                    "summary": "能够携物入梦的邮差。",
                                    "content": "寻找醒来的钥匙。",
                                    "structuredPayload": {"coreGoal": "找到现实出口"},
                                },
                                {
                                    "targetType": "background_item",
                                    "title": "携物入梦",
                                    "category": "worldview",
                                    "summary": "物品可被带入梦境。",
                                    "content": "携物入梦会在现实留下代价。",
                                    "structuredPayload": {},
                                },
                                {
                                    "targetType": "stage",
                                    "title": "上部·进入梦境",
                                    "category": "stage",
                                    "summary": "主角发现入梦规则。",
                                    "content": "确认规则并找到第一条现实线索。",
                                    "structuredPayload": {
                                        "stageNumber": "1",
                                        "expectedChapterCount": "12",
                                        "transitionTo": "主动追查现实出口",
                                    },
                                },
                            ]
                        },
                        ensure_ascii=False,
                    ),
                    finish_reason="stop",
                    usage=_usage(request),
                )
            if any("当前阶段中已经明确的背景信息" in message.get("content", "") for message in request.messages):
                return TextGenerationResponse(
                    text=json.dumps(
                        {
                            "candidates": [
                                {
                                    "targetType": "background_item",
                                    "title": "阶段规则",
                                    "category": "rule",
                                    "summary": "当前阶段的明确规则。",
                                    "content": "携物入梦后必须在天亮前返回。",
                                    "structuredPayload": {},
                                }
                            ]
                        },
                        ensure_ascii=False,
                    ),
                    finish_reason="stop",
                    usage=_usage(request),
                )
            if any("提炼作品企划字段" in message.get("content", "") for message in request.messages):
                return TextGenerationResponse(
                    text=json.dumps(
                        {
                            "candidates": [
                                {
                                    "targetType": "project_plan",
                                    "title": "一句话梗概",
                                    "category": "planning",
                                    "summary": "邮差需要查明梦境追兵与旧钥匙的联系。",
                                    "content": "邮差必须在梦境追兵赶到前找出旧钥匙的现实主人。",
                                    "structuredPayload": {"field": "oneSentenceSummary"},
                                },
                                {
                                    "targetType": "project_plan",
                                    "title": "主冲突",
                                    "category": "planning",
                                    "summary": "携物入梦会产生现实代价。",
                                    "content": "每次携物入梦都会在现实付出代价。",
                                    "structuredPayload": {"field": "mainConflict"},
                                },
                            ]
                        },
                        ensure_ascii=False,
                    ),
                    finish_reason="stop",
                    usage=_usage(request),
                )
            return TextGenerationResponse(
                text=json.dumps(
                    {
                        "candidates": [
                            {
                                "targetType": "background_item",
                                "title": "梦境物品规则",
                                "category": "worldview",
                                "summary": "睡前紧握的物品可被带入梦境。",
                                "content": "物品进入梦境后会受梦境规则影响，并可能在现实留下代价。",
                                "structuredPayload": {},
                            },
                            {
                                "targetType": "character",
                                "title": "梦中逃亡的主角",
                                "category": "protagonist",
                                "summary": "主角持续在梦境中逃亡。",
                                "content": "主角需要查明追兵身份与梦境入口。",
                                "structuredPayload": {"coreGoal": "找到醒来的钥匙", "conflict": "被梦境追兵持续追捕"},
                            },
                        ]
                    },
                    ensure_ascii=False,
                ),
                finish_reason="stop",
                usage=_usage(request),
            )
        if any("stage_workspace_planning" in message.get("content", "") for message in request.messages):
            return TextGenerationResponse(
                text=json.dumps(
                    {
                        "planning": {
                            "stageGoal": "确认梦境规则并做出不可逆选择。",
                            "startState": "主角只想逃离。",
                            "endState": "主角决定主动追查。",
                            "coreConflict": "逃离冲动与查明真相相冲突。",
                            "mainLine": "发现规则—验证代价—主动反击。",
                            "mainCharacters": "主角、梦境追兵",
                            "keyEvents": "首次携物入梦；现实出现痕迹。",
                            "worldProgression": "展示梦境交换规则。",
                            "foreshadowingPlan": "留下追兵现实身份暗示。",
                            "emotionCurve": "疑惑—恐惧—反击",
                            "styleGuide": "近距离悬疑视角。",
                            "endingHook": "追兵在现实出现。",
                            "chapterCount": 12,
                            "notes": "保持规则一致。",
                        }
                    },
                    ensure_ascii=False,
                ),
                finish_reason="stop",
                usage=_usage(request),
            )
        if any("chapter_plan_generation" in message.get("content", "") for message in request.messages):
            prompt = "\n".join(message.get("content", "") for message in request.messages)
            match = re.search(r'"chapterCount"\s*:\s*(\d+)', prompt)
            count = int(match.group(1)) if match else 1
            chapters = [
                {
                    "title": f"梦境线索 {index + 1}",
                    "chapterGoal": "推动主角理解一条梦境规则。",
                    "conflict": "追兵迫近且现实代价增加。",
                    "characters": "主角、梦境追兵",
                    "keyEvents": "发现线索；做出选择。",
                    "revealedInfo": "揭示一条规则限制。",
                    "foreshadowingPlan": "留下追兵现实身份的暗示。",
                    "endingHook": "新的现实痕迹出现。",
                    "notes": "保持悬疑视角。",
                }
                for index in range(count)
            ]
            return TextGenerationResponse(
                text=json.dumps({"chapters": chapters}, ensure_ascii=False),
                finish_reason="stop",
                usage=_usage(request),
            )
        return TextGenerationResponse(
            text="这是 Mock Provider 的固定回复。", finish_reason="stop", usage=_usage(request)
        )

    async def stream_text(self, request: TextGenerationRequest) -> AsyncIterator[StreamChunk]:
        self._raise_configured_error()
        prompt = "\n".join(message.get("content", "") for message in request.messages)
        for index, text in enumerate(("这是", " Mock", " 流式回复。")):
            if self._model == "mock-slow":
                await asyncio.sleep(0.25)
            if self._model == "mock-interrupted" and index == 1:
                raise ProviderError(
                    ProviderErrorCode.PROVIDER_UNAVAILABLE,
                    "Mock：流式连接中断。",
                    retryable=True,
                )
            if self._model == "mock-fail-chapter-2" and "第 2 章" in prompt and index == 1:
                raise ProviderError(
                    ProviderErrorCode.PROVIDER_UNAVAILABLE,
                    "Mock：第二章流式连接中断。",
                    retryable=True,
                )
            yield StreamChunk(text=text, finish_reason="stop" if index == 2 else None)
        yield StreamChunk(text="", usage=_usage(request))

    async def generate_structured(
        self,
        request: TextGenerationRequest,
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        response = await self.generate_text(request)
        if self._model == "mock-invalid-json":
            try:
                return json.loads(response.text)
            except json.JSONDecodeError as error:
                raise ProviderError(
                    ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                    "Mock：结构化输出不是有效 JSON。",
                ) from error
        return {"mock": True, "schemaTitle": schema.get("title")}

    def _raise_configured_error(self) -> None:
        configured = MOCK_ERRORS.get(self._model)
        if configured:
            code, message, retryable = configured
            raise ProviderError(code, message, retryable=retryable)


def _usage(request: TextGenerationRequest) -> Usage:
    input_tokens = sum(len(message.get("content", "")) for message in request.messages)
    return Usage(input_tokens=input_tokens, output_tokens=8, total_tokens=input_tokens + 8)
