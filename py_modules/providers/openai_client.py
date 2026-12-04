# providers/openai_client.py
# Client for any service with an OpenAI-compatible chat completions API.
#
# One address, one key and one model, all entered by the user: no OAuth, no
# token refresh, no model list. The address may point to a cloud service
# (DeepSeek, OpenRouter, Groq) or to a server in the local network (Ollama,
# LM Studio). The key is optional: local servers usually have none.
#
# The model is not chosen from a list: services rename models often, and a
# list would only be a guess. The user types the name their service shows.

import logging
import threading
from typing import List, Optional

import requests

from .base import ApiKeyError, NetworkError, RateLimitError, TranslationSupersededError
from .chat_translate import ChatAnswer

logger = logging.getLogger(__name__)

# Cloud models and local ones on a home PC can both be slow: a long answer
# may take tens of seconds on a weak GPU.
_CHAT_TIMEOUT = 60.0

INVALID_RESPONSE_MESSAGE = "Сервер вернул некорректный ответ"

_CHAT_SUFFIX = "/chat/completions"


class OpenAICompatibleClient:
    """Client of one OpenAI-compatible endpoint; safe to call from threads."""

    def __init__(self, base_url: str = "", model: str = "", api_key: str = ""):
        self._base_url = ""
        self._model = ""
        self._api_key = ""
        self.set_settings(base_url, model, api_key)
        # Number of the latest screen sent for translation (begin_screen).
        self._latest_screen = 0
        self._screen_lock = threading.Lock()

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def model(self) -> str:
        return self._model

    @property
    def api_key(self) -> str:
        return self._api_key

    def set_settings(self, base_url: str, model: str, api_key: str) -> None:
        """Update any of the three values; an empty one means "not set"."""
        self._base_url = (base_url or "").strip()
        self._model = (model or "").strip()
        self._api_key = (api_key or "").strip()

    def check_ready(self) -> None:
        """Raise before a request if the method is not configured."""
        if not self._base_url:
            logger.error("OpenAI-compatible base URL is not configured")
            raise NetworkError("Не указан адрес сервера. Укажите его в настройках метода")
        if not self._base_url.startswith(("http://", "https://")):
            logger.error("OpenAI-compatible base URL has no http(s) scheme")
            raise NetworkError("Адрес сервера должен начинаться с http:// или https://")
        if not self._model:
            logger.error("OpenAI-compatible model is not configured")
            raise NetworkError("Не указано название модели. Укажите его в настройках метода")

    # -- chat --

    def begin_screen(self) -> int:
        """
        Register a new screen to translate and return its number.

        Every newer screen makes the older ones stale (see chat), so a
        translation the user has already closed does not spend tokens.
        """
        with self._screen_lock:
            self._latest_screen += 1
            return self._latest_screen

    def chat(
        self,
        messages: List[dict],
        choose_model=None,
        screen: Optional[int] = None,
    ) -> ChatAnswer:
        """
        Send one chat request and return the answer text and finish_reason.

        choose_model is part of the shared chat-client interface; this client
        has exactly one model, so the preference is ignored.

        screen — the number from begin_screen for a screen's translation,
        None for anything else. A screen that became stale is not sent:
        TranslationSupersededError.
        """
        self._raise_if_stale(screen)
        response = self._post_chat(self._payload(messages))
        if response.status_code != 200:
            self._handle_error(response)

        try:
            body = response.json()
        except ValueError as e:
            logger.error("OpenAI-compatible server returned invalid JSON")
            raise NetworkError(INVALID_RESPONSE_MESSAGE) from e

        usage = body.get("usage") if isinstance(body, dict) else None
        if isinstance(usage, dict):
            logger.info(f"OpenAI-compatible tokens: {usage.get('total_tokens', '?')}")

        try:
            choice = body["choices"][0]
            content = choice["message"]["content"]
        except (KeyError, IndexError, TypeError):
            logger.error(f"Unexpected OpenAI-compatible response: {str(body)[:500]}")
            raise NetworkError(INVALID_RESPONSE_MESSAGE)

        finish_reason = choice.get("finish_reason")
        if not isinstance(finish_reason, str):
            finish_reason = ""
        # Built before the content check: a refused or cut-off answer is
        # handled by the caller even when its text is empty.
        answer = ChatAnswer(content if isinstance(content, str) else "", finish_reason)
        if not answer.usable:
            return answer

        if not isinstance(content, str) or not content.strip():
            logger.error("OpenAI-compatible response has no translation text")
            raise NetworkError(INVALID_RESPONSE_MESSAGE)
        return answer

    def _raise_if_stale(self, screen: Optional[int]) -> None:
        if screen is None:
            return
        with self._screen_lock:
            stale = screen != self._latest_screen
        if stale:
            raise TranslationSupersededError(f"screen {screen} superseded by a newer one")

    def _endpoint(self) -> str:
        base = self._base_url.rstrip("/")
        # A pasted full endpoint is a common mistake; accept it as the base.
        if base.endswith(_CHAT_SUFFIX):
            base = base[: -len(_CHAT_SUFFIX)]
        return f"{base}{_CHAT_SUFFIX}"

    def _payload(self, messages: List[dict]) -> dict:
        return {"model": self._model, "messages": messages, "temperature": 0.1}

    def _post_chat(self, payload: dict):
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        # Local servers usually have no key; sending an empty Bearer would be
        # worse than sending none.
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        try:
            return requests.post(
                self._endpoint(),
                headers=headers,
                json=payload,
                timeout=_CHAT_TIMEOUT,
            )
        except requests.exceptions.Timeout as e:
            logger.error(f"OpenAI-compatible timeout: {e}")
            raise NetworkError("Превышено время ожидания ответа сервера") from e
        except requests.exceptions.SSLError as e:
            logger.error(f"OpenAI-compatible TLS error: {e}")
            raise NetworkError("Сертификат сервера не прошёл проверку") from e
        except requests.exceptions.ConnectionError as e:
            logger.error(f"OpenAI-compatible connection error: {e}")
            raise NetworkError("Сервер не отвечает. Проверьте адрес и что сервер запущен") from e
        except Exception as e:
            logger.error(f"OpenAI-compatible request error: {e}")
            raise NetworkError(f"Ошибка запроса: {type(e).__name__}") from e

    # -- errors --

    def _handle_error(self, response) -> None:
        status = response.status_code
        body = (response.text or "")[:500]
        logger.error(f"OpenAI-compatible API error: {status}")
        if body:
            logger.error(f"Response: {body}")

        if status == 401:
            raise ApiKeyError("Неверный API-ключ")
        if status == 403:
            raise ApiKeyError("Доступ запрещён. Проверьте ключ, тариф и доступность сервиса")
        if status == 402:
            raise RateLimitError(
                "Закончился лимит запросов сервиса. Проверьте баланс в личном кабинете"
            )
        if status == 404:
            raise NetworkError(
                "Сервер не нашёл модель или адрес. Проверьте название модели "
                "и что адрес оканчивается на /v1"
            )
        if status == 429:
            raise RateLimitError("Превышен лимит запросов сервиса. Попробуйте позже")
        if status >= 500:
            raise NetworkError(f"Сервис временно недоступен (код {status})")
        raise NetworkError(f"Ошибка сервиса (код {status})")
