# providers/base.py
# Abstract base classes for OCR and Translation providers

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
from enum import Enum


class NetworkError(Exception):
    """Raised when a network connection error occurs."""
    pass


class ApiKeyError(Exception):
    """Raised when the API key is invalid or missing."""
    pass


class RateLimitError(Exception):
    """Raised when API rate limit is exceeded."""
    pass


class TranslationSupersededError(Exception):
    """Raised when a newer screen came while this translation waited for its
    turn: the user closed the overlay and asked again, so the frontend would
    throw this result away. Not an error for the user; the request is simply
    not sent."""
    pass


class TranslationUnavailableError(Exception):
    """Raised when the selected translation provider cannot serve the request
    (not configured, or the language pair is not supported)."""
    pass


# Russian user-facing texts for Google Cloud errors. "Key" reasons point at
# the user's key/project setup, so call sites compare them as one tuple.
GOOGLE_ERR_INVALID_KEY = "Неверный API-ключ"
GOOGLE_ERR_API_DISABLED = "API не включён в Cloud-проекте"
GOOGLE_ERR_BILLING_DISABLED = "Оплата не включена в Cloud-проекте"
GOOGLE_ERR_KEY_BLOCKED = "Доступ запрещён (ограничения ключа)"
GOOGLE_ERR_RATE_LIMITED = "Превышен лимит запросов"

GOOGLE_KEY_ERROR_REASONS = (
    GOOGLE_ERR_INVALID_KEY,
    GOOGLE_ERR_API_DISABLED,
    GOOGLE_ERR_BILLING_DISABLED,
    GOOGLE_ERR_KEY_BLOCKED,
)


def classify_google_error(status_code: int, body: str) -> str:
    """Russian user-facing text for a non-200 Google API response."""
    body = body or ""
    if 'API_KEY_INVALID' in body or 'API key not valid' in body:
        return GOOGLE_ERR_INVALID_KEY
    if 'SERVICE_DISABLED' in body or 'has not been used' in body or 'it is disabled' in body:
        return GOOGLE_ERR_API_DISABLED
    if 'BILLING_DISABLED' in body or 'billing' in body:
        return GOOGLE_ERR_BILLING_DISABLED
    if status_code == 401:
        return GOOGLE_ERR_INVALID_KEY
    if status_code == 403:
        return GOOGLE_ERR_KEY_BLOCKED
    if status_code == 429:
        return GOOGLE_ERR_RATE_LIMITED
    return f"Ошибка API (код {status_code})"


class ProviderType(Enum):
    """Enum for available provider types."""
    GOOGLE = "google"           # Google Cloud (requires API key)
    OCR_SPACE = "ocrspace"      # OCR.space (free, no key needed)
    FREE_GOOGLE = "freegoogle"  # Free Google Translate via deep-translator
    RAPIDOCR = "rapidocr"       # Local RapidOCR via ONNX Runtime (no internet required)
    GEMINI_VISION = "gemini_vision"  # Gemini Vision (OCR + translation in one step)
    CT2 = "ct2"                 # CTranslate2 translation (NLLB-200)
    OPUSMT = "opusmt"           # CTranslate2 + Opus-MT en→ru (light offline model)
    CHROME_SCREEN_AI = "chromescreenai"  # Chrome Screen AI
    YANDEX = "yandex"           # Yandex Cloud Translate (requires API key + folder ID)
    MYMEMORY = "mymemory"       # MyMemory (free, no key; optional email raises the quota)
    GIGACHAT = "gigachat"       # GigaChat (Sber LLM; requires an Authorization Key)
    GIGACHAT_PLUS = "gigachat_plus"  # GigaChat with game name and a running glossary
    OPENAI_COMPATIBLE = "openai_compatible"  # Any OpenAI-compatible chat API (DeepSeek, OpenRouter, Ollama)
    OPENAI_PLUS = "openai_plus"  # OpenAI-compatible with the game name and a glossary


