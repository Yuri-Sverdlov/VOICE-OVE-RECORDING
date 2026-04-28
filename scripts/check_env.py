"""Проверка окружения: Python, PyTorch, CUDA, GPU, ffmpeg.

Запуск:
    python scripts/check_env.py

Скрипт ничего не устанавливает — только сообщает, что в порядке, а что нет.
"""
from __future__ import annotations

import shutil
import subprocess
import sys


def _check(name: str, ok: bool, detail: str) -> None:
    mark = "OK   " if ok else "FAIL "
    print(f"[{mark}] {name}: {detail}")


def check_python() -> None:
    v = sys.version_info
    ok = (3, 9) <= (v.major, v.minor) <= (3, 11)
    _check(
        "Python",
        ok,
        f"{v.major}.{v.minor}.{v.micro}"
        + ("" if ok else " — рекомендуется 3.9–3.11 (XTTS-v2 не дружит с 3.12+)"),
    )


def check_torch_cuda() -> None:
    try:
        import torch
    except ImportError:
        _check("PyTorch", False, "не установлен — см. README, шаг 'Установка PyTorch'")
        return

    _check("PyTorch", True, f"версия {torch.__version__}")

    cuda_ok = torch.cuda.is_available()
    if not cuda_ok:
        _check(
            "CUDA",
            False,
            "torch.cuda.is_available() == False — PyTorch установлен без CUDA "
            "или драйвер NVIDIA не виден",
        )
        return

    cuda_v = torch.version.cuda
    gpu_name = torch.cuda.get_device_name(0)
    gpu_count = torch.cuda.device_count()
    _check("CUDA", True, f"версия {cuda_v}")
    _check("GPU", True, f"{gpu_name} (всего устройств: {gpu_count})")


def check_ffmpeg() -> None:
    path = shutil.which("ffmpeg")
    if not path:
        _check(
            "ffmpeg",
            False,
            "не найден в PATH — нужен для склейки/конвертации аудио (см. README)",
        )
        return
    try:
        out = subprocess.run(
            [path, "-version"], capture_output=True, text=True, timeout=5
        )
        first_line = out.stdout.splitlines()[0] if out.stdout else "?"
        _check("ffmpeg", True, first_line)
    except Exception as e:  # noqa: BLE001
        _check("ffmpeg", False, f"найден, но не запускается: {e}")


def main() -> int:
    print("=" * 60)
    print("Проверка окружения для проекта озвучивания текста")
    print("=" * 60)
    check_python()
    check_torch_cuda()
    check_ffmpeg()
    print("=" * 60)
    print("Если есть FAIL — открой README.md, секция 'Установка'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
