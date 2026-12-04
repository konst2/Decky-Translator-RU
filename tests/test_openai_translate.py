"""
OpenAI-compatible provider: request building, answer parsing, error mapping.

HTTP is replaced with fakes: no real keys, no network. Batching and numbered
answer parsing are shared with GigaChat (chat_translate.py); here the client
and the provider's own rules are checked.
"""

import asyncio
import json
import unittest
from contextlib import contextmanager
from unittest.mock import patch

import requests

from providers import openai_client as oc
from providers import openai_translate as ot
from providers.base import (
    ApiKeyError,
    NetworkError,
    RateLimitError,
    TranslationSupersededError,
)

BASE_URL = "http://192.168.1.10:11434/v1"
MODEL = "qwen2.5:7b"
CHAT_URL = f"{BASE_URL}/chat/completions"


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=None):
        self.status_code = status_code
        self._payload = payload
        self.text = text if text is not None else json.dumps(payload or {}, ensure_ascii=False)

    def json(self):
        if self._payload is None:
            raise ValueError("body is not JSON")
        return self._payload


def chat_response(content, finish_reason="stop"):
    return FakeResponse(200, {
        "choices": [{
            "message": {"role": "assistant", "content": content},
            "finish_reason": finish_reason,
        }],
        "usage": {"total_tokens": 42},
    })


class FakeApi:
    """Serves prepared responses in order and records every request."""

    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.calls = []
        self.errors = []

    def post(self, url, headers=None, json=None, timeout=None):
        self.calls.append({"url": url, "headers": headers, "json": json})
        if self.errors:
            raise self.errors.pop(0)
        if self.responses:
            return self.responses.pop(0)
        raise AssertionError(f"unexpected request to {url}")


@contextmanager
def fake_http(api):
    with patch.object(oc.requests, "post", side_effect=api.post):
        yield


def run(coro):
    return asyncio.run(coro)


def provider(api, base_url=BASE_URL, model=MODEL, api_key=""):
    p = ot.OpenAICompatibleTranslateProvider()
    p._client.set_settings(base_url, model, api_key)
    return p


class AddressAndModelTest(unittest.TestCase):

    def test_missing_address_raises(self):
        p = provider(FakeApi(), base_url="")
        with self.assertRaises(NetworkError) as ctx:
            run(p.translate_batch(["Hello"], "en", "ru"))
        self.assertIn("адрес", str(ctx.exception))
        self.assertFalse(p.is_available("en", "ru"))

    def test_missing_model_raises(self):
        p = provider(FakeApi(), model="")
        with self.assertRaises(NetworkError) as ctx:
            run(p.translate_batch(["Hello"], "en", "ru"))
        self.assertIn("модели", str(ctx.exception))
        self.assertFalse(p.is_available("en", "ru"))

    def test_address_without_scheme_raises(self):
        p = provider(FakeApi(), base_url="api.deepseek.com/v1")
        with self.assertRaises(NetworkError) as ctx:
            run(p.translate_batch(["Hello"], "en", "ru"))
        self.assertIn("http", str(ctx.exception))

    def test_key_is_optional(self):
        p = provider(FakeApi(), api_key="")
        self.assertTrue(p.is_available("en", "ru"))

    def test_language_pair(self):
        p = provider(FakeApi())
        self.assertTrue(p.is_available("auto", "ru"))
        self.assertFalse(p.is_available("en", "auto"))
        self.assertFalse(p.is_available("xx", "ru"))

    def test_provider_identity(self):
        self.assertEqual(provider(FakeApi()).name, "OpenAI-совместимый")


