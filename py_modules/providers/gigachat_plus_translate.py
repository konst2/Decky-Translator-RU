# providers/gigachat_plus_translate.py
# GigaChat+ : GigaChat translation with context.
#
# The glossary, prompts, parsing and cleanup live in the shared
# glossary_translate.py base. This module adds only what is specific to
# GigaChat: its client, the strongest model choice and the message for a
# used-up free token pool.

import asyncio
import logging
from typing import List, Optional, Tuple

from .base import ProviderType, RateLimitError
from .gigachat_client import (
    GigaChatClient,
    INVALID_RESPONSE_MESSAGE,
    TokenQuotaError,
)
from .glossary_store import GlossaryStore
from .glossary_translate import GlossaryChatTranslateProvider

logger = logging.getLogger(__name__)


def _model_generation(name: str) -> Tuple[int, ...]:
    """
    Generation number from a model name: "GigaChat-3-Ultra" -> (3,),
    "GigaChat-3.1-Pro" -> (3, 1); no number -> (0,).

    The name is cut by "-" and the first all-digit part is taken, so a future
    "GigaChat-4-Ultra" compares above "GigaChat-3-Ultra" without code changes.
    """
    for part in name.split("-"):
        pieces = part.split(".")
        if part and all(piece.isdigit() for piece in pieces):
            return tuple(int(piece) for piece in pieces)
    return (0,)


def _model_class(name: str) -> str:
    """"ultra", "max", "pro" or "" — a whole name part, not a substring."""
    for part in name.split("-"):
        lowered = part.casefold()
        if lowered in ("ultra", "max", "pro"):
            return lowered
    return ""


def _preferred_model(models: List[str]) -> Optional[str]:
    """
    The model GigaChat+ uses: the strongest one available to the key.

    1. Ultra, the newest generation.
    2. Otherwise Max or Pro: the newest generation first, Max before Pro
       within one generation. Generation goes first because a live run
       showed GigaChat-3-Pro better and faster than GigaChat-2-Max.
    3. Otherwise any model of the newest generation. This is where a light
       model (GigaChat-3-Lightning) can be chosen — only if nothing above.
    Ties keep the API's order (max() returns the first of equal items).
    """
    ultras = [name for name in models if _model_class(name) == "ultra"]
    if ultras:
        return max(ultras, key=_model_generation)

    strong = [name for name in models if _model_class(name) in ("max", "pro")]
    if strong:
        return max(strong, key=lambda name: (_model_generation(name), _model_class(name) == "max"))

    if models:
        return max(models, key=_model_generation)
    return None


class GigaChatPlusTranslateProvider(GlossaryChatTranslateProvider):
    """GigaChat translation with the game name and a session glossary."""

    _empty_translation_message = INVALID_RESPONSE_MESSAGE

    def __init__(
        self,
        api_key: str = "",
        client: Optional[GigaChatClient] = None,
        glossary_store: Optional[GlossaryStore] = None,
    ):
        chat_client = client if client is not None else GigaChatClient(api_key)
        super().__init__(client=chat_client, glossary_store=glossary_store)
        # The model chosen last time, for logging a change and for the 402
        # message. "own" = differs from the direct method's (first) model.
        self._chosen_model = ""
        self._own_model = ""

    @property
    def name(self) -> str:
        return "GigaChat+"

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.GIGACHAT_PLUS

    def set_api_key(self, api_key: str) -> None:
        """Update the Authorization Key (on the shared client, if any)."""
        self._client.set_api_key(api_key)

    def _choose_model(self, models: List[str]) -> Optional[str]:
        """The strongest model from the shared list (see _preferred_model)."""
        chosen = _preferred_model(models)
        if chosen and chosen != self._chosen_model:
            logger.info(f"GigaChat+ model selected: {chosen}")
        self._chosen_model = chosen or ""
        own = chosen if chosen and models and chosen != models[0] else ""
        self._own_model = own
        return chosen

    def _translate_request(
        self, texts: List[str], source_lang: str, target_lang: str
    ) -> List[Optional[str]]:
        """
        Translate with context; a used-up token pool of GigaChat+'s own model
        is reported with the way out.

        Each model has its own free pool. When the strong model's pool ends,
        the direct method on the first model still works: the user is told
        to switch to it rather than silently getting a weaker translation.
        """
        try:
            return super()._translate_request(texts, source_lang, target_lang)
        except TokenQuotaError as e:
            if not self._own_model or e.model != self._own_model:
                raise
            raise RateLimitError(
                f"Закончился бесплатный лимит токенов модели {e.model} для GigaChat+. "
                "Переключитесь на метод GigaChat"
            ) from e

    async def test_network(self) -> tuple:
        return await asyncio.to_thread(self._client.probe)
