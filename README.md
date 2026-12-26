<p align="center">
  <img src="assets/readme-logo.jpg" alt="Decky Translator RU" />
</p>

<p align="center">
  <img src="https://img.shields.io/github/v/release/konst2/Decky-Translator-RU" alt="Version" />
  <img src="https://img.shields.io/github/license/konst2/Decky-Translator-RU?color=green" alt="License" />
  <img src="https://img.shields.io/github/actions/workflow/status/konst2/Decky-Translator-RU/build.yml" alt="Build Status" />
</p>

<p align="center">
  <b>Перевод игр на Steam Deck на русский — прямо поверх экрана.</b><br>
  Работает из России. Есть бесплатные методы: без ключа и даже без интернета.
</p>

<p align="center">
  <img src="assets/screens/readme-01-hero.jpg" alt="Перевод поверх игры" width="800" />
</p>

<p align="center">
  <a href="https://github.com/konst2/Decky-Translator-RU/releases/latest/download/DeckyTranslatorRu.zip"><b>Скачать</b></a> ·
  <a href="#установка">Как установить</a> ·
  <a href="#чем-отличается-от-оригинала">Чем отличается от оригинала</a>
</p>

Зажмите **L4** — плагин сделает снимок экрана, распознает текст, переведёт его и положит перевод поверх оригинала. Зажмите ещё раз — перевод исчезнет.

