"""
OpenAI+ : OpenAI-compatible translation with the game name and a glossary.

HTTP is faked like in test_openai_translate; the glossary mechanics are
shared with GigaChat+ and checked here through the OpenAI+ method.
"""

import os
import tempfile
import unittest
from unittest.mock import patch

from providers import ProviderManager
from providers import glossary_translate as gl
from providers import openai_plus_translate as op
from providers.base import ProviderType
from providers.glossary_store import GlossaryEntry, GlossaryKey, GlossaryStore
from test_openai_translate import (
    BASE_URL,
    MODEL,
    FakeApi,
    chat_response,
    fake_http,
    run,
)

BG3_ID = "1086940"
OTHER_MODEL = "deepseek-chat"
BG3_KEY = GlossaryKey("openai_plus", BG3_ID, "en", "ru", MODEL)


class _NeverFiringTimer:
    def cancel(self):
        pass


def _never_start_timer(seconds, callback):
    return _NeverFiringTimer()


# A real cleanup timer would fire in the middle of another test and send a
# request through whatever HTTP fake is active then.
_timer_patch = patch.object(gl, "_start_timer", _never_start_timer)


def setUpModule():
    _timer_patch.start()


def tearDownModule():
    _timer_patch.stop()


def provider(store=None):
    p = op.OpenAIPlusTranslateProvider(glossary_store=store)
    p._client.set_settings(BASE_URL, MODEL, "")
    p.set_game("Baldur's Gate 3", BG3_ID)
    return p


def system_prompt(call):
    return call["json"]["messages"][0]["content"]


def user_prompt(call):
    return call["json"]["messages"][1]["content"]


class OpenAIPlusPromptTest(unittest.TestCase):

    def test_identity_and_type(self):
        p = provider()
        self.assertEqual(p.name, "OpenAI+")
        self.assertEqual(p.provider_type, ProviderType.OPENAI_PLUS)
        self.assertTrue(p.is_available("en", "ru"))

    def test_game_name_and_glossary_are_sent(self):
        api = FakeApi([chat_response("1. Тав\n---\nTav → Тав (м)")])
        p = provider()
        with fake_http(api):
            result = run(p.translate_batch(["Tav"], "en", "ru"))

        self.assertEqual(result, ["Тав"])
        self.assertEqual(p.glossary_entries(), [("Tav", "Тав (м)")])
        self.assertIn("«Baldur's Gate 3»", system_prompt(api.calls[0]))

        next_api = FakeApi([chat_response("1. Пока")])
        with fake_http(next_api):
            run(p.translate_batch(["Bye"], "en", "ru"))
        self.assertIn("Tav → Тав (м)", user_prompt(next_api.calls[0]))

    def test_without_game_no_game_line(self):
        api = FakeApi([chat_response("1. Привет")])
        p = op.OpenAIPlusTranslateProvider()
        p._client.set_settings(BASE_URL, MODEL, "")
        with fake_http(api):
            run(p.translate_batch(["Hello"], "en", "ru"))
        self.assertNotIn("Это текст из игры", system_prompt(api.calls[0]))


