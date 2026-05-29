## Актуальные open-source / open-weight TTS для локального запуска — май 2026

Сейчас я бы не начинал с XTTS, Bark или F5-TTS: они всё ещё используются, но передний край локального TTS уже сместился к **Qwen3-TTS, MOSS-TTS, OmniVoice, Supertonic 3, Chatterbox, CosyVoice 3** и **Fish Audio S2 Pro**.

### Главный список

| Модель                | Что умеет                                                                             |              Языки, важные для тебя |                                  Размер / локальный запуск | Лицензия                        | Итог                                                     |
| --------------------- | ------------------------------------------------------------------------------------- | ----------------------------------: | ---------------------------------------------------------: | ------------------------------- | -------------------------------------------------------- |
| **Qwen3-TTS**         | Клонирование голоса по 3 сек., voice design по описанию, streaming, управление стилем |                  **RU, PT** + ещё 8 |                                 0.6B / 1.7B; GPU желателен | **Apache 2.0**                  | Лучший универсальный выбор сейчас                        |
| **MOSS-TTS v1.5**     | Voice cloning, длинная речь, управление паузами, длительностью и произношением        |                 **RU, PT** + ещё 29 | Flagship 8B; есть `llama.cpp`, MLX и квантованные варианты | **Apache 2.0**                  | Самый свежий тяжёлый кандидат для высокого качества      |
| **OmniVoice**         | Zero-shot cloning, voice design, эмоции, произношение, огромная мультиязычность       | 600+ языков, включая ожидаемо RU/PT |       Локально через PyTorch; поддерживается Apple Silicon | **Apache 2.0**                  | Очень интересен для мультиязычности, но совсем новый     |
| **Supertonic 3**      | Быстрый обычный TTS, expression tags, локальный HTTP/OpenAI-compatible server         |                 **RU, PT** + ещё 29 |                 **99M**, ONNX, CPU/browser/mobile, без GPU | Код MIT, модель **OpenRAIL-M**  | Лучший лёгкий вариант без тяжёлого железа                |
| **MOSS-TTS-Nano**     | Streaming, voice cloning, длинный текст                                               |                 **RU, PT** + ещё 18 |                   **100M**, ONNX, CPU; работает на 4 ядрах | **Apache 2.0**                  | Лучший компактный вариант с клонированием                |
| **Chatterbox**        | Zero-shot cloning; Turbo поддерживает звуки вроде `[laugh]`, `[cough]`                |             Multilingual: 23+ языка |                             350M Turbo / 500M Multilingual | **MIT**                         | Практичный средний вариант, проще тяжёлых флагманов      |
| **Fun-CosyVoice 3.0** | Zero-shot cloning, bi-streaming, произношение, production-oriented TTS                |       **RU есть, PT нет**; 9 языков |                                                       0.5B | **Apache 2.0**                  | Сильный кандидат для русского и низкой задержки          |
| **Fish Audio S2 Pro** | Очень выразительная речь, inline-эмоции, диалоги, multi-speaker                       |                          80+ языков |                                         4B, тяжёлая модель | **Fish Audio Research License** | Технически один из лидеров, но не permissive open-source |

---

## 1. Qwen3-TTS — основной кандидат для проверки первым

**Qwen3-TTS** выпущен 22 января 2026 года. Семейство включает модели **0.6B** и **1.7B**; Base-модели умеют клонировать голос по трёхсекундному референсу, а 1.7B VoiceDesign создаёт голос по текстовому описанию. Поддерживаются китайский, английский, японский, корейский, немецкий, французский, **русский**, **португальский**, испанский и итальянский. Официальная лицензия — **Apache 2.0**. ([GitHub][1]) ([GitHub][1]) ([GitHub][1])

Почему интересен:

* полноценное клонирование голоса;
* создание нового голоса текстовым описанием;
* русский и португальский официально поддерживаются;
* streaming-генерация; разработчики заявляют задержку первого аудио до **97 мс** в подходящей конфигурации;
* permissive-лицензия, без проблемы non-commercial использования. ([GitHub][1]) ([GitHub][1])

**Практический выбор:**
`Qwen3-TTS-12Hz-0.6B-Base` — для более лёгкого локального клонирования;
`Qwen3-TTS-12Hz-1.7B-Base` — для максимального качества клонирования;
`Qwen3-TTS-12Hz-1.7B-VoiceDesign` — для генерации персонажных голосов.

---

## 2. MOSS-TTS v1.5 — самый свежий тяжёлый flagship

**MOSS-TTS v1.5** вышел **26 мая 2026 года**. Это очень свежая модельная семья с фокусом на высокое качество, стабильное клонирование, длинную речь, multi-speaker сценарии и точный контроль пауз, длительности и произношения. Версия v1.5 официально поддерживает **31 язык**, включая **русский** и **португальский**. Лицензия — **Apache 2.0**. ([GitHub][2]) ([GitHub][2])

Важная деталь для локального запуска: основной MOSS-TTS — это тяжёлая модель класса **8B**, но команда выпустила поддержку **MLX**, `llama.cpp`, GGUF и ONNX-аудиодекодера; по данным репозитория, квантованный 8B-вариант теперь помещается на GPU с 8 GB VRAM. ([GitHub][2])