Это доработанная версия плагина [Decky Translator](https://github.com/cat-in-a-box/Decky-Translator): с методами перевода, которые работают из России, переводом с помощью ИИ и интерфейсом на русском.

---

## Что умеет

### Помнит имена и манеру речи персонажей
Методы **GigaChat+** и **OpenAI+** переводят с помощью ИИ и знают, в какую игру вы играете. По ходу игры они ведут словарь: имена, пол персонажей, игровые термины. Поэтому одно и то же имя не звучит на каждом экране по-новому. Грубый воин и в переводе говорит грубо, а «ты» и «вы» выбираются по отношениям персонажей. Словарь можно открыть и поправить прямо во время игры.

[Как это работает](documentation/ai-translation-with-context.md)

<p align="center">
  <img src="assets/screens/readme-02-glossary-window.jpg" alt="Словарь игры" width="800" />
</p>
<p align="center">
  <img src="assets/screens/readme-03-glossary-in-dialog.jpg" alt="Перевод с именем из словаря" width="800" />
</p>

### Работает из России
Яндекс, GigaChat, MyMemory и любые сервисы с API как у OpenAI (DeepSeek, OpenRouter, Ollama на своём ПК). По умолчанию выбран MyMemory: ни ключа, ни обхода блокировок не нужно — поставили и переводите. Методы, которые из России могут не работать, помечены в списке.

<p align="center">
  <img src="assets/screens/readme-07-method-labels.jpg" alt="Список методов перевода с пометками" width="400" />
</p>

### Текст ложится ровно на место оригинала
Строки одного окна диалога склеиваются в одну реплику, а слово с переносом через дефис — в одно слово. Переводчик видит фразу целиком, и перевод получается связным. Размер шрифта подбирается под место, слова не рвутся посередине.

<p align="center">
  <img src="assets/screens/readme-04-long-line.jpg" alt="Перевод длинной реплики" width="800" />
</p>

### Видно, куда уходят данные
У каждого метода есть метка: всё остаётся на Деке, в интернет уходит только текст или весь снимок экрана.

<p align="center">
  <img src="assets/screens/readme-08-early-warning.jpg" alt="Карточка метода с меткой «В облако уходит текст»" width="400" />
</p>

### Сразу скажет, если что-то не так
Не скачана модель, нет ключа, метод не умеет выбранные языки — плагин скажет об этом сразу, до снимка экрана и паузы игры. Не будет такого, что нажали — и ничего не произошло.

### Можно без интернета
Распознавание текста (Chrome Screen AI) и перевод (Opus-MT или NLLB-200) работают прямо на Деке. Интернет нужен только один раз — скачать модели. Opus-MT переводит с английского на русский и весит всего 82 МБ.

### Ключ можно ввести с телефона
Набирать длинный ключ экранной клавиатурой — мучение. Наведите камеру телефона на QR-код и вставьте ключ на открывшейся странице. Он сразу появится на Деке.

[Подробнее и про безопасность](documentation/key-from-phone.md)

<p align="center">
  <img src="assets/screens/readme-05-key-qr-deck.jpg" alt="QR-код на Steam Deck" width="800" />
</p>
<p align="center">
  <img src="assets/screens/readme-06-key-qr-phone.jpg" alt="Страница ввода ключа на телефоне" width="288" />
</p>

---

## Установка

Нужны Steam Deck (LCD или OLED) и [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader). На других портативных устройствах с Linux плагин работает экспериментально.

В магазине Decky плагина пока нет, ставится вручную:

1. [Скачайте](https://github.com/konst2/Decky-Translator-RU/releases/latest/download/DeckyTranslatorRu.zip) архив `DeckyTranslatorRu.zip` (все версии — на странице [Releases](https://github.com/konst2/Decky-Translator-RU/releases)).
2. Положите его в любую папку на Steam Deck.
3. Откройте меню Decky → **Настройки** <picture><source media="(prefers-color-scheme: dark)" srcset="assets/icons/light/gear.svg"><img height="16" alt="Settings" src="assets/icons/dark/gear.svg"></picture> → вкладка **Общее** (General) → включите **Режим разработчика** (Developer Mode).
4. Вкладка **Разработчик** (Developer) → **Установить плагин из ZIP файла** (Install Plugin from ZIP File) → **Обзор** → выберите архив.

<p align="center">
  <img src="assets/screens/readme-09-install-from-zip.jpg" alt="Установка плагина из ZIP файла в настройках Decky" width="800" />
</p>

## Как пользоваться

- **Быстро:** зажмите **L4** в игре — появится перевод. Зажмите ещё раз — он исчезнет. Кнопку можно сменить на вкладке «Управление».
- **Из меню:** откройте плагин в меню Decky и нажмите «Перевести». Убрать перевод — «Закрыть оверлей».

## Какой метод выбрать

Плагин делает две вещи: распознаёт текст на снимке экрана и переводит его. Для каждой можно выбрать свой метод. Вот готовые наборы:

| Что нужно | Распознавание | Перевод |
|---|---|---|
| Начать сразу, без ключей | Chrome Screen AI | MyMemory (до 5 000 символов в день) |
| Лучшее качество бесплатно | Chrome Screen AI | GigaChat+ ([нужен ключ](documentation/api-keys.md#gigachat)) |
| Без интернета | Chrome Screen AI | Opus-MT (только с английского) или NLLB-200 |

Chrome Screen AI при первом запуске один раз скачивает модель — около 120 МБ.

## Все методы

**Распознавание текста**

| Метод | Из России | Где работает | Что нужно |
|---|---|---|---|
| **Chrome Screen AI** ★ | ✅ | На Деке | Один раз скачать ~120 МБ |
| **Gemini Vision** | ⚠️ | В интернете | [Ключ](documentation/api-keys.md#gemini). Сразу и распознаёт, и переводит |
| **Google Cloud Vision** | ⚠️ | В интернете | [Ключ](documentation/api-keys.md#google-cloud) |
| **OCR.space** | ⚠️ | В интернете | Ничего |

**Перевод**

| Метод | Из России | Где работает | Что нужно |
|---|---|---|---|
| **Opus-MT** | ✅ | На Деке | Один раз скачать ~82 МБ. Только с английского на русский |
| **NLLB-200** | ✅ | На Деке | Один раз скачать ~1,4 ГБ. Любые языки |
| **MyMemory** | ✅ | В интернете | Ничего. До 5 000 символов в день, с email в настройках — до 50 000 |
| **GigaChat** | ✅ бесплатно | В интернете | [Ключ Сбера](documentation/api-keys.md#gigachat) |
| **GigaChat+** | ✅ бесплатно | В интернете | Тот же ключ. Перевод со словарём игры |
| **Яндекс** | ✅ платно | В интернете | [Ключ и folder_id](documentation/api-keys.md#yandex) |
| **OpenAI-совместимый** | ⚠️ по сервису | В интернете или на своём ПК | [Адрес, модель, иногда ключ](documentation/api-keys.md#openai) |
| **OpenAI+** | ⚠️ по сервису | В интернете или на своём ПК | То же. Перевод со словарём игры |
| **Google Translate** | ⚠️ | В интернете | Ничего |
| **Google Cloud Translation** | ⚠️ | В интернете | [Ключ](documentation/api-keys.md#google-cloud) |

✅ — работает из России, ⚠️ — может не работать без обхода блокировок.

GigaChat бесплатен для физлиц: 365 млн токенов на 12 месяцев. «OpenAI-совместимый» — это не сам OpenAI (он из России недоступен), а любой сервис с таким же API: DeepSeek, OpenRouter, Groq, Yandex AI Studio или Ollama и LM Studio на своём компьютере.

Как получить ключи: [Яндекс](documentation/api-keys.md#yandex) · [GigaChat](documentation/api-keys.md#gigachat) · [OpenAI-совместимый](documentation/api-keys.md#openai) · [Gemini](documentation/api-keys.md#gemini) · [Google Cloud](documentation/api-keys.md#google-cloud). Ключ удобнее всего [вводить с телефона](documentation/key-from-phone.md).

## Если что-то не работает

- **Чёрный экран вместо снимка.** Вызовите перевод ещё раз. Не помогло — перезагрузите Steam Deck.
- **Перевод слишком мелкий.** Увеличьте «Масштаб шрифта» в настройках плагина.
- **«Неверный API-ключ».** Проверьте, что ключ вставлен целиком и без лишних пробелов.
- **GigaChat перевёл не всё — часть фраз осталась на английском.** Модель отказалась переводить их по правилам модерации Сбера (насилие, политика и т. п.). Если таких фраз много, выберите другой метод.
- **Плохо распознаёт или не переводит.** Попробуйте другое сочетание методов распознавания и перевода.

[Все проблемы и решения](documentation/troubleshooting.md) — в том числе отдельно про GigaChat+, OpenAI-совместимый и OpenAI+.

---

## Чем отличается от оригинала

- Методы перевода, которые работают из России: Яндекс, GigaChat, GigaChat+, MyMemory, OpenAI-совместимый, OpenAI+.
- Перевод со словарём игры (GigaChat+ и OpenAI+). У каждой модели OpenAI+ свой словарь: переключились на другую — у неё свои имена, вернулись — прежний словарь на месте.
- Проверка до перевода: плагин заранее говорит, чего не хватает.
- Перевод точнее ложится на экран: снимок совпадает с экраном до пикселя, строки диалога склеиваются в реплику. Окна и клавиатура Steam больше не прячутся под переводом.
- Лёгкий офлайн-перевод Opus-MT: 82 МБ — в 17 раз меньше NLLB-200.
- Установка в 7 раз легче: плагин докачивает около 26 МБ вместо 190, а на Деке занимает около 150 МБ вместо 540.
- Ввод ключей, адресов и названий моделей с телефона.
- Метки, куда уходят данные.
- Исправлены ошибки: горячая клавиша не теряет нажатия, модель на 1,4 ГБ не удаляется без подтверждения, низ вкладок не прячется под панелью SteamOS и другие.
- Интерфейс полностью на русском.

## Сторонние компоненты

Тяжёлые модели не входят в архив плагина: они скачиваются, только когда вы их выберете.

- **Chrome Screen AI:** [chromium/third_party/screen-ai](https://source.chromium.org/chromium/chromium/src/+/main:services/screen_ai/) (BSD-3-Clause)
- **NLLB-200:** [JustFrederik/nllb-200-distilled-1.3B-ct2-int8](https://huggingface.co/JustFrederik/nllb-200-distilled-1.3B-ct2-int8) (CC-BY-NC 4.0, Meta — только некоммерческое использование)
- **Opus-MT en→ru:** конвертация в CTranslate2 [manancode/opus-mt-en-ru-ctranslate2-android](https://huggingface.co/manancode/opus-mt-en-ru-ctranslate2-android) исходной модели [Helsinki-NLP/opus-mt-en-ru](https://huggingface.co/Helsinki-NLP/opus-mt-en-ru) (CC BY 4.0). Версия закреплена, каждый файл проверяется по SHA-256.
- **Python-пакеты (PyPI):** Pillow (MIT-CMU), requests (Apache 2.0), urllib3 (MIT), ctranslate2 (MIT), sentencepiece (Apache 2.0), protobuf (BSD-3-Clause). Подробнее о лицензиях — в [THIRD_PARTY_LICENSES](THIRD_PARTY_LICENSES).
- **Python Runtime:** портативный Python 3.13 из [astral-sh/python-build-standalone](https://github.com/astral-sh/python-build-standalone) (PSF-2.0)
- **Веб-шрифты:** загружаются с CDN (Google Fonts, OpenDyslexic) по лицензии SIL Open Font License (OFL).

## Поддержка и благодарности

Этот плагин — форк и развитие отличной работы оригинального автора. Если вам нравится проект, поддержите оригинального разработчика:

<a href="https://ko-fi.com/cat-in-a-box" target="_blank">
  <img src="https://ko-fi.com/img/githubbutton_sm.svg" alt="Support Original Author on Ko-fi" />
</a>

**Особая благодарность** [cat-in-a-box](https://github.com/cat-in-a-box) — создателю оригинального *Decky Translator*, который стал основой этой версии.