class OpenAIPlusStoreTest(unittest.TestCase):

    def test_glossary_survives_a_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GlossaryStore(os.path.join(tmp, "glossary.db"))
            try:
                first = provider(store)
                with fake_http(FakeApi([chat_response("1. Тав\n---\nTav → Тав (м)")])):
                    run(first.translate_batch(["Tav"], "en", "ru"))

                restarted = provider(store)
                api = FakeApi([chat_response("1. Пока")])
                with fake_http(api):
                    run(restarted.translate_batch(["Bye"], "en", "ru"))

                self.assertIn("Tav → Тав (м)", user_prompt(api.calls[0]))
                self.assertEqual(
                    [(e.term, e.translation) for e in store.load_entries(BG3_KEY)],
                    [("Tav", "Тав (м)")],
                )
            finally:
                store.close()

    def test_each_model_keeps_its_own_glossary(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GlossaryStore(os.path.join(tmp, "glossary.db"))
            try:
                p = provider(store)
                with fake_http(FakeApi([chat_response("1. Тав\n---\nTav → Тав (м)")])):
                    run(p.translate_batch(["Tav"], "en", "ru"))

                p._client.set_settings(BASE_URL, OTHER_MODEL, "")
                other_api = FakeApi([chat_response("1. Пока")])
                with fake_http(other_api):
                    run(p.translate_batch(["Bye"], "en", "ru"))
                self.assertNotIn("Tav →", user_prompt(other_api.calls[0]))

                other_key = GlossaryKey("openai_plus", BG3_ID, "en", "ru", OTHER_MODEL)
                self.assertEqual(store.load_entries(other_key), [])
                self.assertEqual(
                    [(e.term, e.translation) for e in store.load_entries(BG3_KEY)],
                    [("Tav", "Тав (м)")],
                )

                p._client.set_settings(BASE_URL, MODEL, "")
                back_api = FakeApi([chat_response("1. Снова")])
                with fake_http(back_api):
                    run(p.translate_batch(["Bye"], "en", "ru"))
                self.assertIn("Tav → Тав (м)", user_prompt(back_api.calls[0]))
            finally:
                store.close()


class OpenAIPlusCleanupPromptTest(unittest.TestCase):

    def test_own_cleanup_text_does_not_depend_on_gigachat(self):
        entry = GlossaryEntry("tav", "Tav", "Тав (м)", 1)
        with patch.object(op, "_OPENAI_CLEANUP_INSTRUCTION", "OPENAI-MARKER"):
            messages = provider()._cleanup_messages("Game", [entry], "interface")
        self.assertIn("OPENAI-MARKER", messages[1]["content"])

        with patch.object(gl, "_CLEANUP_INSTRUCTION", "GIGACHAT-MARKER"):
            messages = provider()._cleanup_messages("Game", [entry], "interface")
        self.assertNotIn("GIGACHAT-MARKER", messages[1]["content"])


class OpenAIPlusManagerTest(unittest.TestCase):

    def manager(self):
        m = ProviderManager()
        m.configure(ocr_provider="rapidocr", translation_provider="openai_plus")
        m.set_openai_settings(BASE_URL, MODEL, "")
        return m

    def test_preference_selects_openai_plus(self):
        m = self.manager()
        self.assertIsInstance(m.get_translation_provider(), op.OpenAIPlusTranslateProvider)

    def test_game_set_before_provider_exists_reaches_it(self):
        m = self.manager()
        m.set_current_game("Disco Elysium", "632470")
        api = FakeApi([chat_response("1. Привет\n---")])
        with fake_http(api):
            run(m.translate_text(["Hello"], "en", "ru"))
        self.assertIn("«Disco Elysium»", system_prompt(api.calls[0]))

    def test_both_openai_methods_share_one_client(self):
        m = self.manager()
        direct = m.get_translation_provider(ProviderType.OPENAI_COMPATIBLE)
        plus = m.get_translation_provider(ProviderType.OPENAI_PLUS)
        self.assertIs(direct._client, plus._client)

        m.set_openai_settings("", "", "")
        self.assertFalse(direct.is_available("en", "ru"))
        self.assertFalse(plus.is_available("en", "ru"))

    def test_glossary_rpc_uses_the_named_method(self):
        m = self.manager()
        m.set_current_game("Baldur's Gate 3", BG3_ID)
        api = FakeApi([chat_response("1. Тав\n---\nTav → Тав (м)")])
        with fake_http(api):
            run(m.translate_text(["Tav"], "en", "ru"))

        self.assertEqual(
            [e.term for e in m.get_glossary(BG3_ID, "en", "ru", "openai_plus")],
            ["Tav"],
        )
        self.assertEqual(m.get_glossary(BG3_ID, "en", "ru", "gigachat_plus"), [])
        self.assertEqual(
            m.get_glossary_capacity("openai_plus"),
            (gl._MAX_GLOSSARY_ENTRIES, 40),
        )
        self.assertTrue(m.delete_glossary_entry(BG3_ID, "en", "ru", "tav", "openai_plus"))
        self.assertEqual(m.get_glossary(BG3_ID, "en", "ru", "openai_plus"), [])


if __name__ == "__main__":
    unittest.main()
