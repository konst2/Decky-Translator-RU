# providers/__init__.py
# Provider factory and manager

import hashlib
import logging
import time
from typing import List, Optional, Tuple

# Fields below that mirror a user setting start from the plugin-wide defaults
# (main.py overwrites them via configure()/setters right after start).
from settings_defaults import DEFAULTS

from .base import (
    OCRProvider,
    TranslationProvider,
    ProviderType,
    TextRegion,
    NetworkError,
    ApiKeyError,
    RateLimitError,
    TranslationSupersededError,
    TranslationUnavailableError,
)
from .capabilities import RAPIDOCR_AVAILABLE, RAPIDOCR_UNAVAILABLE_MESSAGE
from .google_ocr import GoogleVisionProvider
from .google_translate import GoogleTranslateProvider
from .yandex_translate import YandexTranslateProvider
from .gigachat_client import GigaChatClient
from .gigachat_translate import GigaChatTranslateProvider
from .gigachat_plus_translate import GigaChatPlusTranslateProvider
from .openai_client import OpenAICompatibleClient
from .openai_translate import OpenAICompatibleTranslateProvider
from .openai_plus_translate import OpenAIPlusTranslateProvider
from .glossary_translate import GlossaryChatTranslateProvider
from .glossary_store import GlossaryEntry, GlossaryStore, RejectedTerm
from .ocrspace import OCRSpaceProvider
from .free_translate import FreeTranslateProvider
from .mymemory_translate import MyMemoryTranslateProvider
from .rapidocr_provider import RapidOCRProvider
from .chromescreenai_provider import ChromeScreenAIProvider
from .gemini_vision import GeminiVisionProvider
from .ct2_translate import CT2TranslateProvider
from .opusmt_translate import OpusMtTranslateProvider
from .nllb_downloader import NLLBDownloader
from .opusmt_downloader import OpusMtDownloader
from .screenai_downloader import ScreenAIDownloader
from .rapidocr_downloader import RapidOCRDownloader

logger = logging.getLogger(__name__)

_REACHABILITY_TTL = 4.0

# The frontend asks for reachability every 10 s while the main tab is open.
# MyMemory has no free endpoint to probe: each probe is a real translation
# that eats its small daily quota, so its result is kept longer.
# GigaChat is a full LLM service; the token is cached, but there is no reason
# to ask it for the model list every 10 s either.
_REACHABILITY_TTL_BY_PROVIDER = {"mymemory": 60.0, "gigachat": 60.0, "gigachat_plus": 60.0}

_WEB_OCR_PROVIDERS = {"gemini_vision", "googlecloud", "ocrspace"}
_WEB_TRANSLATION_PROVIDERS = {
    "googlecloud", "freegoogle", "yandex", "gigachat", "gigachat_plus", "mymemory",
}

# Export all public classes
__all__ = [
    'OCRProvider',
    'TranslationProvider',
    'ProviderType',
    'TextRegion',
    'NetworkError',
    'ApiKeyError',
    'RateLimitError',
    'TranslationSupersededError',
    'TranslationUnavailableError',
    'GoogleVisionProvider',
    'GoogleTranslateProvider',
    'YandexTranslateProvider',
    'GigaChatTranslateProvider',
    'GigaChatPlusTranslateProvider',
    'OpenAICompatibleTranslateProvider',
    'OpenAIPlusTranslateProvider',
    'OCRSpaceProvider',
    'FreeTranslateProvider',
    'MyMemoryTranslateProvider',
    'RapidOCRProvider',
    'ChromeScreenAIProvider',
    'GeminiVisionProvider',
    'CT2TranslateProvider',
    'OpusMtTranslateProvider',
    'NLLBDownloader',
    'OpusMtDownloader',
    'ScreenAIDownloader',
    'RapidOCRDownloader',
    'ProviderManager',
]