**Когда выбирать:** озвучка длинных текстов, книг, роликов, дубляж, клонирование голоса с контролем пауз и произношения.

---

## 3. OmniVoice — самая широкая мультиязычность

**OmniVoice** появился весной 2026 года и заявляет поддержку **600+ языков**, zero-shot voice cloning, voice design, управление возрастом/акцентом/шёпотом и корректировку произношения через фонемы. Репозиторий опубликован под **Apache 2.0**; официальная инструкция включает запуск на NVIDIA и **Apple Silicon**. ([GitHub][3]) ([GitHub][3])

Разработчики указывают скорость до **RTF 0.025**, то есть примерно в 40 раз быстрее реального времени в их тестовой конфигурации. ([GitHub][3])

**Оговорка:** модель очень новая. Она выглядит крайне перспективно для русского, португальского и редких языков, но ещё не настолько проверена практикой, как Qwen3-TTS или Chatterbox.

---

## 4. Supertonic 3 — лучший лёгкий TTS для CPU

**Supertonic 3** вышел в мае 2026 года. Это **99M-параметровая** модель, рассчитанная на локальный запуск через **ONNX Runtime** без GPU: desktop, браузер, мобильные устройства и edge hardware. Она поддерживает **31 язык**, в том числе **русский** и **португальский**, выдаёт 44.1 kHz audio и понимает expression tags вроде `<laugh>`, `<breath>`, `<sigh>`. ([GitHub][4]) ([GitHub][4])

Но есть важная лицензионная тонкость: код репозитория — **MIT**, а сама модель выпущена под **OpenRAIL-M**, то есть это не столь свободный вариант, как Apache 2.0. ([GitHub][4])

**Когда выбирать:** локальная озвучка интерфейса, чтение статей, ассистент, браузерный TTS, быстрый сервер без мощной видеокарты.

---

## 5. MOSS-TTS-Nano — лёгкая модель с клонированием голоса

Если нужен компактный локальный TTS, но **с клонированием голоса**, то интереснее Supertonic выглядит **MOSS-TTS-Nano**:

* 100M параметров;
* voice cloning;
* streaming;
* **20 языков**, включая русский и португальский;
* ONNX-версия без PyTorch;
* запуск на CPU;
* лицензия **Apache 2.0**. ([GitHub][5])

Команда отдельно сообщает, что ONNX-версия работает на одном CPU-ядре на MacBook Air M4 и сохраняет полный voice-cloning workflow. Это заявление разработчиков, а не независимый тест, но направление очень практичное. ([GitHub][5])

---

## 6. Chatterbox — удобный баланс между качеством и сложностью

У **Chatterbox** сейчас три модели:

| Вариант                 | Размер | Назначение                                             |
| ----------------------- | -----: | ------------------------------------------------------ |
| Chatterbox-Turbo        |   350M | низкая задержка, английский, теги `[laugh]`, `[cough]` |
| Chatterbox-Multilingual |   500M | 23+ языка, zero-shot cloning                           |
| Chatterbox original     |   500M | английский, CFG/exaggeration tuning                    |

Весь проект опубликован под **MIT**. Multilingual-вариант ориентирован на voice cloning и глобальные языковые сценарии, а Turbo — на голосовых агентов и быструю озвучку. ([GitHub][6])

**Когда выбирать:** нужен относительно простой локальный voice cloning без тяжёлой инфраструктуры флагманских моделей.

---

## 7. Fun-CosyVoice 3.0 — хорош для русского, но не для португальского

**Fun-CosyVoice 3.0** — модель Alibaba/Tongyi Speech Lab, выпущенная в конце 2025 года. Она поддерживает zero-shot cross-lingual voice cloning, текстовый и аудиостриминг, контроль произношения и задержку до **150 мс** по данным авторов. Поддерживаются 9 языков, включая **русский**, но **португальского в официальном списке нет**. Лицензия репозитория — **Apache 2.0**. ([GitHub][7]) ([GitHub][7])

**Когда выбирать:** русский TTS, streaming и сценарии, где важна контролируемость произношения.

---

## Модели, которые стоит знать, но не ставить первыми

| Модель                    | Почему интересна                                                            | Почему не первая рекомендация                                                                                                |
| ------------------------- | --------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| **Fish Audio S2 Pro**     | 4B, 80+ языков, очень сильная выразительность, эмоции и multi-speaker       | Весы и код под собственной **Fish Audio Research License**, не Apache/MIT. ([GitHub][8])                                     |
| **Higgs Audio V2 / V2.5** | Диалоги, эмоции, музыка/голос, V2.5 заявлен как более компактный 1B вариант | Официальные инструкции для V2 рекомендуют GPU с 24 GB памяти; это уже не самый удобный локальный старт. ([GitHub][9])        |
| **Dia2**                  | Streaming conversational TTS, Apache 2.0                                    | Официально только английский и до 2 минут генерации. ([GitHub][10])                                                          |
| **IndexTTS2**             | Сильный эмоциональный TTS и управление длительностью                        | Основной фокус — китайский/английский; для коммерческого использования авторы просят связываться отдельно. ([GitHub][11])    |
| **VibeVoice**             | Интересен для long-form диалогов и realtime                                 | Microsoft удаляла основной TTS-код из репозитория; доступным и актуальным остаётся realtime-вариант 0.5B. ([GitHub][12])     |
| **Voxtral 4B TTS**        | Новый TTS от Mistral, 9 языков, streaming                                   | Модель имеет лицензию **CC BY-NC 4.0**, русского нет; это open weights с non-commercial ограничением. ([huggingface.co][13]) |

