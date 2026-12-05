# providers/openai_plus_translate.py
# OpenAI+ : OpenAI-compatible translation with context.
#
# The glossary, parsing, persistence and cleanup live in the shared
# glossary_translate.py base. This module supplies the OpenAI-compatible
# client and owns its prompt texts: tuning them here never touches GigaChat+.

import logging
from typing import List, Optional, Tuple

from .base import ProviderType
from .glossary_store import GlossaryEntry, GlossaryStore
from .glossary_translate import (
    GlossaryChatTranslateProvider,
    _CLEANUP_KIND_COMMON_WORDS,
    _CLEANUP_KIND_INTERFACE,
    _FORM_FIX_MARK,
    _GLOSSARY_SEPARATOR,
    _flatten,
    _language_name,
)
from .openai_client import OpenAICompatibleClient

logger = logging.getLogger(__name__)


# Own copies, not shared constants: changing OpenAI+'s wording must not
# change GigaChat+'s. The texts start identical to the tested ones.
_OPENAI_RUSSIAN_ADDRESS_RULE = (
    " «Ты» или «вы» выбирай по отношениям говорящего и собеседника, как в хорошей художественной "
    "локализации: друзья, спутники, родные, ровесники, а также грубость и презрение — «ты»; слуга к "
    "господину, к правителю, к незнакомцу, вежливый торговец или стражник — «вы». Это касается и "
    "обращений персонажей к игроку. Системные сообщения, подсказки и повествование, обращённые к "
    "игроку, — всегда на «вы». Держи выбранное обращение одинаковым для одной пары собеседников."
)
_OPENAI_CLEANUP_INSTRUCTION = (
    "В словарь должны попадать только имена персонажей, названия мест, фракций, божеств, "
    "особых предметов, существ и понятий мира этой игры. Элементы интерфейса — это кнопки, "
    "пункты меню, подсказки управления и системные надписи (например, Auto Mode, Backlog, "
    "Skip, Save, Options, Continue), в том числе с буквой или названием кнопки геймпада впереди "
    "(A Next, Y Auto Mode, lb Back) и склеенные при распознавании текста (AutoMode, BHide Window).\n"
    "Найди в словаре записи, которые являются элементами интерфейса, а не частью мира игры. "
    "Ответь только номерами таких записей через запятую, без пояснений. "
    "Если таких записей нет, ответь «нет»."
)
_OPENAI_CLEANUP_COMMON_WORDS_INSTRUCTION = (
    "В словаре должны оставаться только имена и названия из мира этой игры: персонажи, страны, "
    "города, отряды, титулы, заведения, божества, особые предметы, существа и понятия, кодовые "
    "имена — даже если они состоят из обычных слов (например, Knights of the Rose, Shogun, Ace).\n"
    "Найди записи, которым в словаре не место: обычные слова и описания без имени собственного — "
    "роли, обращения, должности, общие названия людей и мест (например, Soldier, Grandpa, Girl, Sir, "
    "village, bandit leader).\n"
    "Признак обычного слова: его можно перевести без знания игры, и в любой другой истории оно "
    "значило бы то же самое.\n"
    "Ответь только номерами таких записей через запятую, без пояснений. "
    "Если таких записей нет, ответь «нет»."
)


