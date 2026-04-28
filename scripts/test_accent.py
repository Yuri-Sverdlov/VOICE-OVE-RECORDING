"""Тест RUAccent на отрывке текста.

Прогоняет text/sample_story.txt через RUAccent и сохраняет результат
в text/sample_story.accent.txt с расставленными ударениями (символ '+'
перед ударной гласной — формат, который понимает Silero).

Запуск:
    python scripts/test_accent.py
    python scripts/test_accent.py --text path/to/file.txt
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path


def parse_args() -> argparse.Namespace:
    project_root = Path(__file__).resolve().parent.parent
    p = argparse.ArgumentParser(description="Тест RUAccent")
    p.add_argument(
        "--text",
        type=Path,
        default=project_root / "text" / "sample_story.txt",
        help="Файл с исходным текстом.",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Куда сохранить результат. По умолчанию рядом с .accent.txt",
    )
    p.add_argument(
        "--model",
        default="turbo3.1",
        choices=("turbo", "turbo2", "turbo3.1", "big_poetry"),
        help="Размер модели омографов.",
    )
    return p.parse_args()


def main() -> int:
    args = parse_args()
    if not args.text.exists():
        raise SystemExit(f"Файл не найден: {args.text}")

    out_path = args.out or args.text.with_suffix(".accent.txt")

    print(f"[*] Загружаю RUAccent (модель омографов: {args.model})...")
    t0 = time.time()
    from ruaccent import RUAccent  # type: ignore
    accentizer = RUAccent()
    accentizer.load(
        omograph_model_size=args.model,
        use_dictionary=True,
        custom_dict={},
    )
    print(f"    загружено за {time.time() - t0:.1f} сек")

    text = args.text.read_text(encoding="utf-8")
    print(f"[*] Исходный текст: {len(text)} символов")

    t0 = time.time()
    result = accentizer.process_all(text)
    print(f"[*] Обработано за {time.time() - t0:.1f} сек")

    out_path.write_text(result, encoding="utf-8")
    print(f"[*] Сохранено: {out_path}")

    # Покажем, что получилось
    print()
    print("=" * 60)
    print("Результат:")
    print("=" * 60)
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
