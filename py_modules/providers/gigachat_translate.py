# providers/gigachat_translate.py
# GigaChat (Sber) translation provider: only what is specific to GigaChat.
# Prompts, batching and answer parsing live in chat_translate.py; network,
# OAuth and the model list live in gigachat_client.py.

import asyncio
import logging
from typing import Optional

from .base import ProviderType
from .chat_translate import ChatTranslateProvider
from .gigachat_client import GigaChatClient, INVALID_RESPONSE_MESSAGE

logger = logging.getLogger(__name__)


class GigaChatTranslateProvider(ChatTranslateProvider):
    """Translation provider using the GigaChat chat completions API."""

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

    async def test_network(self) -> tuple:
        return await asyncio.to_thread(self._client.probe)
