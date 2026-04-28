"""FastAPI-сервер для голосового синтеза через XTTS-v2.

Запуск:
    venv\Scripts\python.exe server.py

Сервер стартует на http://localhost:8000
XTTS-модель грузится один раз при старте и держится в памяти.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import uuid
from pathlib import Path
from typing import Any

os.environ.setdefault("COQUI_TOS_AGREED", "1")

# ---------------------------------------------------------------------------
# Конфиг
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"

DEFAULT_CONFIG: dict[str, Any] = {
    "voices_dir": "voices",
    "output_dir": "output/final",
    "temperature": 0.65,
    "use_accent": False,
}


def load_config() -> dict[str, Any]:
    if CONFIG_PATH.exists():
        with CONFIG_PATH.open(encoding="utf-8") as f:
            data = json.load(f)
        cfg = {**DEFAULT_CONFIG, **data}
    else:
        cfg = DEFAULT_CONFIG.copy()
    # Сохраняем, если файла не было
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg


CFG = load_config()
VOICES_DIR = ROOT / CFG["voices_dir"]
OUTPUT_DIR = ROOT / CFG["output_dir"]
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Глобальное состояние XTTS
# ---------------------------------------------------------------------------
_tts_model = None
_tts_lock = threading.Lock()

XTTS_MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"

# ---------------------------------------------------------------------------
# История (последние 10 файлов)
# ---------------------------------------------------------------------------
_history: list[dict[str, Any]] = []
_history_lock = threading.Lock()
HISTORY_MAX = 10


def _add_history(job_id: str, filename: str, voice: str, duration: float) -> None:
    entry = {"id": job_id, "file": filename, "voice": voice, "duration_sec": round(duration, 1)}
    with _history_lock:
        _history.insert(0, entry)
        del _history[HISTORY_MAX:]


# ---------------------------------------------------------------------------
# Статус задач
# ---------------------------------------------------------------------------
# jobs[id] = {"status": "pending"|"running"|"done"|"error",
#              "progress": "0/5", "file": "...", "error": "..."}
_jobs: dict[str, dict[str, Any]] = {}
_jobs_lock = threading.Lock()


def _set_job(job_id: str, **kwargs: Any) -> None:
    with _jobs_lock:
        if job_id not in _jobs:
            _jobs[job_id] = {}
        _jobs[job_id].update(kwargs)


# ---------------------------------------------------------------------------
# Вспомогательные функции (из xtts_generate.py)
# ---------------------------------------------------------------------------

def split_into_chunks(text: str, max_chars: int = 250) -> list[str]:
    try:
        from razdel import sentenize
    except ImportError as e:
        raise RuntimeError("razdel не установлен") from e

    sentences = [s.text.strip() for s in sentenize(text) if s.text.strip()]
    chunks: list[str] = []
    buf = ""
    for sent in sentences:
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
        if len(buf) + len(sent) + 1 <= max_chars:
            buf = (buf + " " + sent).strip()
        else:
            chunks.append(buf.strip())
            buf = sent
    if buf:
        chunks.append(buf.strip())
    return chunks


def get_tts():
    """Возвращает загруженную модель (грузит при первом вызове)."""
    global _tts_model
    with _tts_lock:
        if _tts_model is None:
            import torch
            from TTS.api import TTS  # type: ignore
            device = "cuda" if torch.cuda.is_available() else "cpu"
            print(f"[server] Загружаю XTTS-v2 на {device}...", flush=True)
            _tts_model = TTS(XTTS_MODEL_NAME).to(device)
            print("[server] Модель загружена.", flush=True)
        return _tts_model


def synthesize_to_file(
    text: str,
    speaker_wav: Path,
    out_path: Path,
    temperature: float,
    job_id: str,
) -> float:
    """Синтез текста → WAV. Возвращает длительность в секундах."""
    import numpy as np
    import soundfile as sf

    tts = get_tts()
    chunks = split_into_chunks(text)
    total = len(chunks)
    _set_job(job_id, progress=f"0/{total}")

    sample_rate = tts.synthesizer.output_sample_rate
    audios: list[np.ndarray] = []

    for i, chunk in enumerate(chunks, start=1):
        _set_job(job_id, progress=f"{i}/{total}")
        wav = tts.tts(
            text=chunk,
            speaker_wav=str(speaker_wav),
            language="ru",
            temperature=temperature,
        )
        audios.append(np.asarray(wav, dtype=np.float32))

    silence = np.zeros(int(sample_rate * 0.35), dtype=np.float32)
    pieces: list[np.ndarray] = []
    for i, a in enumerate(audios):
        pieces.append(a)
        if i < len(audios) - 1:
            pieces.append(silence)

    full = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), full, samplerate=sample_rate, subtype="PCM_16")
    return len(full) / sample_rate


# ---------------------------------------------------------------------------
# FastAPI-приложение
# ---------------------------------------------------------------------------
from fastapi import BackgroundTasks, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI(title="Voice-over UI")

# Статика для фронта
STATIC_DIR = ROOT / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ---------------------------------------------------------------------------
# Модели запросов
# ---------------------------------------------------------------------------

class GenerateRequest(BaseModel):
    text: str
    voice: str           # имя файла без расширения, напр. "eugene"
    temperature: float = 0.65


# ---------------------------------------------------------------------------
# Эндпоинты
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def index():
    html = STATIC_DIR / "index.html"
    if html.exists():
        return HTMLResponse(html.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Фронт не найден — положите index.html в static/</h1>")


@app.get("/voices")
async def list_voices():
    """Список доступных голосов из voices/."""
    VOICES_DIR.mkdir(exist_ok=True)
    wavs = sorted(VOICES_DIR.glob("*.wav"))
    return [{"name": w.stem, "file": w.name} for w in wavs]


@app.get("/sample/{voice}")
async def get_sample(voice: str):
    """Стримим WAV-файл голоса для прослушивания."""
    path = VOICES_DIR / f"{voice}.wav"
    if not path.exists():
        raise HTTPException(404, f"Голос '{voice}' не найден")
    return FileResponse(str(path), media_type="audio/wav")


@app.post("/generate")
async def generate(req: GenerateRequest, background_tasks: BackgroundTasks):
    """Запускает синтез в фоне, сразу возвращает job_id."""
    speaker_wav = VOICES_DIR / f"{req.voice}.wav"
    if not speaker_wav.exists():
        raise HTTPException(400, f"Голос '{req.voice}' не найден")
    if not req.text.strip():
        raise HTTPException(400, "Текст пустой")

    job_id = str(uuid.uuid4())[:8]
    out_filename = f"{job_id}_{req.voice}.wav"
    out_path = OUTPUT_DIR / out_filename

    _set_job(job_id, status="running", progress="0/?", file=out_filename, error=None)
    background_tasks.add_task(
        _run_synthesis, job_id, req.text, speaker_wav, out_path, req.temperature, req.voice
    )
    return {"job_id": job_id}


def _run_synthesis(
    job_id: str,
    text: str,
    speaker_wav: Path,
    out_path: Path,
    temperature: float,
    voice: str,
) -> None:
    try:
        duration = synthesize_to_file(text, speaker_wav, out_path, temperature, job_id)
        _set_job(job_id, status="done", progress="done")
        _add_history(job_id, out_path.name, voice, duration)
    except Exception as exc:
        _set_job(job_id, status="error", error=str(exc))
        print(f"[server] Ошибка в задаче {job_id}: {exc}", flush=True)


@app.get("/status/{job_id}")
async def job_status(job_id: str):
    """Статус задачи: status, progress, file."""
    with _jobs_lock:
        job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "Задача не найдена")
    return job


@app.get("/download/{job_id}")
async def download(job_id: str):
    """Скачать результат по job_id."""
    with _jobs_lock:
        job = _jobs.get(job_id)
    if not job or job.get("status") != "done":
        raise HTTPException(404, "Файл ещё не готов или не существует")
    path = OUTPUT_DIR / job["file"]
    if not path.exists():
        raise HTTPException(404, "Файл не найден на диске")
    return FileResponse(str(path), media_type="audio/wav", filename=job["file"])


@app.get("/history")
async def history():
    """Последние до 10 сгенерированных файлов."""
    with _history_lock:
        return list(_history)


# ---------------------------------------------------------------------------
# Запуск
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    # Прогреваем модель при старте, чтобы первый запрос не ждал
    threading.Thread(target=get_tts, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
