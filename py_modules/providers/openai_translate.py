# providers/openai_translate.py
# Translation through any service with an OpenAI-compatible chat API.
# Prompts, batching and answer parsing live in chat_translate.py; the address,
# key and model live in openai_client.py.

import logging
from typing import Optional

from .base import ProviderType
from .chat_translate import ChatTranslateProvider, _normalize_language
from .openai_client import OpenAICompatibleClient

logger = logging.getLogger(__name__)


class OpenAICompatibleTranslateProvider(ChatTranslateProvider):
    """Translation through a user-specified OpenAI-compatible server."""

    def __init__(self, client: Optional[OpenAICompatibleClient] = None):
        # ProviderManager passes the client it updates when the address, the
        # key or the model changes, so one setter reaches the provider.
        self._client = client if client is not None else OpenAICompatibleClient()
        logger.debug("OpenAICompatibleTranslateProvider initialized")

    @property
    def name(self) -> str:
        return "OpenAI-совместимый"

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.OPENAI_COMPATIBLE

    def is_available(self, source_lang: str, target_lang: str) -> bool:
        """
        Check if translation is available for the language pair.

        The key is optional: Ollama and LM Studio have none. Without an
        address and a model there is nowhere to send the request.
        """
        if not self._client.base_url or not self._client.model:
            return False
        source = _normalize_language(source_lang)
        target = _normalize_language(target_lang)
        if source != 'auto' and source not in self.SUPPORTED_LANGUAGES:
            return False
        return target in self.SUPPORTED_LANGUAGES and target != 'auto'