---

## Мой прямой рейтинг для локального использования

### Нужны русский и португальский, клонирование голоса и хорошее качество

1. **Qwen3-TTS 1.7B Base** — первый тест.
2. **MOSS-TTS v1.5** — сравнить на длинной речи и естественности.
3. **OmniVoice** — проверить как самый новый мультиязычный вариант.
4. **Chatterbox Multilingual** — более лёгкая альтернатива.

### Нужен быстрый локальный TTS без тяжёлого GPU

1. **Supertonic 3** — обычная озвучка, самый удобный CPU-вариант.
2. **MOSS-TTS-Nano** — если нужно клонирование голоса.
3. **Kokoro-82M** — всё ещё хороший компактный вариант, но официально не поддерживает русский; есть португальский Brazilian Portuguese. ([GitHub][14])

### Нужна максимально выразительная речь / персонажи / аудиопостановки

1. **MOSS-TTS v1.5**
2. **Fish Audio S2 Pro**, если устраивает research-лицензия.
3. **Higgs Audio V2.5**
4. **Qwen3-TTS VoiceDesign**

## Итог

Для нормального современного локального TTS-стека в 2026 году я бы проверял в таком порядке:

**Qwen3-TTS → MOSS-TTS v1.5 → OmniVoice → Supertonic 3 / MOSS-TTS-Nano.**

Это перекрывает четыре основные задачи: качественная озвучка, клонирование голоса, русский/португальский и быстрый полностью локальный запуск.

[1]: https://github.com/QwenLM/Qwen3-TTS "GitHub - QwenLM/Qwen3-TTS: Qwen3-TTS is an open-source series of TTS models developed by the Qwen team at Alibaba Cloud, supporting stable, expressive, and streaming speech generation, free-form voice design, and vivid voice cloning. · GitHub"
[2]: https://github.com/OpenMOSS/MOSS-TTS "GitHub - OpenMOSS/MOSS-TTS: MOSS‑TTS Family is an open‑source speech and sound generation model family from MOSI.AI and the OpenMOSS team. It is designed for high‑fidelity, high‑expressiveness, and complex real‑world scenarios, covering stable long‑form speech, multi‑speaker dialogue, voice/character design, environmental sound effects, and real‑time streaming TTS. · GitHub"
[3]: https://github.com/k2-fsa/OmniVoice "GitHub - k2-fsa/OmniVoice: High-Quality Voice Cloning TTS for 600+ Languages · GitHub"
[4]: https://github.com/supertone-inc/supertonic "GitHub - supertone-inc/supertonic: Lightning-Fast, On-Device, Multilingual TTS — running natively via ONNX. · GitHub"
[5]: https://github.com/OpenMOSS/MOSS-TTS-Nano "GitHub - OpenMOSS/MOSS-TTS-Nano: MOSS-TTS-Nano is an open-source multilingual tiny speech generation model from MOSI.AI and the OpenMOSS team. With only 0.1B parameters, it is designed for realtime speech generation, can run directly on CPU without a GPU, and keeps the deployment stack simple enough for local demos, web serving, and lightweight product integration. · GitHub"
[6]: https://github.com/resemble-ai/chatterbox "GitHub - resemble-ai/chatterbox: SoTA open-source TTS · GitHub"
[7]: https://github.com/FunAudioLLM/CosyVoice "GitHub - FunAudioLLM/CosyVoice: Multi-lingual large voice generation model, providing inference, training and deployment full-stack ability. · GitHub"
[8]: https://github.com/fishaudio/fish-speech "GitHub - fishaudio/fish-speech: SOTA Open Source TTS · GitHub"
[9]: https://github.com/boson-ai/higgs-audio "GitHub - boson-ai/higgs-audio: Text-audio foundation model from Boson AI · GitHub"
[10]: https://github.com/nari-labs/dia2 "GitHub - nari-labs/dia2: TTS model capable of streaming conversational audio in realtime. · GitHub"
[11]: https://github.com/index-tts/index-tts "GitHub - index-tts/index-tts: An Industrial-Level Controllable and Efficient Zero-Shot Text-To-Speech System · GitHub"
[12]: https://github.com/microsoft/VibeVoice "GitHub - microsoft/VibeVoice: Open-Source Frontier Voice AI · GitHub"
[13]: https://huggingface.co/mistralai/Voxtral-4B-TTS-2603 "mistralai/Voxtral-4B-TTS-2603 · Hugging Face"
[14]: https://github.com/hexgrad/kokoro "GitHub - hexgrad/kokoro: https://hf.co/hexgrad/Kokoro-82M · GitHub"