class ProviderManager:
    """Factory and manager for OCR and Translation providers."""

    def __init__(self, glossary_store: Optional[GlossaryStore] = None):
        """
        Initialize the provider manager.

        glossary_store: where context-aware AI translation methods save their
        glossaries between plugin restarts (currently only GigaChat+, the
        pilot). None keeps them in memory only (tests, a store that failed
        to open).
        """
        # Provider instances (created on demand)
        self._ocr_providers = {}
        self._translation_providers = {}

        # Configuration
        self._use_free_providers = True  # Default to free providers
        self._google_api_key = ""
        self._gemini_api_key = ""
        self._yandex_api_key = ""
        self._yandex_folder_id = ""
        self._gigachat_api_key = ""
        # One client for both GigaChat methods: one access token and one model
        # cache, so switching between them costs no extra OAuth.
        self._gigachat_client = GigaChatClient()
        # One client for the OpenAI-compatible method: the address, the key
        # and the model come from the settings through set_openai_settings.
        self._openai_client = OpenAICompatibleClient()
        # The running game, for context-aware AI methods (see set_current_game).
        self._current_game = ""
        self._current_game_id = ""
        self._glossary_store = glossary_store
        self._mymemory_email = ""
        self._gemini_model = DEFAULTS["gemini_model"]
        self._gemini_target_language = DEFAULTS["target_language"]
        self._ocr_provider_preference = DEFAULTS["ocr_provider"]  # "rapidocr", "ocrspace", "googlecloud", "gemini_vision", or "chromescreenai"
        self._translation_provider_preference = DEFAULTS["translation_provider"]  # "mymemory", "freegoogle", "googlecloud", "yandex", "gigachat", "gigachat_plus", "openai_compatible", "openai_plus", "ct2" or "opusmt"
        self._rapidocr_confidence = DEFAULTS["rapidocr_confidence"]  # RapidOCR confidence threshold (0.0-1.0)
        self._rapidocr_box_thresh = DEFAULTS["rapidocr_box_thresh"]  # RapidOCR box detection threshold (0.0-1.0)
        self._rapidocr_unclip_ratio = DEFAULTS["rapidocr_unclip_ratio"]  # RapidOCR box expansion ratio (1.0-3.0)
        self._rapidocr_persistent_mode = DEFAULTS["rapidocr_persistent_mode"]  # Keep worker alive between requests
        self._chromescreenai_persistent_mode = DEFAULTS["chromescreenai_persistent_mode"]  # Same for Chrome Screen AI
        self._ct2_persistent_mode = DEFAULTS["ct2_persistent_mode"]  # Same for CT2/NLLB translation

        # CT2 translation
        self._ct2_models_dir = None
        self._model_manager = None

        # Lightweight Opus-MT en→ru model
        self._opusmt_models_dir = None
        self._opusmt_model_manager = None

        # Created on first configure() that supplies screenai_models_dir.
        self._screenai_downloader: Optional[ScreenAIDownloader] = None

        # Created on first configure() that supplies rapidocr_models_dir.
        self._rapidocr_downloader: Optional[RapidOCRDownloader] = None

        self._status_rapidocr_provider: Optional[RapidOCRProvider] = None
        self._reachability_cache: dict = {}

        logger.debug("ProviderManager initialized")

    def configure(
        self,
        use_free_providers: bool = True,
        google_api_key: str = "",
        gemini_api_key: str = "",
        yandex_api_key: str = "",
        yandex_folder_id: str = "",
        ocr_provider: str = "",
        translation_provider: str = "",
        ct2_models_dir: str = "",
        opusmt_models_dir: str = "",
        screenai_models_dir: str = "",
        rapidocr_models_dir: str = "",
    ) -> None:
        """
        Configure provider preferences.

        Args:
            use_free_providers: If True, use OCR.space + free Google Translate.
                                If False, use Google Cloud APIs (requires API key).
                                (Deprecated: use ocr_provider and translation_provider instead)
            google_api_key: Google Cloud API key (only needed for googlecloud providers)
            ocr_provider: OCR provider preference - "rapidocr", "ocrspace", "googlecloud", "gemini_vision", or "chromescreenai"
            translation_provider: Translation provider preference - "freegoogle", "googlecloud", or "ct2"
            ct2_models_dir: Directory for CT2 translation model storage
        """
        if ct2_models_dir:
            self._ct2_models_dir = ct2_models_dir
            if not self._model_manager:
                self._model_manager = NLLBDownloader(ct2_models_dir)
        if opusmt_models_dir:
            self._opusmt_models_dir = opusmt_models_dir
            if not self._opusmt_model_manager:
                self._opusmt_model_manager = OpusMtDownloader(opusmt_models_dir)
        if screenai_models_dir and not self._screenai_downloader:
            self._screenai_downloader = ScreenAIDownloader(screenai_models_dir)
        if rapidocr_models_dir and not self._rapidocr_downloader:
            self._rapidocr_downloader = RapidOCRDownloader(rapidocr_models_dir)
        self._google_api_key = google_api_key
        self._gemini_api_key = gemini_api_key
        self._yandex_api_key = yandex_api_key
        self._yandex_folder_id = yandex_folder_id

        # Handle ocr_provider setting (new way)
        if ocr_provider:
            self._ocr_provider_preference = ocr_provider
            # Derive use_free_providers for backwards compatibility
            self._use_free_providers = (ocr_provider != "googlecloud")
        else:
            # Backwards compatibility: derive from use_free_providers
            self._use_free_providers = use_free_providers
            # A rule, not the default: "free providers" means the free local OCR.
            # Taking DEFAULTS["ocr_provider"] here would pick a paid method if the
            # default ever became one.
            self._ocr_provider_preference = "chromescreenai" if use_free_providers else "googlecloud"

        # Handle translation_provider setting
        if translation_provider:
            self._translation_provider_preference = translation_provider
        elif not translation_provider and ocr_provider:
            # Backwards compatibility: if only ocr_provider is set, derive translation from it
            # googlecloud OCR -> googlecloud translation, others -> freegoogle
            self._translation_provider_preference = "googlecloud" if ocr_provider == "googlecloud" else "freegoogle"
        elif not use_free_providers:
            # Legacy: use_free_providers=False means Google Cloud for both
            self._translation_provider_preference = "googlecloud"

        # Update Google Cloud providers with new API key
        if ProviderType.GOOGLE in self._ocr_providers:
            self._ocr_providers[ProviderType.GOOGLE].set_api_key(google_api_key)
        if ProviderType.GOOGLE in self._translation_providers:
            self._translation_providers[ProviderType.GOOGLE].set_api_key(google_api_key)

        # Update Gemini Vision provider with new API key
        if ProviderType.GEMINI_VISION in self._ocr_providers:
            self._ocr_providers[ProviderType.GEMINI_VISION].set_api_key(gemini_api_key)

        # Update Yandex Translate provider with new credentials
        if ProviderType.YANDEX in self._translation_providers:
            self._translation_providers[ProviderType.YANDEX].set_credentials(
                yandex_api_key, yandex_folder_id
            )

        logger.debug(
            f"Provider config updated: ocr_provider={self._ocr_provider_preference}, "
            f"translation_provider={self._translation_provider_preference}, "
            f"google_api_key_set={bool(google_api_key)}, "
            f"yandex_configured={bool(yandex_api_key and yandex_folder_id)}"
        )

    def set_gemini_target_language(self, target_lang: str) -> None:
        """Update the Gemini Vision provider's target language before each OCR call."""
        self._gemini_target_language = target_lang
        gemini = self._ocr_providers.get(ProviderType.GEMINI_VISION)
        if gemini:
            gemini.set_target_language(target_lang)

    def set_mymemory_email(self, email: str) -> None:
        """Set the optional MyMemory contact email (raises its daily quota)."""
        # A separate setter, not a configure() argument: configure() is called
        # from many places in main.py with every argument spelled out, and a
        # call that forgot the new one would silently reset the email to "".
        self._mymemory_email = email
        mymemory = self._translation_providers.get(ProviderType.MYMEMORY)
        if mymemory:
            mymemory.set_email(email)

    def set_gigachat_api_key(self, api_key: str) -> None:
        """Set the GigaChat Authorization Key (same reason for a separate setter)."""
        self._gigachat_api_key = api_key
        # Both GigaChat methods use this client, so one call updates both.
        self._gigachat_client.set_api_key(api_key)

    def set_openai_settings(self, base_url: str, model: str, api_key: str) -> None:
        """
        Set the address, model and key of the OpenAI-compatible method.

        A separate setter for the same reason as the GigaChat key: configure()
        is called from many places with every argument spelled out, and a call
        that forgot one of the three would silently reset it to "".
        """
        self._openai_client.set_settings(base_url, model, api_key)

    def set_current_game(self, game: str, game_id: str = "") -> None:
        """
        Remember the running game for context-aware AI methods.

        Such a method puts the name into the prompt and switches the glossary
        when the game changes; game_id (the Steam appid) is the key of the
        saved glossary. Stored here too, so a provider created later gets
        them. Both glossary methods (GigaChat+ and OpenAI+) receive them.
        """
        self._current_game = game
        self._current_game_id = game_id
        for provider_type in (ProviderType.GIGACHAT_PLUS, ProviderType.OPENAI_PLUS):
            provider = self._translation_providers.get(provider_type)
            if provider:
                provider.set_game(game, game_id)

    # -- glossary form of context-aware AI methods --
    #
    # Through the provider, not straight to the store: the glossary of the
    # running game is also held in the provider's memory, and an entry
    # deleted only from the store would be saved back by the next
    # translation. The provider is created if needed (cheap: it shares the
    # client and opens no connections).
    #
    # The form names the method; the provider is created if needed (cheap:
    # it shares its client and opens no connections). GigaChat+ stays the
    # default so older callers keep working.

    def get_glossary(
        self,
        game_id: str,
        source_lang: str,
        target_lang: str,
        method: str = ProviderType.GIGACHAT_PLUS.value,
    ) -> List[GlossaryEntry]:
        return self._glossary_provider(method).glossary_for(game_id, source_lang, target_lang)

    def delete_glossary_entry(
        self,
        game_id: str,
        source_lang: str,
        target_lang: str,
        match_key: str,
        method: str = ProviderType.GIGACHAT_PLUS.value,
    ) -> bool:
        return self._glossary_provider(method).delete_glossary_entry(
            game_id, source_lang, target_lang, match_key
        )

    def reset_glossary(
        self,
        game_id: str,
        source_lang: str,
        target_lang: str,
        method: str = ProviderType.GIGACHAT_PLUS.value,
    ) -> bool:
        return self._glossary_provider(method).reset_glossary(game_id, source_lang, target_lang)

    def get_glossary_capacity(
        self, method: str = ProviderType.GIGACHAT_PLUS.value
    ) -> Tuple[int, int]:
        return self._glossary_provider(method).glossary_capacity()

    def get_rejected_terms(
        self,
        game_id: str,
        source_lang: str,
        target_lang: str,
        method: str = ProviderType.GIGACHAT_PLUS.value,
    ) -> List[RejectedTerm]:
        return self._glossary_provider(method).rejected_for(game_id, source_lang, target_lang)

    def get_glossary_view(
        self,
        game_id: str,
        source_lang: str,
        target_lang: str,
        method: str = ProviderType.GIGACHAT_PLUS.value,
    ) -> Tuple[List[GlossaryEntry], List[RejectedTerm]]:
        """Entries and black list as one snapshot (see glossary_view)."""
        return self._glossary_provider(method).glossary_view(game_id, source_lang, target_lang)

    def forbid_glossary_entry(
        self,
        game_id: str,
        source_lang: str,
        target_lang: str,
        match_key: str,
        method: str = ProviderType.GIGACHAT_PLUS.value,
    ) -> bool:
        return self._glossary_provider(method).forbid_glossary_entry(
            game_id, source_lang, target_lang, match_key
        )

    def allow_rejected_term(
        self,
        game_id: str,
        source_lang: str,
        target_lang: str,
        match_key: str,
        method: str = ProviderType.GIGACHAT_PLUS.value,
    ) -> bool:
        return self._glossary_provider(method).allow_rejected_term(
            game_id, source_lang, target_lang, match_key
        )

    def _glossary_provider(self, method: str) -> GlossaryChatTranslateProvider:
        try:
            provider_type = ProviderType(method)
        except ValueError:
            raise RuntimeError(f"Unknown glossary method: {method}") from None
        provider = self.get_translation_provider(provider_type)
        if not isinstance(provider, GlossaryChatTranslateProvider):
            raise RuntimeError(f"Method {method} has no glossary")
        return provider

    def _gigachat_plus(self) -> GigaChatPlusTranslateProvider:
        provider = self.get_translation_provider(ProviderType.GIGACHAT_PLUS)
        if not isinstance(provider, GigaChatPlusTranslateProvider):
            raise RuntimeError("GigaChat+ provider is not available")
        return provider

    def set_gemini_model(self, model: str) -> None:
        """Update the Gemini model. Recreates the provider on next use if model changed."""
        if self._gemini_model != model:
            self._gemini_model = model
            # Remove cached provider so it gets recreated with the new model
            self._ocr_providers.pop(ProviderType.GEMINI_VISION, None)

    def set_rapidocr_confidence(self, confidence: float) -> None:
        """
        Set the RapidOCR confidence threshold.

        Args:
            confidence: Minimum confidence (0.0-1.0) for RapidOCR results.
        """
        self._rapidocr_confidence = confidence
        # Update existing RapidOCR provider if it exists
        rapidocr = self._ocr_providers.get(ProviderType.RAPIDOCR)
        if rapidocr:
            rapidocr.set_min_confidence(confidence)
        logger.debug(f"RapidOCR confidence set to {confidence}")

    def set_rapidocr_box_thresh(self, box_thresh: float) -> None:
        """
        Set the RapidOCR box detection threshold.

        Args:
            box_thresh: Detection box confidence (0.0-1.0). Lower values detect more text.
        """
        self._rapidocr_box_thresh = box_thresh
        rapidocr = self._ocr_providers.get(ProviderType.RAPIDOCR)
        if rapidocr:
            rapidocr.set_box_thresh(box_thresh)
        logger.debug(f"RapidOCR box_thresh set to {box_thresh}")

    def set_rapidocr_unclip_ratio(self, unclip_ratio: float) -> None:
        """
        Set the RapidOCR box expansion ratio.

        Args:
            unclip_ratio: Box expansion ratio (1.0-3.0). Higher values expand detected boxes.
        """
        self._rapidocr_unclip_ratio = unclip_ratio
        rapidocr = self._ocr_providers.get(ProviderType.RAPIDOCR)
        if rapidocr:
            rapidocr.set_unclip_ratio(unclip_ratio)
        logger.debug(f"RapidOCR unclip_ratio set to {unclip_ratio}")

    def set_rapidocr_persistent_mode(
        self, enabled: bool, apply_to_provider: bool = True
    ) -> None:
        self._rapidocr_persistent_mode = bool(enabled)
        if not apply_to_provider:
            logger.debug(
                f"RapidOCR persistent_mode preference: {self._rapidocr_persistent_mode} "
                f"(not applied)"
            )
            return

        if self._rapidocr_persistent_mode and self._ocr_provider_preference == "rapidocr":
            rapidocr = self.get_ocr_provider(ProviderType.RAPIDOCR)
        else:
            rapidocr = self._ocr_providers.get(ProviderType.RAPIDOCR)
        if rapidocr:
            rapidocr.set_persistent_mode(self._rapidocr_persistent_mode)
        logger.debug(
            f"RapidOCR persistent_mode set to {self._rapidocr_persistent_mode}"
        )

    def stop_rapidocr_worker(self) -> None:
        rapidocr = self._ocr_providers.get(ProviderType.RAPIDOCR)
        if rapidocr:
            rapidocr.stop_worker()

    def resume_rapidocr_worker(self) -> None:
        if not self._rapidocr_persistent_mode:
            return
        if self._ocr_provider_preference != "rapidocr":
            return
        rapidocr = self.get_ocr_provider(ProviderType.RAPIDOCR)
        if rapidocr:
            rapidocr.set_persistent_mode(True)

    def set_chromescreenai_persistent_mode(
        self, enabled: bool, apply_to_provider: bool = True
    ) -> None:
        self._chromescreenai_persistent_mode = bool(enabled)
        if not apply_to_provider:
            return
        if self._chromescreenai_persistent_mode and self._ocr_provider_preference == "chromescreenai":
            provider = self.get_ocr_provider(ProviderType.CHROME_SCREEN_AI)
        else:
            provider = self._ocr_providers.get(ProviderType.CHROME_SCREEN_AI)
        if provider:
            provider.set_persistent_mode(self._chromescreenai_persistent_mode)

    def stop_chromescreenai_worker(self) -> None:
        provider = self._ocr_providers.get(ProviderType.CHROME_SCREEN_AI)
        if provider:
            provider.stop_worker()

    def resume_chromescreenai_worker(self) -> None:
        if not self._chromescreenai_persistent_mode:
            return
        if self._ocr_provider_preference != "chromescreenai":
            return
        provider = self.get_ocr_provider(ProviderType.CHROME_SCREEN_AI)
        if provider:
            provider.set_persistent_mode(True)

    def set_ct2_persistent_mode(
        self, enabled: bool, apply_to_provider: bool = True
    ) -> None:
        self._ct2_persistent_mode = bool(enabled)
        if not apply_to_provider:
            logger.debug(
                f"CT2 persistent_mode preference: {self._ct2_persistent_mode} (not applied)"
            )
            return
        for provider_type, preference, stop_worker in (
            (ProviderType.CT2, "ct2", self.stop_ct2_worker),
            (ProviderType.OPUSMT, "opusmt", self.stop_opusmt_worker),
        ):
            is_selected = self._translation_provider_preference == preference
            if not is_selected:
                # Only the selected offline model may be warmed up: two models
                # loaded at once do not fit comfortably in Steam Deck RAM.
                stop_worker()
            elif self._ct2_persistent_mode:
                provider = self.get_translation_provider(provider_type)
                if provider:
                    provider.set_persistent_mode(True)
            else:
                provider = self._translation_providers.get(provider_type)
                if provider:
                    provider.set_persistent_mode(False)
        logger.debug(f"CT2 persistent_mode set to {self._ct2_persistent_mode}")

    def stop_ct2_worker(self) -> None:
        provider = self._translation_providers.get(ProviderType.CT2)
        if provider:
            provider.set_persistent_mode(False)
            # set_persistent_mode(False) is a no-op when the flag is already off,
            # but a worker started by a normal translate may still be alive
            provider.shutdown()

    def stop_opusmt_worker(self) -> None:
        provider = self._translation_providers.get(ProviderType.OPUSMT)
        if provider:
            provider.set_persistent_mode(False)
            # Same as stop_ct2_worker: shut down explicitly, see comment there
            provider.shutdown()

    def stop_local_translation_workers(self) -> None:
        """Unload both offline models (e.g. the plugin was disabled)."""
        self.stop_ct2_worker()
        self.stop_opusmt_worker()

    def resume_ct2_worker(self) -> None:
        if not self._ct2_persistent_mode:
            return
        if self._translation_provider_preference != "ct2":
            return
        provider = self.get_translation_provider(ProviderType.CT2)
        if provider:
            provider.set_persistent_mode(True)

    def resume_opusmt_worker(self) -> None:
        if not self._ct2_persistent_mode:
            return
        if self._translation_provider_preference != "opusmt":
            return
        provider = self.get_translation_provider(ProviderType.OPUSMT)
        if provider:
            provider.set_persistent_mode(True)

    def get_ocr_provider(
        self,
        provider_type: Optional[ProviderType] = None
    ) -> Optional[OCRProvider]:
        """
        Get OCR provider, creating if necessary.

        Args:
            provider_type: Specific provider type, or None for default based on preference

        Returns:
            OCRProvider instance or None
        """
        if provider_type is None:
            # Determine provider type based on preference
            if self._ocr_provider_preference == "rapidocr":
                provider_type = ProviderType.RAPIDOCR
            elif self._ocr_provider_preference == "ocrspace":
                provider_type = ProviderType.OCR_SPACE
            elif self._ocr_provider_preference == "gemini_vision":
                provider_type = ProviderType.GEMINI_VISION
            elif self._ocr_provider_preference == "chromescreenai":
                provider_type = ProviderType.CHROME_SCREEN_AI
            else:  # "googlecloud"
                provider_type = ProviderType.GOOGLE

        if provider_type not in self._ocr_providers:
            if provider_type == ProviderType.RAPIDOCR:
                if not RAPIDOCR_AVAILABLE:
                    logger.warning(RAPIDOCR_UNAVAILABLE_MESSAGE)
                    return None
                models_dir = (
                    self._rapidocr_downloader.get_target_dir()
                    if self._rapidocr_downloader else ""
                )
                provider = RapidOCRProvider(
                    min_confidence=self._rapidocr_confidence,
                    models_dir=models_dir,
                    downloader=self._rapidocr_downloader,
                )
                provider.set_box_thresh(self._rapidocr_box_thresh)
                provider.set_unclip_ratio(self._rapidocr_unclip_ratio)
                if self._rapidocr_persistent_mode:
                    provider.set_persistent_mode(True)
                self._ocr_providers[provider_type] = provider
            elif provider_type == ProviderType.OCR_SPACE:
                self._ocr_providers[provider_type] = OCRSpaceProvider()
            elif provider_type == ProviderType.GOOGLE:
                self._ocr_providers[provider_type] = GoogleVisionProvider(
                    self._google_api_key
                )
            elif provider_type == ProviderType.GEMINI_VISION:
                provider = GeminiVisionProvider(
                    api_key=self._gemini_api_key,
                    model=self._gemini_model,
                )
                provider.set_target_language(self._gemini_target_language)
                self._ocr_providers[provider_type] = provider
            elif provider_type == ProviderType.CHROME_SCREEN_AI:
                model_dir = self._screenai_downloader.get_resources_dir() if self._screenai_downloader else ""
                provider = ChromeScreenAIProvider(
                    model_dir=model_dir,
                    downloader=self._screenai_downloader,
                )
                if self._chromescreenai_persistent_mode:
                    provider.set_persistent_mode(True)
                self._ocr_providers[provider_type] = provider

        return self._ocr_providers.get(provider_type)

    def get_translation_provider(
        self,
        provider_type: Optional[ProviderType] = None
    ) -> Optional[TranslationProvider]:
        """
        Get translation provider, creating if necessary.

        Args:
            provider_type: Specific provider type, or None for default based on preference

        Returns:
            TranslationProvider instance or None
        """
        if provider_type is None:
            # Use translation provider preference (independent of OCR choice)
            if self._translation_provider_preference == "googlecloud":
                provider_type = ProviderType.GOOGLE
            elif self._translation_provider_preference == "yandex":
                provider_type = ProviderType.YANDEX
            elif self._translation_provider_preference == "gigachat":
                provider_type = ProviderType.GIGACHAT
            elif self._translation_provider_preference == "gigachat_plus":
                provider_type = ProviderType.GIGACHAT_PLUS
            elif self._translation_provider_preference == "openai_compatible":
                provider_type = ProviderType.OPENAI_COMPATIBLE
            elif self._translation_provider_preference == "openai_plus":
                provider_type = ProviderType.OPENAI_PLUS
            elif self._translation_provider_preference == "mymemory":
                provider_type = ProviderType.MYMEMORY
            elif self._translation_provider_preference == "ct2":
                provider_type = ProviderType.CT2
            elif self._translation_provider_preference == "opusmt":
                provider_type = ProviderType.OPUSMT
            else:
                provider_type = ProviderType.FREE_GOOGLE

        if provider_type not in self._translation_providers:
            if provider_type == ProviderType.FREE_GOOGLE:
                self._translation_providers[provider_type] = FreeTranslateProvider()
            elif provider_type == ProviderType.GOOGLE:
                self._translation_providers[provider_type] = GoogleTranslateProvider(
                    self._google_api_key
                )
            elif provider_type == ProviderType.YANDEX:
                self._translation_providers[provider_type] = YandexTranslateProvider(
                    api_key=self._yandex_api_key,
                    folder_id=self._yandex_folder_id,
                )
            elif provider_type == ProviderType.GIGACHAT:
                self._translation_providers[provider_type] = GigaChatTranslateProvider(
                    client=self._gigachat_client,
                )
            elif provider_type == ProviderType.GIGACHAT_PLUS:
                provider = GigaChatPlusTranslateProvider(
                    client=self._gigachat_client,
                    glossary_store=self._glossary_store,
                )
                provider.set_game(self._current_game, self._current_game_id)
                self._translation_providers[provider_type] = provider
            elif provider_type == ProviderType.OPENAI_COMPATIBLE:
                self._translation_providers[provider_type] = OpenAICompatibleTranslateProvider(
                    client=self._openai_client,
                )
            elif provider_type == ProviderType.OPENAI_PLUS:
                provider = OpenAIPlusTranslateProvider(
                    client=self._openai_client,
                    glossary_store=self._glossary_store,
                )
                provider.set_game(self._current_game, self._current_game_id)
                self._translation_providers[provider_type] = provider
            elif provider_type == ProviderType.MYMEMORY:
                self._translation_providers[provider_type] = MyMemoryTranslateProvider(
                    email=self._mymemory_email
                )
            elif provider_type == ProviderType.CT2:
                if self._model_manager:
                    provider = CT2TranslateProvider(
                        model_manager=self._model_manager
                    )
                    if self._ct2_persistent_mode:
                        provider.set_persistent_mode(True)
                    self._translation_providers[provider_type] = provider
            elif provider_type == ProviderType.OPUSMT:
                if self._opusmt_model_manager:
                    provider = OpusMtTranslateProvider(
                        model_manager=self._opusmt_model_manager
                    )
                    if self._ct2_persistent_mode:
                        provider.set_persistent_mode(True)
                    self._translation_providers[provider_type] = provider

        return self._translation_providers.get(provider_type)

    async def recognize_text(
        self,
        image_data: bytes,
        language: str = "auto"
    ) -> List[TextRegion]:
        """
        Perform OCR with automatic provider selection.

        Args:
            image_data: Raw image bytes
            language: Language code or "auto"

        Returns:
            List of TextRegion objects
        """
        provider = self.get_ocr_provider()
        if provider and provider.is_available(language):
            provider_name = provider.name
            logger.debug(f"Using {provider_name} for OCR")
            return await provider.recognize(image_data, language)

        logger.warning("No OCR provider available")
        return []

    async def translate_text(
        self,
        texts: List[str],
        source_lang: str,
        target_lang: str
    ) -> List[str]:
        """
        Perform translation with automatic provider selection.

        Args:
            texts: List of texts to translate
            source_lang: Source language code
            target_lang: Target language code

        Returns:
            List of translated texts
        """
        if not texts:
            return []

        provider = self.get_translation_provider()
        if provider and provider.is_available(source_lang, target_lang):
            provider_name = provider.name
            logger.debug(f"Using {provider_name} for translation")
            return await provider.translate_batch(texts, source_lang, target_lang)

        # Returning the original texts here looked like a successful
        # translation to the user, so this is an error now.
        logger.warning("No translation provider available")
        raise TranslationUnavailableError(
            "Выбранный метод перевода не настроен или не поддерживает эту пару языков. "
            "Проверьте вкладку «Перевод»"
        )

    def get_provider_status(self) -> dict:
        """
        Get current provider configuration and availability status.

        Returns:
            Dictionary with provider status information
        """
        ocr_provider = self.get_ocr_provider()
        trans_provider = self.get_translation_provider()

        status = {
            "use_free_providers": self._use_free_providers,
            "ocr_provider_preference": self._ocr_provider_preference,
            "translation_provider_preference": self._translation_provider_preference,
            "google_api_configured": bool(self._google_api_key),
            "gemini_api_configured": bool(self._gemini_api_key),
            "yandex_api_configured": bool(self._yandex_api_key and self._yandex_folder_id),
            "gigachat_api_configured": bool(self._gigachat_api_key),
            "ocr_provider": ocr_provider.name if ocr_provider else "None",
            "translation_provider": trans_provider.name if trans_provider else "None",
            "ocr_available": ocr_provider.is_available() if ocr_provider else False,
            "translation_available": trans_provider.is_available("auto", "en") if trans_provider else False,
        }

        # Add OCR.space usage stats if using ocrspace (OCR.space) provider
        if self._ocr_provider_preference == "ocrspace" and ocr_provider:
            if hasattr(ocr_provider, 'get_usage_stats'):
                status["ocr_usage"] = ocr_provider.get_usage_stats()

        # Add RapidOCR availability info
        status["rapidocr_supported"] = RAPIDOCR_AVAILABLE
        if not RAPIDOCR_AVAILABLE:
            status["rapidocr_available"] = False
            status["rapidocr_languages"] = []
            status["rapidocr_info"] = {}
            status["rapidocr_error"] = RAPIDOCR_UNAVAILABLE_MESSAGE
        else:
            rapidocr = self._ocr_providers.get(ProviderType.RAPIDOCR)
            if rapidocr is None:
                if self._status_rapidocr_provider is None:
                    models_dir = (
                        self._rapidocr_downloader.get_target_dir()
                        if self._rapidocr_downloader else ""
                    )
                    self._status_rapidocr_provider = RapidOCRProvider(
                        min_confidence=self._rapidocr_confidence,
                        models_dir=models_dir,
                        downloader=self._rapidocr_downloader,
                    )
                rapidocr = self._status_rapidocr_provider
            rapidocr_available = rapidocr.is_available()
            status["rapidocr_available"] = rapidocr_available
            status["rapidocr_languages"] = rapidocr.get_supported_languages() if rapidocr_available else []
            status["rapidocr_info"] = rapidocr.get_rapidocr_info()
            status["rapidocr_error"] = rapidocr.get_init_error()

        status["nllb_downloaded"] = self.is_nllb_model_downloaded()
        status["opusmt_downloaded"] = self.is_opusmt_model_downloaded()
        status["chromescreenai_downloaded"] = self.is_chromescreenai_downloaded()
        status["rapidocr_downloaded"] = self.is_rapidocr_models_downloaded()

        nllb_dl = self._model_manager.get_download_status() if self._model_manager else {}
        status["nllb_downloading"] = bool(nllb_dl.get("downloading"))
        status["nllb_progress"] = float(nllb_dl.get("progress") or 0)

        opusmt_dl = (
            self._opusmt_model_manager.get_download_status()
            if self._opusmt_model_manager else {}
        )
        status["opusmt_downloading"] = bool(opusmt_dl.get("downloading"))
        status["opusmt_progress"] = float(opusmt_dl.get("progress") or 0)

        scai_dl = self._screenai_downloader.get_status() if self._screenai_downloader else {}
        status["chromescreenai_downloading"] = bool(scai_dl.get("downloading"))
        status["chromescreenai_progress"] = float(scai_dl.get("progress") or 0)

        rapidocr_dl = self._rapidocr_downloader.get_status() if self._rapidocr_downloader else {}
        status["rapidocr_downloading"] = bool(rapidocr_dl.get("downloading"))
        status["rapidocr_progress"] = float(rapidocr_dl.get("progress") or 0)

        return status

    async def check_web_reachability(self) -> dict:
        """Probe reachability of the currently selected web providers."""
        ocr_pref = self._ocr_provider_preference
        trans_pref = self._translation_provider_preference

        result = {"ocr": None, "translation": None, "checked_at": time.time()}

        # gemini_vision is a combined OCR+translation call; probe once and mirror
        if ocr_pref == "gemini_vision":
            r = await self._probe_cached("gemini_vision", "ocr", self._gemini_api_key)
            result["ocr"] = r
            result["translation"] = r
            return result

        if ocr_pref in _WEB_OCR_PROVIDERS:
            key = self._google_api_key if ocr_pref == "googlecloud" else ""
            result["ocr"] = await self._probe_cached(ocr_pref, "ocr", key)

        if trans_pref in _WEB_TRANSLATION_PROVIDERS:
            if trans_pref == "googlecloud":
                key = self._google_api_key
            elif trans_pref == "yandex":
                key = f"{self._yandex_api_key}|{self._yandex_folder_id}"
            elif trans_pref in ("gigachat", "gigachat_plus"):
                key = self._gigachat_api_key
            elif trans_pref == "mymemory":
                # Part of the cache key, so a corrected email is re-probed at
                # once instead of showing "wrong email" for up to a minute.
                key = self._mymemory_email
            else:
                key = ""
            result["translation"] = await self._probe_cached(trans_pref, "translation", key)

        return result

    async def _probe_cached(self, provider: str, kind: str, api_key: str) -> dict:
        key_hash = hashlib.sha256((api_key or "").encode("utf-8")).hexdigest()[:16]
        cache_key = (provider, kind, key_hash)
        cached = self._reachability_cache.get(cache_key)
        now = time.time()
        ttl = _REACHABILITY_TTL_BY_PROVIDER.get(provider, _REACHABILITY_TTL)
        if cached and (now - cached[0]) < ttl:
            return cached[1]

        ok, reason = await self._probe_provider(provider, kind)
        result = {"ok": ok, "reason": reason, "provider": provider}
        self._reachability_cache[cache_key] = (now, result)
        return result

    async def _probe_provider(self, provider: str, kind: str) -> tuple:
        try:
            if provider == "gemini_vision":
                p = self.get_ocr_provider(ProviderType.GEMINI_VISION)
            elif provider == "googlecloud" and kind == "ocr":
                p = self.get_ocr_provider(ProviderType.GOOGLE)
            elif provider == "googlecloud" and kind == "translation":
                p = self.get_translation_provider(ProviderType.GOOGLE)
            elif provider == "yandex" and kind == "translation":
                p = self.get_translation_provider(ProviderType.YANDEX)
            elif provider == "gigachat" and kind == "translation":
                p = self.get_translation_provider(ProviderType.GIGACHAT)
            elif provider == "gigachat_plus" and kind == "translation":
                p = self.get_translation_provider(ProviderType.GIGACHAT_PLUS)
            elif provider == "ocrspace":
                p = self.get_ocr_provider(ProviderType.OCR_SPACE)
            elif provider == "freegoogle":
                p = self.get_translation_provider(ProviderType.FREE_GOOGLE)
            elif provider == "mymemory":
                p = self.get_translation_provider(ProviderType.MYMEMORY)
            else:
                return False, f"Неизвестный провайдер: {provider}"

            if p is None or not hasattr(p, "test_network"):
                return False, "Провайдер недоступен"

            return await p.test_network()
        except Exception as e:
            logger.warning(f"Reachability probe failed for {provider}/{kind}: {e}")
            return False, f"Ошибка проверки: {type(e).__name__}"

    # -- NLLB model management --

    def is_nllb_model_downloaded(self):
        if self._model_manager:
            return self._model_manager.is_model_downloaded()
        return False

    def get_nllb_model_status(self):
        if not self._model_manager:
            return {"downloaded": False, "size": 0, "downloading": False, "progress": 0, "error": None}
        dl_status = self._model_manager.get_download_status()
        return {
            "downloaded": self._model_manager.is_model_downloaded(),
            "size": self._model_manager.get_model_size(),
            "approx_size_mb": self._model_manager.get_approx_size_mb(),
            "downloading": dl_status["downloading"],
            "progress": dl_status["progress"],
            "error": dl_status["error"],
        }

    def download_nllb_model(self):
        if self._model_manager:
            return self._model_manager.start_download()
        return False

    def delete_nllb_model(self):
        if not self._model_manager:
            return False
        ct2 = self._translation_providers.get(ProviderType.CT2)
        if ct2 and hasattr(ct2, '_loaded_model_dir'):
            if ct2._loaded_model_dir == self._model_manager.get_model_dir():
                ct2.unload_current_model()
        return self._model_manager.delete_model()

    def cancel_nllb_download(self):
        if self._model_manager:
            self._model_manager.cancel_download()

    def clear_nllb_download_error(self):
        if self._model_manager:
            self._model_manager.clear_download_error()

    # -- Opus-MT model management --

    def is_opusmt_model_downloaded(self):
        if self._opusmt_model_manager:
            return self._opusmt_model_manager.is_model_downloaded()
        return False

    def get_opusmt_model_status(self):
        if not self._opusmt_model_manager:
            return {"downloaded": False, "size": 0, "downloading": False,
                    "progress": 0, "error": None}
        dl_status = self._opusmt_model_manager.get_download_status()
        return {
            "downloaded": self._opusmt_model_manager.is_model_downloaded(),
            "size": self._opusmt_model_manager.get_model_size(),
            "approx_size_mb": self._opusmt_model_manager.get_approx_size_mb(),
            "downloading": dl_status["downloading"],
            "progress": dl_status["progress"],
            "error": dl_status["error"],
        }

    def download_opusmt_model(self):
        if self._opusmt_model_manager:
            return self._opusmt_model_manager.start_download()
        return False

    def delete_opusmt_model(self):
        if not self._opusmt_model_manager:
            return False
        provider = self._translation_providers.get(ProviderType.OPUSMT)
        if provider and hasattr(provider, '_loaded_model_dir'):
            if provider._loaded_model_dir == self._opusmt_model_manager.get_model_dir():
                provider.unload_current_model()
        return self._opusmt_model_manager.delete_model()

    def cancel_opusmt_download(self):
        if self._opusmt_model_manager:
            self._opusmt_model_manager.cancel_download()

    def clear_opusmt_download_error(self):
        if self._opusmt_model_manager:
            self._opusmt_model_manager.clear_download_error()

    # -- Chrome Screen AI download management --

    def is_chromescreenai_downloaded(self) -> bool:
        if self._screenai_downloader:
            return self._screenai_downloader.is_installed()
        return False

    def get_chromescreenai_status(self) -> dict:
        if not self._screenai_downloader:
            return {
                "downloaded": False, "size": 0, "approx_size_mb": 120,
                "downloading": False, "progress": 0, "error": None,
            }
        return self._screenai_downloader.get_status()

    def download_chromescreenai(self) -> bool:
        if self._screenai_downloader:
            return self._screenai_downloader.start_download()
        return False

    def cancel_chromescreenai_download(self) -> None:
        if self._screenai_downloader:
            self._screenai_downloader.cancel_download()

    def clear_chromescreenai_error(self) -> None:
        if self._screenai_downloader:
            self._screenai_downloader.clear_error()

    def delete_chromescreenai(self) -> bool:
        if not self._screenai_downloader:
            return False
        provider = self._ocr_providers.get(ProviderType.CHROME_SCREEN_AI)
        if provider and hasattr(provider, 'stop_worker'):
            provider.stop_worker()
        # Drop the cached provider so it re-checks availability after delete.
        self._ocr_providers.pop(ProviderType.CHROME_SCREEN_AI, None)
        return self._screenai_downloader.delete()

    # -- RapidOCR model download management --

    def is_rapidocr_models_downloaded(self) -> bool:
        if self._rapidocr_downloader:
            return self._rapidocr_downloader.is_installed()
        return False

    def get_rapidocr_models_status(self) -> dict:
        if not self._rapidocr_downloader:
            return {
                "downloaded": False, "size": 0, "approx_size_mb": 75,
                "downloading": False, "progress": 0, "error": None,
                "supported": RAPIDOCR_AVAILABLE,
            }
        return {
            **self._rapidocr_downloader.get_status(),
            "supported": RAPIDOCR_AVAILABLE,
        }

    def download_rapidocr_models(self) -> bool:
        if not RAPIDOCR_AVAILABLE:
            return False
        if self._rapidocr_downloader:
            return self._rapidocr_downloader.start_download()
        return False

    def cancel_rapidocr_models_download(self) -> None:
        if self._rapidocr_downloader:
            self._rapidocr_downloader.cancel_download()

    def clear_rapidocr_models_error(self) -> None:
        if self._rapidocr_downloader:
            self._rapidocr_downloader.clear_error()

    def delete_rapidocr_models(self) -> bool:
        if not self._rapidocr_downloader:
            return False
        provider = self._ocr_providers.get(ProviderType.RAPIDOCR)
        if provider and hasattr(provider, 'stop_worker'):
            provider.stop_worker()
        # Drop the cached provider so it re-checks availability after delete.
        self._ocr_providers.pop(ProviderType.RAPIDOCR, None)
        return self._rapidocr_downloader.delete()

    def shutdown(self):
        # Before main.py closes the glossary store: a pending cleanup timer
        # of any glossary method must not send a request or write after the
        # unload.
        for provider_type in (ProviderType.GIGACHAT_PLUS, ProviderType.OPENAI_PLUS):
            glossary_provider = self._translation_providers.get(provider_type)
            if isinstance(glossary_provider, GlossaryChatTranslateProvider):
                glossary_provider.shutdown()
        for provider_type in (ProviderType.CT2, ProviderType.OPUSMT):
            local = self._translation_providers.get(provider_type)
            if local and hasattr(local, 'shutdown'):
                local.shutdown()
        rapidocr = self._ocr_providers.get(ProviderType.RAPIDOCR)
        if rapidocr and hasattr(rapidocr, 'stop_worker'):
            rapidocr.stop_worker()
        screenai = self._ocr_providers.get(ProviderType.CHROME_SCREEN_AI)
        if screenai and hasattr(screenai, 'stop_worker'):
            screenai.stop_worker()