class RequestTest(unittest.TestCase):

    def test_batch_translated_in_one_request(self):
        api = FakeApi([chat_response("1. Привет\n2. Мир")])
        p = provider(api)
        with fake_http(api):
            result = run(p.translate_batch(["Hello", "World"], "en", "ru"))
        self.assertEqual(result, ["Привет", "Мир"])
        self.assertEqual(len(api.calls), 1)
        self.assertEqual(api.calls[0]["url"], CHAT_URL)
        self.assertEqual(api.calls[0]["json"]["model"], MODEL)
        self.assertNotIn("Authorization", api.calls[0]["headers"])

    def test_key_sent_as_bearer(self):
        api = FakeApi([chat_response("1. Привет")])
        p = provider(api, api_key="sk-test")
        with fake_http(api):
            run(p.translate_batch(["Hello"], "en", "ru"))
        self.assertEqual(api.calls[0]["headers"]["Authorization"], "Bearer sk-test")

    def test_trailing_slash_and_pasted_endpoint_are_accepted(self):
        for base_url in (BASE_URL + "/", BASE_URL + "/chat/completions"):
            with self.subTest(base_url=base_url):
                api = FakeApi([chat_response("1. Привет")])
                p = provider(api, base_url=base_url)
                with fake_http(api):
                    run(p.translate_batch(["Hello"], "en", "ru"))
                self.assertEqual(api.calls[0]["url"], CHAT_URL)

    def test_broken_numbering_falls_back_to_single_requests(self):
        api = FakeApi([
            chat_response("1. Привет"),
            chat_response("Привет"),
            chat_response("Мир"),
        ])
        p = provider(api)
        with fake_http(api):
            result = run(p.translate_batch(["Hello", "World"], "en", "ru"))
        self.assertEqual(result, ["Привет", "Мир"])
        self.assertEqual(len(api.calls), 3)

    def test_content_filter_line_is_not_shown(self):
        # A moderated answer for a single line: batch, then the line again.
        # Both are refusals, so the line stays in the original (None).
        api = FakeApi([
            chat_response("", "content_filter"),
            chat_response("", "content_filter"),
        ])
        p = provider(api)
        with fake_http(api):
            result = run(p.translate_batch(["Hello"], "en", "ru"))
        self.assertEqual(result, [None])

    def test_empty_answer_raises(self):
        api = FakeApi([chat_response("   ")])
        p = provider(api)
        with self.assertRaises(NetworkError):
            with fake_http(api):
                run(p.translate_batch(["Hello"], "en", "ru"))

    def test_invalid_json_raises(self):
        api = FakeApi([FakeResponse(200, None)])
        p = provider(api)
        with self.assertRaises(NetworkError):
            with fake_http(api):
                run(p.translate_batch(["Hello"], "en", "ru"))


class ErrorTest(unittest.TestCase):

    def assert_error(self, response, error_class, message_part=""):
        api = FakeApi([response])
        p = provider(api)
        with self.assertRaises(error_class) as ctx:
            with fake_http(api):
                run(p.translate_batch(["Hello"], "en", "ru"))
        if message_part:
            self.assertIn(message_part, str(ctx.exception))

    def test_401_is_invalid_key(self):
        self.assert_error(FakeResponse(401, {"error": {"message": "bad key"}}), ApiKeyError, "ключ")

    def test_403_is_access_error(self):
        self.assert_error(FakeResponse(403, {}), ApiKeyError, "Доступ")

    def test_404_names_model_and_address(self):
        self.assert_error(FakeResponse(404, {}), NetworkError, "модель")
        self.assert_error(FakeResponse(404, {}), NetworkError, "/v1")

    def test_404_shows_service_reason(self):
        self.assert_error(
            FakeResponse(404, {"error": {"message": "model 'qwen9' not found"}}),
            NetworkError,
            "model 'qwen9' not found",
        )

    def test_400_shows_service_reason(self):
        # DeepSeek и OpenRouter отвечают на неверную модель кодом 400, а не 404:
        # без текста сервиса человек не узнает, какое поле исправить.
        self.assert_error(
            FakeResponse(400, {"error": {"message": "Model Not Exist"}}),
            NetworkError,
            "Model Not Exist",
        )

    def test_400_without_body_points_to_model(self):
        self.assert_error(FakeResponse(400, {}), NetworkError, "название модели")

    def test_429_is_rate_limit(self):
        self.assert_error(FakeResponse(429, {}), RateLimitError, "лимит")

    def test_500_is_temporary_unavailable(self):
        self.assert_error(FakeResponse(500, {}), NetworkError, "недоступен")

    def test_connection_error(self):
        api = FakeApi()
        api.errors.append(requests.exceptions.ConnectionError("refused"))
        p = provider(api)
        with self.assertRaises(NetworkError) as ctx:
            with fake_http(api):
                run(p.translate_batch(["Hello"], "en", "ru"))
        self.assertIn("не отвечает", str(ctx.exception))

    def test_timeout(self):
        api = FakeApi()
        api.errors.append(requests.exceptions.Timeout("slow"))
        p = provider(api)
        with self.assertRaises(NetworkError) as ctx:
            with fake_http(api):
                run(p.translate_batch(["Hello"], "en", "ru"))
        self.assertIn("время ожидания", str(ctx.exception))


class StaleScreenTest(unittest.TestCase):

    def test_stale_screen_is_not_sent(self):
        api = FakeApi()
        p = provider(api)
        client = p._client
        old_screen = client.begin_screen()
        client.begin_screen()
        with self.assertRaises(TranslationSupersededError):
            client.chat([{"role": "user", "content": "Hi"}], screen=old_screen)
        self.assertEqual(api.calls, [])


if __name__ == "__main__":
    unittest.main()