@dataclass
class TextRegion:
    """Represents a detected text region from OCR."""
    text: str
    rect: Dict[str, int]  # left, top, right, bottom
    confidence: float = 0.0
    is_dialog: bool = False
    bg_color: Optional[List[int]] = None  # [R, G, B] average background color
    translated_text: Optional[str] = None  # Pre-translated text
    # Screen AI layout id of the visual block this line belongs to: lines of
    # one dialogue box share it. None when the provider has no such id.
    block_id: Optional[int] = None

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        d = {
            "text": self.text,
            "rect": self.rect,
            "confidence": self.confidence,
            "isDialog": self.is_dialog
        }
        if self.bg_color is not None:
            d["bgColor"] = self.bg_color
        if self.translated_text is not None:
            d["translatedText"] = self.translated_text
        if self.block_id is not None:
            d["blockId"] = self.block_id
        return d


@dataclass(frozen=True)
class LocalModel:
    """
    Скачиваемая модель локального метода — то, что нужно сказать о ней
    пользователю: «Модель Chrome Screen AI не скачана (~120 МБ)».
    """
    # Название модели для сообщений. Это бренд, он не переводится.
    label: str
    # Примерный размер загрузки. Брать из модуля загрузчика, а не писать
    # число заново: размер должен жить в одном месте.
    approx_size_mb: int


class ModelContract(ABC):
    """
    Часть контракта провайдера про модель — общая для распознавания
    и перевода. По ней `readiness.py` отвечает «модель не скачана» для
    любого метода, в том числе нового, о котором readiness ничего не знает.

    Оба метода абстрактные намеренно: провайдер без них не создастся
    (TypeError), и забыть о модели молча нельзя.
    """

    @abstractmethod
    def local_model(self) -> Optional[LocalModel]:
        """Модель метода, если он работает на устройстве; None — облачный метод."""
        pass

    @abstractmethod
    def is_model_downloaded(self) -> bool:
        """
        Скачана ли модель. Облачному методу модель не нужна — он возвращает True.
        Должна быть дешёвой (только наличие файлов): зовётся на каждый хоткей.
        """
        pass

    def is_local(self) -> bool:
        """Работает ли метод на устройстве. Выводится из local_model(), чтобы не разойтись с ним."""
        return self.local_model() is not None


class OCRProvider(ModelContract):
    """Abstract base class for OCR providers."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the provider name."""
        pass

    @property
    @abstractmethod
    def provider_type(self) -> ProviderType:
        """Return the provider type enum."""
        pass

    @abstractmethod
    async def recognize(self, image_data: bytes, language: str = "auto") -> List[TextRegion]:
        """
        Perform OCR on image data and return text regions.

        Args:
            image_data: Raw image bytes (PNG/JPEG)
            language: Language code or "auto" for auto-detection

        Returns:
            List of TextRegion objects with detected text and positions
        """
        pass

    @abstractmethod
    def is_available(self, language: str = "auto") -> bool:
        """
        Check if OCR is available for the given language.

        Args:
            language: Language code to check

        Returns:
            True if the provider can handle this language
        """
        pass

    @abstractmethod
    def get_supported_languages(self) -> List[str]:
        """
        Return list of supported language codes.

        Returns:
            List of ISO 639-1 language codes
        """
        pass


class TranslationProvider(ModelContract):
    """Abstract base class for translation providers."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the provider name."""
        pass

    @property
    @abstractmethod
    def provider_type(self) -> ProviderType:
        """Return the provider type enum."""
        pass

    @abstractmethod
    async def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        """
        Translate text from source to target language.

        Args:
            text: Text to translate
            source_lang: Source language code (or "auto" for detection)
            target_lang: Target language code

        Returns:
            Translated text
        """
        pass

    @abstractmethod
    async def translate_batch(self, texts: List[str], source_lang: str, target_lang: str) -> List[str]:
        """
        Translate multiple texts efficiently.

        Args:
            texts: List of texts to translate
            source_lang: Source language code
            target_lang: Target language code

        Returns:
            List of translated texts
        """
        pass

    @abstractmethod
    def is_available(self, source_lang: str, target_lang: str) -> bool:
        """
        Check if translation is available for the language pair.

        Args:
            source_lang: Source language code
            target_lang: Target language code

        Returns:
            True if the provider can handle this language pair
        """
        pass

    @abstractmethod
    def get_supported_languages(self) -> List[str]:
        """
        Return list of supported language codes.

        Returns:
            List of language codes
        """
        pass
