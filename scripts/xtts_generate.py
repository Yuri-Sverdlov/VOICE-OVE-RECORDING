"""Генерация озвучки длинного текста через XTTS-v2 (Coqui).

Что делает:
1. Читает текст из --text (UTF-8).
2. Разбивает его на предложения с razdel (специально для русского).
3. Сшивает короткие предложения в чанки (XTTS-v2 ограничен ~250–400 символов
   за один вызов — для длинных текстов нужны куски).
4. Каждый чанк синтезирует, имитируя голос из --speaker (WAV-файл, 6+ секунд,
   моно, чистый, без музыки/шума).
5. Конкатенирует все куски в один WAV.

Аналогия: XTTS — это профессиональный пародист в студии. Вы даёте ему образец
голоса (--speaker), и он озвучивает любой текст похожим голосом.

Запуск (после выбора голоса/референса):
    python scripts/xtts_generate.py \
        --text text/sample_story.txt \
        --speaker samples/best_voice.wav \
        --out output/final/story.wav

ВАЖНО: первый запуск скачает модель (~2 ГБ) и попросит согласиться с CPML.
Согласие фиксируется переменной COQUI_TOS_AGREED=1 (выставлена ниже).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# CPML-лицензия Coqui — некоммерческое использование. Для художественного
# хобби-проекта это OK. Если планируется коммерческое — читать лицензию.
os.environ.setdefault("COQUI_TOS_AGREED", "1")

# XTTS-v2 разумно режет на куски длиной до ~250–300 символов.
DEFAULT_MAX_CHARS_PER_CHUNK = 250
DEFAULT_LANGUAGE = "ru"
DEFAULT_MODEL = "tts_models/multilingual/multi-dataset/xtts_v2"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    project_root = Path(__file__).resolve().parent.parent
    p = argparse.ArgumentParser(description="XTTS-v2: озвучивание длинного текста")
    p.add_argument(
        "--text",
        type=Path,
        default=project_root / "text" / "sample_story.txt",
        help="Путь к тексту (UTF-8).",
    )
    p.add_argument(
        "--speaker",
        type=Path,
        required=True,
        help="WAV с образцом голоса (6+ сек, моно, без шума/музыки).",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=project_root / "output" / "final" / "story.wav",
        help="Куда сохранить итоговый WAV.",
    )
    p.add_argument(
        "--language",
        default=DEFAULT_LANGUAGE,
        help="Код языка для XTTS (ru/en/de/...). По умолчанию 'ru'.",
    )
    p.add_argument(
        "--max-chars",
        type=int,
        default=DEFAULT_MAX_CHARS_PER_CHUNK,
        help="Максимум символов в одном чанке.",
    )
    p.add_argument(
        "--device",
        choices=("auto", "cpu", "cuda"),
        default="auto",
        help="Где считать.",
    )
    p.add_argument(
        "--temperature",
        type=float,
        default=0.65,
        help="Температура сэмплирования (0.5–0.9). Ниже — стабильнее, выше — живее.",
    )
    p.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help="Имя модели Coqui. Менять обычно не нужно.",
    )
    return p.parse_args(argv)


def split_into_chunks(text: str, max_chars: int) -> list[str]:
    """Разбивает русский текст на чанки, не разрывая предложения."""
    try:
        from razdel import sentenize
    except ImportError as e:
        raise SystemExit(
            "Не установлен razdel. Поставь: pip install razdel"
        ) from e

    sentences = [s.text.strip() for s in sentenize(text) if s.text.strip()]

    chunks: list[str] = []
    buf = ""
    for sent in sentences:
        # Если предложение само длиннее лимита — режем грубо по словам.
        if len(sent) > max_chars:
            if buf:
                chunks.append(buf.strip())
                buf = ""
            words = sent.split()
            cur = ""
            for w in words:
                if len(cur) + len(w) + 1 > max_chars:
                    if cur:
                        chunks.append(cur.strip())
                    cur = w
                else:
                    cur = (cur + " " + w).strip()
            if cur:
                chunks.append(cur.strip())
            continue

        # Обычный случай: набираем буфер.
        if len(buf) + len(sent) + 1 <= max_chars:
            buf = (buf + " " + sent).strip()
        else:
            chunks.append(buf.strip())
            buf = sent

    if buf:
        chunks.append(buf.strip())
    return chunks


def pick_device(choice: str) -> str:
    import torch
    if choice == "cpu":
        return "cpu"
    if choice == "cuda":
        if not torch.cuda.is_available():
            print("[!] CUDA не доступна — переключаюсь на CPU", file=sys.stderr)
            return "cpu"
        return "cuda"
    return "cuda" if torch.cuda.is_available() else "cpu"


def load_tts(model_name: str, device: str):
    """Импортирует TTS и грузит модель. Импорт ленивый — чтобы --help работал
    без установленной библиотеки."""
    try:
        from TTS.api import TTS  # type: ignore
    except ImportError as e:
        raise SystemExit(
            "Не установлен Coqui TTS. См. README, секция 'Установка XTTS-v2'."
        ) from e

    print(f"[*] Загружаю {model_name} на {device} (первый раз — скачивание ~2 ГБ)...")
    tts = TTS(model_name).to(device)
    return tts


def synthesize_chunks(
    tts,
    chunks: list[str],
    speaker_wav: Path,
    language: str,
    temperature: float,
) -> tuple[list, int]:
    """Синтезирует все чанки. Возвращает (список numpy-аудио, sample_rate)."""
    import numpy as np
    audios: list[np.ndarray] = []
    sample_rate = tts.synthesizer.output_sample_rate

    for i, chunk in enumerate(chunks, start=1):
        preview = chunk[:60].replace("\n", " ")
        print(f"[*] [{i}/{len(chunks)}] {preview}...")
        wav = tts.tts(
            text=chunk,
            speaker_wav=str(speaker_wav),
            language=language,
            temperature=temperature,
        )
        audios.append(np.asarray(wav, dtype=np.float32))

    return audios, sample_rate


def concatenate_with_silence(audios: list, sample_rate: int, gap_sec: float = 0.35):
    """Склеивает чанки с короткими паузами — звучит естественнее."""
    import numpy as np
    if not audios:
        return np.zeros(0, dtype=np.float32)
    silence = np.zeros(int(sample_rate * gap_sec), dtype=np.float32)
    pieces: list = []
    for i, a in enumerate(audios):
        pieces.append(a)
        if i < len(audios) - 1:
            pieces.append(silence)
    return np.concatenate(pieces)


def save_wav(audio, path: Path, sample_rate: int) -> None:
    import soundfile as sf
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), audio, samplerate=sample_rate, subtype="PCM_16")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if not args.text.exists():
        raise SystemExit(f"Текст не найден: {args.text}")
    if not args.speaker.exists():
        raise SystemExit(f"Файл с голосом не найден: {args.speaker}")

    text = args.text.read_text(encoding="utf-8").strip()
    if not text:
        raise SystemExit(f"Текст пустой: {args.text}")

    chunks = split_into_chunks(text, args.max_chars)
    print(f"[*] Текст разбит на {len(chunks)} чанк(ов)")

    device = pick_device(args.device)
    tts = load_tts(args.model, device)

    audios, sample_rate = synthesize_chunks(
        tts, chunks, args.speaker, args.language, args.temperature
    )
    full = concatenate_with_silence(audios, sample_rate)

    save_wav(full, args.out, sample_rate)
    duration_sec = len(full) / sample_rate
    print(f"[OK] Сохранено: {args.out}  ({duration_sec:.1f} сек)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
