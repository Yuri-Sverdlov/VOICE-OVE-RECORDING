"""Аудиция голосов Silero на одном тестовом отрывке.

Генерирует один и тот же художественный отрывок всеми пятью русскими голосами
Silero и сохраняет результаты в output/audition/. Дальше можно сравнить
файлы на слух и выбрать понравившийся голос.

Запуск:
    python scripts/silero_audition.py
    python scripts/silero_audition.py --text text/sample_story.txt
    python scripts/silero_audition.py --voices aidar eugene
    python scripts/silero_audition.py --sample-rate 24000

Аналогия: это «слепой кастинг» — все читают одну и ту же реплику, вы слушаете
и выбираете лучшего актёра.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Голоса Silero v4_ru — фиксированный список.
ALL_VOICES: tuple[str, ...] = ("aidar", "eugene", "baya", "kseniya", "xenia")

# Поддерживаемые частоты дискретизации Silero.
ALLOWED_SAMPLE_RATES: tuple[int, ...] = (8000, 24000, 48000)

DEFAULT_SAMPLE_RATE = 48000  # лучшее качество


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    project_root = Path(__file__).resolve().parent.parent
    p = argparse.ArgumentParser(description="Аудиция голосов Silero TTS")
    p.add_argument(
        "--text",
        type=Path,
        default=project_root / "text" / "sample_story.txt",
        help="Файл с текстом для аудиции (UTF-8). По умолчанию: text/sample_story.txt",
    )
    p.add_argument(
        "--out-dir",
        type=Path,
        default=project_root / "output" / "audition",
        help="Куда сохранять результаты. По умолчанию: output/audition/",
    )
    p.add_argument(
        "--voices",
        nargs="+",
        choices=ALL_VOICES,
        default=list(ALL_VOICES),
        help="Какие голоса генерировать. По умолчанию: все 5.",
    )
    p.add_argument(
        "--sample-rate",
        type=int,
        choices=ALLOWED_SAMPLE_RATES,
        default=DEFAULT_SAMPLE_RATE,
        help="Частота дискретизации.",
    )
    p.add_argument(
        "--device",
        choices=("auto", "cpu", "cuda"),
        default="auto",
        help="Где считать. 'auto' выберет CUDA, если доступна.",
    )
    p.add_argument(
        "--max-chars",
        type=int,
        default=900,
        help="Жёсткий предел длины текста для аудиции (Silero не любит слишком "
             "длинные строки в одном вызове). По умолчанию 900.",
    )
    p.add_argument(
        "--no-auto-accent",
        action="store_true",
        help="Отключить put_accent в Silero. Использовать, когда текст уже "
             "содержит ручную разметку ударений символом '+' "
             "(например, после прогона через RUAccent).",
    )
    return p.parse_args(argv)


def pick_device(choice: str):
    import torch
    if choice == "cpu":
        return torch.device("cpu")
    if choice == "cuda":
        if not torch.cuda.is_available():
            print("[!] CUDA не доступна — переключаюсь на CPU", file=sys.stderr)
            return torch.device("cpu")
        return torch.device("cuda")
    # auto
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def load_silero_model(device):
    """Загружает Silero v4_ru. Модель кэшируется в ~/.cache/torch/hub."""
    import torch
    print("[*] Загружаю модель Silero v4_ru (первый раз — скачивание)...")
    model, _ = torch.hub.load(
        repo_or_dir="snakers4/silero-models",
        model="silero_tts",
        language="ru",
        speaker="v4_ru",
        trust_repo=True,
    )
    model.to(device)
    return model


def read_text(path: Path, max_chars: int) -> str:
    if not path.exists():
        raise SystemExit(f"Файл не найден: {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise SystemExit(f"Файл пустой: {path}")
    if len(text) > max_chars:
        # Silero выдаёт лучший результат на коротких отрывках; для аудиции
        # достаточно первых max_chars символов.
        text = text[:max_chars].rsplit(" ", 1)[0] + "..."
        print(f"[*] Текст обрезан до ~{max_chars} символов для аудиции.")
    return text


def synthesize(model, text: str, voice: str, sample_rate: int, put_accent: bool = True):
    """Возвращает torch.Tensor с PCM-аудио."""
    return model.apply_tts(
        text=text,
        speaker=voice,
        sample_rate=sample_rate,
        put_accent=put_accent,
        put_yo=True,
    )


def save_wav(tensor, path: Path, sample_rate: int) -> None:
    import soundfile as sf
    audio = tensor.detach().cpu().numpy()
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), audio, samplerate=sample_rate, subtype="PCM_16")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    device = pick_device(args.device)
    print(f"[*] Устройство: {device}")

    text = read_text(args.text, args.max_chars)
    print(f"[*] Текст ({len(text)} симв.): {text[:80]}{'...' if len(text) > 80 else ''}")

    model = load_silero_model(device)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    print(f"[*] Сохраняю в: {args.out_dir}")

    put_accent = not args.no_auto_accent
    print(f"[*] put_accent={put_accent} "
          f"({'Silero ставит ударения сам' if put_accent else 'используем разметку из текста'})")

    for i, voice in enumerate(args.voices, start=1):
        out_path = args.out_dir / f"{i:02d}_{voice}.wav"
        print(f"[*] [{i}/{len(args.voices)}] Голос '{voice}'...")
        try:
            audio = synthesize(model, text, voice, args.sample_rate, put_accent)
            save_wav(audio, out_path, args.sample_rate)
            print(f"    OK: {out_path.name}")
        except Exception as e:  # noqa: BLE001
            print(f"    FAIL: {e}", file=sys.stderr)

    print()
    print("Готово. Прослушайте файлы в", args.out_dir)
    print("Лучший вариант пометьте — он станет либо финальным голосом,")
    print("либо референсом для XTTS-v2.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
