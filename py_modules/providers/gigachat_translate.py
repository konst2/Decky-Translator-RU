# providers/gigachat_translate.py
# GigaChat (Sber) translation provider: only what is specific to GigaChat.
# Prompts, batching and answer parsing live in chat_translate.py; network,
# OAuth and the model list live in gigachat_client.py.

import asyncio
import logging
from typing import List, Optional

from .base import ProviderType
from .chat_translate import ChatTranslateProvider, _normalize_language
from .gigachat_client import GigaChatClient, INVALID_RESPONSE_MESSAGE

logger = logging.getLogger(__name__)


class GigaChatTranslateProvider(ChatTranslateProvider):
    """Translation provider using the GigaChat chat completions API."""

    # Same text as before the shared base was extracted: the service name is
    # in it, so it cannot live in the base.
    _empty_translation_message = INVALID_RESPONSE_MESSAGE

    def __init__(self, api_key: str = "", client: Optional[GigaChatClient] = None):
        """
        Initialize the GigaChat provider.

        ProviderManager passes the client it shares between both GigaChat
        methods; without one (tests, a one-off key check) a private client is
        created from api_key.
        """
        self._client = client if client is not None else GigaChatClient(api_key)
        logger.debug("GigaChatTranslateProvider initialized")

    def set_api_key(self, api_key: str) -> None:
        """Update the Authorization Key (on the shared client, if any)."""
        self._client.set_api_key(api_key)

    @property
    def name(self) -> str:
        return "GigaChat"

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.GIGACHAT

    def is_available(self, source_lang: str, target_lang: str) -> bool:
        """Check if translation is available for the language pair."""
        if not self._client.api_key:
            return False
        source = _normalize_language(source_lang)
        target = _normalize_language(target_lang)
        if source != 'auto' and source not in self.SUPPORTED_LANGUAGES:
            return False
        return target in self.SUPPORTED_LANGUAGES and target != 'auto'

    def _choose_model(self, models: List[str]) -> Optional[str]:
        """No preference: the client's default, the first model of the list."""
        return None

    async def test_network(self) -> tuple:
        return await asyncio.to_thread(self._client.probe)
