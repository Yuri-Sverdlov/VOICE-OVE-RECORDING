# Озвучивание текста — локальный TTS на русском

Локальный синтез речи для художественных текстов на русском языке.
Работает с **Silero TTS** (быстро, 5 готовых голосов) и **XTTS-v2 / Coqui** (качественнее, клонирование голоса по референсу).

## Идея проекта

1. **Аудиция через Silero** — генерируем тестовый отрывок всеми 5 русскими голосами Silero. Слушаем, выбираем лучший.
2. **Решение по качеству:**
   - Если голос Silero подходит — финальную озвучку делаем им же.
   - Если хочется живее — берём этот WAV (или другой образец) как референс и крутим XTTS-v2 с клонированием голоса.

## Структура

```
Озвучивание текста./
├── README.md
├── requirements.txt        # лёгкие зависимости (без PyTorch/TTS)
├── .gitignore
├── text/                   # сюда кладём .txt с рассказом (UTF-8)
│   └── sample_story.txt
├── samples/                # WAV-референсы для XTTS (6+ сек, моно, чисто)
├── output/
│   ├── audition/           # результаты Silero-аудиции
│   └── final/              # финальные озвучки
└── scripts/
    ├── check_env.py        # проверка Python/CUDA/ffmpeg
    ├── silero_audition.py  # 5 голосов Silero на одном отрывке
    └── xtts_generate.py    # клонирование голоса по референсу
```

## Установка (Windows, PowerShell)

> Требования: Windows 10/11, NVIDIA GPU с актуальным драйвером, 5+ ГБ свободного места.

### 1. Python 3.10 или 3.11

XTTS-v2 (Coqui) пока не дружит с Python 3.12+. Если у тебя стоит 3.12 — поставь рядом 3.10/3.11 с [python.org](https://www.python.org/downloads/) или через `winget install Python.Python.3.11`.

Проверка:

```powershell
py -3.11 --version
```

### 2. ffmpeg

```powershell
winget install Gyan.FFmpeg
```

После установки **перезапусти PowerShell**, чтобы PATH обновился. Проверка: `ffmpeg -version`.

### 3. Виртуальное окружение

В папке проекта:

```powershell
cd "G:\AI\_MY_PROGRAMMING_3\VOICE-OVE-RECORDING\Озвучивание текста."
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

Если PowerShell ругается на скрипты — один раз выполни:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### 4. PyTorch с CUDA

Сначала узнай свою версию CUDA:

```powershell
nvidia-smi
```

В правом верхнем углу будет `CUDA Version: XX.X`. Это **максимальная** версия, которую поддерживает драйвер — можно ставить любую PyTorch-сборку, которая ≤ этой версии.

Открой [pytorch.org](https://pytorch.org/get-started/locally/), выбери: Stable / Windows / Pip / Python / CUDA-нужная-версия, и скопируй команду. Обычно это что-то вроде:

```powershell
# Пример для CUDA 12.1
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
```

Проверь:

```powershell
python scripts/check_env.py
```

Должны быть три `OK`: PyTorch, CUDA, GPU. ffmpeg тоже OK.

### 5. Лёгкие зависимости

```powershell
pip install -r requirements.txt
```

### 6. Coqui TTS (для XTTS-v2)

Это отдельный шаг — Coqui тянет много зависимостей, можно сначала проверить Silero без него.

```powershell
pip install coqui-tts
```

> Если pip ругается на конфликты с уже установленным `torch` — ставь Coqui **после** PyTorch и не давай ему переустанавливать torch (`--no-deps` и доустановка остального). На практике обычно проходит чисто.

## Использование

### Аудиция Silero

```powershell
python scripts/silero_audition.py
```

Скрипт скачает Silero (~50 МБ при первом запуске) и сложит 5 файлов в `output/audition/`:

```
01_aidar.wav     # м
02_eugene.wav    # м
03_baya.wav      # ж
04_kseniya.wav   # ж
05_xenia.wav     # ж
```

Прослушай, выбери лучший.

### Вариант A: остаёмся на Silero

Голос подходит — этим же скриптом озвучиваем полный текст одним голосом:

```powershell
python scripts/silero_audition.py --text text/my_story.txt --voices xenia
```

(Для длинных рассказов потом добавим разбиение и склейку — сейчас Silero отлично жуёт ~1000 символов за раз; на больший объём напишу отдельный скрипт по запросу.)

### Вариант B: переходим на XTTS-v2

Лучший Silero-WAV (или любой свой чистый референс 6+ сек) кладёшь в `samples/`:

```powershell
python scripts/xtts_generate.py `
    --text text/my_story.txt `
    --speaker samples/best_voice.wav `
    --out output/final/my_story.wav
```

Первый запуск качает модель XTTS-v2 (~2 ГБ).

## Лицензии

- **Silero TTS:** свободная для некоммерческого использования (см. [snakers4/silero-models](https://github.com/snakers4/silero-models)).
- **XTTS-v2:** [Coqui Public Model License (CPML)](https://coqui.ai/cpml) — некоммерческое. Скрипт автоматически выставляет `COQUI_TOS_AGREED=1`. Если будешь использовать коммерчески — читай лицензию.

## Проблемы

- **CUDA out of memory** — закрой другие приложения, использующие GPU; уменьши `--max-chars` в `xtts_generate.py`.
- **Silero застревает на «random»** — `--voices` принимает только из списка `aidar eugene baya kseniya xenia`.
- **«Cannot find ffmpeg»** — поставил, но не перезапустил терминал. Перезапусти PowerShell.
- **Coqui ругается на лицензию интерактивно** — переменная окружения уже выставлена, но если попадёшь в редкий случай, добавь до запуска: `$env:COQUI_TOS_AGREED = "1"`.