class OpenAIPlusTranslateProvider(GlossaryChatTranslateProvider):
    """OpenAI-compatible translation with the game name and a glossary."""

    _empty_translation_message = "Сервер вернул пустой перевод"

    def __init__(
        self,
        client: Optional[OpenAICompatibleClient] = None,
        glossary_store: Optional[GlossaryStore] = None,
    ):
        chat_client = client if client is not None else OpenAICompatibleClient()
        super().__init__(client=chat_client, glossary_store=glossary_store)

    @property
    def name(self) -> str:
        return "OpenAI+"

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.OPENAI_PLUS

    def _glossary_variant(self) -> str:
        """Each model keeps its own glossary; the shared client holds the name."""
        return self._client.model

    def _context_messages(
        self,
        texts: List[str],
        source_lang: str,
        target_lang: str,
        game: str,
        glossary: List[Tuple[str, str]],
        speech_notes: Optional[List[Tuple[str, str]]] = None,
    ) -> List[dict]:
        """Own prompt text: edits here never reach GigaChat+."""
        target_name = _language_name(target_lang)
        system = self._system_prompt(source_lang, target_lang)
        if game:
            system += (
                f" Это текст из игры «{game}»: учитывай её мир, персонажей и устоявшиеся термины."
                f" Если уверенно знаешь, как имена и термины переведены в официальной локализации"
                f" этой игры на {target_name}, используй этот перевод."
            )
        if target_lang == "ru":
            system += _OPENAI_RUSSIAN_ADDRESS_RULE

        parts = []
        if glossary:
            glossary_lines = "\n".join(f"{term} → {translation}" for term, translation in glossary)
            parts.append(
                "Словарь игры — переводи эти имена и термины именно так:\n"
                f"{glossary_lines}"
            )
        if speech_notes:
            speech_lines = "\n".join(f"{term} — {note}" for term, note in speech_notes)
            parts.append(
                "Как персонажи говорили раньше (манера может меняться):\n"
                f"{speech_lines}"
            )

        lines = "\n".join(
            f"{number}. {_flatten(text)}" for number, text in enumerate(texts, start=1)
        )
        parts.append(
            f"Ниже {len(texts)} строк текста из игры. Переведи каждую строку на {target_name}.\n"
            f"Ответь ровно {len(texts)} строками в формате «<номер>. <перевод>», в том же порядке.\n"
            f"Затем напиши строку «{_GLOSSARY_SEPARATOR}» и под ней записи для словаря, "
            "по одной в строке: имя или термин как в исходном тексте, стрелка «→», твой перевод "
            "в начальной форме — как в словаре, а не в форме из этой фразы "
            "(Geralt → Геральт, а не Геральта).\n"
            "Что выписывать: все имена персонажей из этих строк, даже второстепенных; "
            "названия мест, фракций, божеств, особых предметов и существ этой игры.\n"
            "Что не выписывать: обычные слова (например, cleric, sword, camp, battle, gun, goblin), "
            "даже если они встречаются в тексте; записи, которые уже есть в словаре, "
            "кроме исправлений пола и формы (см. ниже).\n"
            "Не выписывай элементы интерфейса игры: кнопки, меню, подсказки управления и системные надписи "
            "(например, Auto Mode, Backlog, Next, Hide Window, Skip, Save, Load, System, Options), "
            "в том числе с буквой кнопки геймпада впереди (A Next, Y Auto Mode) и склеенные при "
            "распознавании (AutoMode, BHide Window).\n"
            "Пол — только для персонажей: (ж) или (м) после перевода в записи словаря. "
            "Ставь его, если пол виден из этих строк (she/her, he/his) или ты точно знаешь "
            "этого персонажа игры; если не уверен — не пиши. В переводах строк пол не пиши никогда.\n"
            "Исправление пола: если у персонажа из словаря пола нет или он указан неверно, "
            "а по этим строкам пол понятен, — выпиши запись ещё раз с тем же переводом и верным полом.\n"
            "Исправление формы: если перевод в записи словаря не в начальной форме (имя или термин "
            f"в другом падеже или числе), выпиши запись ещё раз в начальной форме и допиши в конце «{_FORM_FIX_MARK}», "
            f"например: Geralt → Геральт {_FORM_FIX_MARK}. Меняй только окончание, написание имени не меняй; "
            f"пол, если он есть, пиши перед «{_FORM_FIX_MARK}».\n"
            "Манера речи: после записей словаря для каждого персонажа, который говорит в этих строках, "
            "напиши строку «Речь: <имя как в исходном тексте> — <3–6 слов>», как он говорит именно в этих "
            "строках (например: насмешливо, с прибаутками, на «ты»). Описывай только эти строки; без сюжета и "
            "событий. Сравни с тем, как персонаж говорил раньше: если в этих строках он говорит иначе "
            "(вежливее, грубее, официальнее, мягче), опиши новую манеру. Например, раньше «весело, с "
            "прибаутками», а здесь персонаж в ярости — пиши «зло, отрывисто».\n"
            "Пример записи: Geralt → Геральт (м)\n"
            f"Если записывать нечего, после «{_GLOSSARY_SEPARATOR}» ничего не пиши. "
            "Больше ничего не добавляй.\n\n"
            f"{lines}"
        )

        return [
            {"role": "system", "content": system},
            {"role": "user", "content": "\n\n".join(parts)},
        ]

    def _cleanup_messages(self, game: str, snapshot: List[GlossaryEntry], kind: str) -> List[dict]:
        """Own cleanup text: edits here never reach GigaChat+."""
        if game:
            system = f"Ты помогаешь вести словарь имён и терминов для перевода игры «{game}»."
        else:
            system = "Ты помогаешь вести словарь имён и терминов для перевода игры."
        if kind == _CLEANUP_KIND_INTERFACE:
            instruction = _OPENAI_CLEANUP_INSTRUCTION
        elif kind == _CLEANUP_KIND_COMMON_WORDS:
            instruction = _OPENAI_CLEANUP_COMMON_WORDS_INSTRUCTION
        else:
            raise ValueError(f"unknown cleanup kind: {kind}")
        numbered = "\n".join(
            f"{number}. {entry.term} → {entry.translation}"
            for number, entry in enumerate(snapshot, start=1)
        )
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": f"{instruction}\n\nСловарь:\n{numbered}"},
        ]
