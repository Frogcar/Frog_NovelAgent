import json
import unittest

import httpx

from backend.app.providers.mock import MockProvider
from backend.app.providers.openai_compatible import OpenAICompatibleProvider
from backend.app.providers.types import ProviderError, ProviderErrorCode, TextGenerationRequest


class OpenAICompatibleProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_connection_returns_model_information(self) -> None:
        transport = httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"data": [{"id": "writer-model", "owned_by": "local-lab"}]},
                request=request,
            )
        )
        provider = self._provider(transport=transport)

        result = await provider.test_connection()

        self.assertEqual(result.model_info.model_id, "writer-model")
        self.assertEqual(result.model_info.owned_by, "local-lab")
        self.assertTrue(result.capabilities.streaming)
        self.assertFalse(result.capabilities.structured_output)

    async def test_connection_distinguishes_key_url_and_model_errors(self) -> None:
        cases = (
            (401, {"error": {"message": "bad key"}}, ProviderErrorCode.INVALID_CREDENTIALS),
            (404, {"error": {"message": "route not found"}}, ProviderErrorCode.INVALID_BASE_URL),
            (429, {"error": {"message": "rate limit"}}, ProviderErrorCode.RATE_LIMITED),
        )
        for status, body, expected_code in cases:
            with self.subTest(status=status):
                transport = httpx.MockTransport(
                    lambda request, status=status, body=body: httpx.Response(status, json=body, request=request)
                )
                with self.assertRaises(ProviderError) as raised:
                    await self._provider(transport=transport).test_connection()
                self.assertEqual(raised.exception.code, expected_code)

        transport = httpx.MockTransport(
            lambda request: httpx.Response(200, json={"data": [{"id": "another-model"}]}, request=request)
        )
        with self.assertRaises(ProviderError) as missing_model:
            await self._provider(transport=transport).test_connection()
        self.assertEqual(missing_model.exception.code, ProviderErrorCode.MODEL_NOT_FOUND)

    async def test_invalid_url_and_timeout_are_standardized(self) -> None:
        invalid = OpenAICompatibleProvider(
            base_url="not-a-url",
            api_key="secret",
            model="writer-model",
        )
        with self.assertRaises(ProviderError) as invalid_url:
            await invalid.test_connection()
        self.assertEqual(invalid_url.exception.code, ProviderErrorCode.INVALID_BASE_URL)

        def timeout_handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("simulated timeout", request=request)

        with self.assertRaises(ProviderError) as timeout:
            await self._provider(transport=httpx.MockTransport(timeout_handler)).test_connection()
        self.assertEqual(timeout.exception.code, ProviderErrorCode.PROVIDER_TIMEOUT)
        self.assertTrue(timeout.exception.retryable)

    async def test_http_client_has_no_local_timeout_limit(self) -> None:
        provider = self._provider(transport=httpx.MockTransport(lambda request: httpx.Response(200, request=request)))

        client = provider._client()
        try:
            self.assertEqual(client.timeout, httpx.Timeout(None))
            self.assertIsNone(client.timeout.connect)
            self.assertIsNone(client.timeout.read)
            self.assertIsNone(client.timeout.write)
            self.assertIsNone(client.timeout.pool)
        finally:
            await client.aclose()

    async def test_text_and_stream_responses_use_shared_types(self) -> None:
        request_payloads: list[dict[str, object]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/chat/completions"):
                payload = json.loads(request.content)
                request_payloads.append(payload)
                if payload["stream"]:
                    body = (
                        "data: "
                        '{"choices":[{"delta":{"content":null,"reasoning_content":"先整理情节"},'
                        '"finish_reason":null}]}\n\n'
                        'data: {"choices":[{"delta":{"content":"你"},"finish_reason":null}]}\n\n'
                        'data: {"choices":[{"delta":{"content":"好"},"finish_reason":"stop"}]}\n\n'
                        'data: {"choices":[],"usage":{"prompt_tokens":2,"completion_tokens":1,"total_tokens":3}}\n\n'
                        "data: [DONE]\n\n"
                    )
                    return httpx.Response(200, text=body, request=request)
                return httpx.Response(
                    200,
                    json={
                        "choices": [{"message": {"content": "你好"}, "finish_reason": "stop"}],
                        "usage": {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3},
                    },
                    request=request,
                )
            return httpx.Response(404, request=request)

        provider = self._provider(transport=httpx.MockTransport(handler))
        request = TextGenerationRequest(
            messages=[{"role": "user", "content": "测试"}],
            temperature=0.7,
        )
        response = await provider.generate_text(request)
        chunks = [chunk async for chunk in provider.stream_text(request)]

        self.assertEqual(response.text, "你好")
        self.assertEqual(response.usage.total_tokens if response.usage else None, 3)
        self.assertEqual("".join(chunk.text for chunk in chunks), "你好")
        self.assertEqual(chunks[-1].usage.total_tokens if chunks[-1].usage else None, 3)
        self.assertTrue(all("max_tokens" not in payload for payload in request_payloads))

        with self.assertRaises(ProviderError) as unsupported:
            await provider.generate_structured(request, {"type": "object"})
        self.assertEqual(unsupported.exception.code, ProviderErrorCode.CAPABILITY_UNSUPPORTED)

    async def test_invalid_stream_shape_remains_a_standard_error(self) -> None:
        transport = httpx.MockTransport(
            lambda request: httpx.Response(200, text='data: {"choices":{}}\n\n', request=request)
        )
        request = TextGenerationRequest(messages=[{"role": "user", "content": "测试"}], temperature=0.7)

        with self.assertRaises(ProviderError) as raised:
            _ = [chunk async for chunk in self._provider(transport=transport).stream_text(request)]

        self.assertEqual(raised.exception.code, ProviderErrorCode.INVALID_PROVIDER_RESPONSE)

    @staticmethod
    def _provider(*, transport: httpx.AsyncBaseTransport) -> OpenAICompatibleProvider:
        return OpenAICompatibleProvider(
            base_url="https://models.example/v1",
            api_key="test-secret",
            model="writer-model",
            transport=transport,
        )


class MockProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_mock_supports_connection_generation_and_streaming(self) -> None:
        provider = MockProvider(model="mock-model")
        request = TextGenerationRequest(
            messages=[{"role": "user", "content": "固定测试"}],
            temperature=0.7,
        )

        connection = await provider.test_connection()
        response = await provider.generate_text(request)
        chunks = [chunk async for chunk in provider.stream_text(request)]

        self.assertEqual(connection.model_info.model_id, "mock-model")
        self.assertIn("Mock Provider", response.text)
        self.assertIn("Mock 流式回复", "".join(chunk.text for chunk in chunks))

    async def test_mock_can_reproduce_standard_failures(self) -> None:
        expected = {
            "mock-invalid-key": ProviderErrorCode.INVALID_CREDENTIALS,
            "mock-invalid-url": ProviderErrorCode.INVALID_BASE_URL,
            "mock-model-missing": ProviderErrorCode.MODEL_NOT_FOUND,
            "mock-rate-limited": ProviderErrorCode.RATE_LIMITED,
            "mock-timeout": ProviderErrorCode.PROVIDER_TIMEOUT,
        }
        for model, code in expected.items():
            with self.subTest(model=model):
                with self.assertRaises(ProviderError) as raised:
                    await MockProvider(model=model).test_connection()
                self.assertEqual(raised.exception.code, code)

        request = TextGenerationRequest(
            messages=[{"role": "user", "content": "输出 JSON"}],
            temperature=0.7,
        )
        with self.assertRaises(ProviderError) as invalid_json:
            await MockProvider(model="mock-invalid-json").generate_structured(request, {"type": "object"})
        self.assertEqual(invalid_json.exception.code, ProviderErrorCode.INVALID_PROVIDER_RESPONSE)


if __name__ == "__main__":
    unittest.main()
