# Video Repurposing Pipeline

A Telegram bot and processing pipeline that mass-produces short-form videos by
remixing source footage. It cuts source videos into a searchable **scene
library**, then for any script it transcribes, rewrites, voices and re-assembles
that footage into a finished, subtitled video — with character overlays, meme
sounds and background music.

> Interface language is Russian; this README describes the project in English.

## How it works

The system has two flows: **ingestion** (build a scene library once) and
**generation** (produce a video on demand).

### 1. Ingestion — build the scene library

```
source videos ──► scene detection & cutting ──► embeddings ──► vector DB
   (yt-dlp)          (PySceneDetect / OpenCV)   (perceptual    (Qdrant or
                                                  hash / CLIP)   Vertex AI)
```

- **`narezka_windows.py`** — scene detection and cutting. Hard duration filter
  (3–15 s clips), parallel cutting, memory-stable for terabyte-scale sources,
  writes JSON metadata (`duration`, `start`/`end`, `source_video`).
- **`embeddings.py`** — builds vectors per scene. Runs **without PyTorch** via
  perceptual hash (dHash) for stability, or CLIP when available. Scenes are
  grouped into **categories** (e.g. `minecraft`, `cooking`, `gaming`), each an
  isolated vector collection.
- **`vector_search_setup.py` / `migrate_to_qdrant.py`** — provision the index in
  **Qdrant** (local, Docker) or **Vertex AI Vector Search** (GCP).

### 2. Generation — produce a video

```
YouTube URL ─► transcribe ─► rewrite script ─► TTS voiceover ─► scene match ─► assemble
 (yt-dlp)     (faster-      (Gemini 1.5      (ElevenLabs)      (vector      (FFmpeg +
              whisper)       Flash)                             search)      subtitles,
                                                                             characters,
                                                                             sounds, music)
```

- **`transcriber_rewriter.py`** — transcribes the source and rewrites the script
  with **Gemini 1.5 Flash** (visual context + rewrite).
- **`voice_generator.py`** — generates a voiceover per segment via a custom
  **ElevenLabs** TTS API, with async polling and precise duration measurement.
- **`video_assembler.py`** — for each segment, vector-searches matching scenes by
  visual context, de-duplicates for variety, then uses **FFmpeg** to fit
  durations and lay the voiceover over the footage, concatenating the result.
- **`subtitle_generator.py`** — TikTok-style multi-line subtitles (max 4 words
  per screen).
- **`main_pipeline.py`** / **`audio_pipeline.py`** — end-to-end orchestration
  (full video, or audio-only).

### Telegram bot

**`bot.py`** is the user-facing bot (`python-telegram-bot`, with **Pyrogram** for
sending files up to **2 GB**). Features: hierarchical settings menu, custom GIF
character upload, per-user persisted settings, ZIP archiving for large batches,
stop button and graceful shutdown, and a bilingual (EN/RU) interface.

## Tech stack

- **Python 3.11**, `python-telegram-bot`, `pyrogram`
- **Video/audio:** FFmpeg, OpenCV, PySceneDetect, `mutagen`
- **AI:** `faster-whisper` (transcription), Google **Gemini 1.5 Flash** (rewrite),
  **ElevenLabs** (TTS), CLIP / perceptual hash (embeddings)
- **Vector search:** Qdrant (local) or Vertex AI Vector Search
- **Cloud (optional):** Google Cloud Storage, Firestore, Vertex AI
- **Download:** `yt-dlp`

## Setup

```bash
python -m venv venv
venv\Scripts\activate            # Windows

# core pipeline
pip install -r requirements.txt
# local vector search (Qdrant + CLIP)
pip install -r requirements_qdrant.txt

cp .env.example .env             # fill in tokens/keys
```

Qdrant runs in Docker:

```bash
docker run -p 6333:6333 -v $(pwd)/qdrant_storage:/qdrant/storage qdrant/qdrant
```

Configuration lives in environment variables (`.env`) and JSON config
(`video_config.json` — scene/character/music settings, `vector_config.json` —
vector index). No secrets are committed; `disk_monitor.py` reads its Telegram
credentials from `DISK_MONITOR_*` env vars.

## Project layout

```
bot.py                    Telegram bot (settings, presets, queue, 2 GB uploads)
main_pipeline.py          full generation pipeline orchestration
audio_pipeline.py         audio-only variant
narezka_windows.py        scene detection & cutting (ingestion)
embeddings.py             per-scene vectors (perceptual hash / CLIP, categories)
transcriber_rewriter.py   transcription + Gemini script rewrite
voice_generator.py        ElevenLabs TTS voiceover
video_assembler.py        scene matching + FFmpeg assembly
subtitle_generator.py     multi-line subtitles
vector_search_setup.py    Vertex AI index; migrate_to_qdrant.py for Qdrant
qdrant_helpers_simple.py  Qdrant helpers (no PyTorch)
disk_monitor.py           background disk-usage guard with Telegram alerts
characters/ sounds/       overlay assets (character GIFs, meme sounds)
```

## Notes

- Runtime folders (`bot_outputs/`, `out_scenes/`, `temp_*`, `venv/`) and secrets
  (`.env`, `credentials.json`) are gitignored and excluded from this repository.
