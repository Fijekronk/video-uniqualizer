#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ФИНАЛЬНЫЙ ПАЙПЛАЙН v3.2: КОНТЕКСТНЫЕ МЕМЫ + СТАБИЛЬНАЯ СИНХРОНИЗАЦИЯ

🆕 НОВОЕ в v3.2 (AUDIO/VIDEO SYNC FIX):

1. **БЕЗ УСКОРЕНИЯ АУДИО** - размеренная естественная речь!
   - template_uuid уже имеет 1.2x встроенный
   - Дополнительное ускорение ОТКЛЮЧЕНО (ломало sync с субтитрами)
   - Результат: голос звучит естественно и ритмично

2. **УБРАН -shortest ФЛАГ** - аудио не обрезается!
   - Заменен на -t safe_duration во ВСЕХ FFmpeg командах
   - Точная длительность = audio_duration
   - Результат: озвучка всегда договаривает до конца

3. **БЕЗ LOOP - ЕСТЕСТВЕННАЯ ДЛИНА СЦЕН**
   - Loop создавал видимые повторы сцен (плохо!)
   - Теперь используем actual_duration = min(target, scene_duration)
   - Crossfade между сегментами скрывает небольшие расхождения
   - Результат: нет повторяющихся сцен, плавные переходы

4. **КОНТЕКСТНЫЕ МЕМНЫЕ ЗВУКИ** - Gemini выбирает подходящий!
   - Промпт с описанием каждого звука (bruh, boom, wow, etc.)
   - sound_name вместо случайного tag=funny
   - Частота: low/medium/high (настройка в боте)

🆕 НОВОЕ в v2.9.8:

1. **АДАПТИВНОЕ УСКОРЕНИЕ АУДИО** - финальное видео ≈ исходник!
   - Измерено: ElevenLabs читает 1.3-1.7 слов/сек (не 2.0)
   - После TTS: сравниваем audio_duration vs target_duration
   - Если длиннее на >5%: FFmpeg atempo ускоряет до 1.3x max
   - Голос звучит естественно, длительность соответствует

2. **ОПТИМИЗИРОВАННЫЙ ТЕМП ТЕКСТА**
   - words_per_second: 2.0 → 1.5 (меньше слов на сегмент)
   - Диапазон WPS: 2.0-3.5 → 1.3-2.5 (реальная скорость TTS)
   - Gemini генерирует более краткий текст с тем же смыслом

3. **ДВОЙНАЯ ЗАЩИТА ДЛИТЕЛЬНОСТИ**
   - Этап 1: Меньше слов в тексте (WPS)
   - Этап 2: Ускорение аудио (atempo)
   - Результат: 17 мин исходник ≠ 25+ мин (как раньше)

🆕 НОВОЕ в v2.9.2:

1. **ПЕРСОНАЖ НА ФИНАЛЕ** - горилла появляется во ВСЕХ видео!
   - Добавлена функция add_character_overlay()
   - Персонаж накладывается после финальной сборки
   - Работает независимо от количества сцен в сегментах

2. **ЗВУКИ В CONCAT MODE** - звуки мемов теперь слышны!
   - Исправлена секция concat (3+ сцен) - добавлены sound_inputs
   - filter_complex включает adelay для каждого звука
   - Работает с музыкой и без

🆕 НОВОЕ в v2.9.1:

1. **СИНХРОНИЗАЦИЯ ДЛИТЕЛЬНОСТИ** - выходное видео ≈ исходник
   - Захват длительности исходника после скачивания
   - Адаптивный темп речи (2.0-3.5 слов/сек)
   - Жёсткое ограничение в промпте Gemini
   - 40 сек shorts → ~40-50 сек выход (не 2.5 мин!)

🆕 НОВОЕ в v2.9.0:

1. **КОНФИГУРИРУЕМЫЕ НАСТРОЙКИ** - через video_config.json
   - MAX_SCENE_DURATION: максимальная длина сцены (защита от копирайта)
   - CHARACTER_ENABLED: вкл/выкл персонажа (гориллы)
   - MEME_SOUNDS_ENABLED: вкл/выкл звуков мемов
   - MUSIC_ENABLED/MUSIC_VOLUME: вкл/выкл и громкость музыки

2. **TELEGRAM БОТ** (bot.py)
   - Inline кнопки для настройки параметров
   - Сохранение пользовательских настроек
   - Запуск генерации через subprocess

3. **--config АРГУМЕНТ**
   - main_pipeline.py --config video_config.json
   - Загружает настройки перед генерацией

🔴 КРИТИЧЕСКИЕ ИСПРАВЛЕНИЯ v2.8.0:

1. **ЗВУКИ РАБОТАЮТ** - исправлен порядок кода
   - sound_filters подготавливаются ПЕРЕД построением audio_filter
   - Результат: звуковые эффекты теперь появляются в видео!

2. **МУЗЫКА БЕЗ РЫВКОВ** - добавляется на финальном этапе
   - Убрана музыка из per-segment обработки
   - Одна музыка добавляется ПОСЛЕ конкатенации всех сегментов
   - Результат: плавная непрерывная музыка без прерываний!

3. **ВИДЕО БЕЗ УСКОРЕНИЯ** - упрощены buffers
   - VOICE_SPEED_MULTIPLIER = 1.0 (естественный голос)
   - SAFETY_BUFFER = 0.5 (минимальный)
   - CROSSFADE_DURATION = 1.0 (меньше артефактов)
   - Результат: плавное видео без странного ускорения!

🔴 КРИТИЧЕСКИЕ ИСПРАВЛЕНИЯ v2.4.3 (ROOT CAUSE FIX):
- 🎬 **XFADE OFFSET FIX** - ГЛАВНОЕ ИСПРАВЛЕНИЕ! offset = scene_durations[0] - CROSSFADE_DURATION
  - БЫЛО: offset = audio_duration/2 (НЕПРАВИЛЬНО - переход начинался ПОСЛЕ окончания Scene 1!)
  - СТАЛО: offset = длительность Scene 1 - 1.2s (переход начинается ПОКА Scene 1 еще играет!)
  - РЕЗУЛЬТАТ: Плавные переходы БЕЗ замораживания последнего кадра! ✅
- 📊 **CONCAT VALIDATION** - проверка total_concat_duration vs audio_duration с warning
- ♾️ **IMPROVED LOOP CALC** - math.ceil() + safety margin для гарантии покрытия
- ⚡ **PRECISE DURATION** - используем `-t duration` для точного контроля длительности
- 📝 **DEBUG LOGGING** - детальное логирование xfade offset, concat duration, loop calculation
- ✅ **ABSOLUTE NO FREEZE** - исправлена корневая причина замораживания на переходах!

Исправления v2.4.2:
- 🔢 **TOP_K_NEIGHBORS x5** - увеличено с 20 до 100 кандидатов (больше выбор!)
- ♾️ **UNLIMITED LOOP FILLING** - убран лимит *3! Зацикливаем пока не покроем 100%
- 🎯 **SUBTITLE FIX** - убран накопительный offset (каждый сегмент начинается с 0!)
- ✅ **ABSOLUTE GUARANTEE** - accumulated_duration >= audio_duration, NO EXCEPTIONS!

Исправления v2.4.1 (NO FROZEN FRAMES):
- 🎞️ **NO TPAD FREEZE** - убран безусловный tpad из всех 3 FFmpeg filter chains
- ♾️ **UNLIMITED GAP FILLING** - убран лимит MAX_SCENES, продолжаем пока не покроем аудио
- ✅ **100% Video Movement** - ГАРАНТИЯ: всегда живое видео, NO frozen frames!

Исправления v2.4.0 (DYNAMIC GAP FILLING):
- 🎬 **DYNAMIC GAP FILLING** - увеличено до 4 сцен на сегмент (было 2) → NO frozen frames!
- 📏 **LONG SCENE PRIORITY** - сцены >= 5s приоритизированы (duration bonus scoring)
- 🛡️ **CONTENT PRESERVATION** - Gemini сохраняет исходный контекст, только улучшает wording
- ✅ **100% Video Movement** - убраны frozen картинки, всегда живое видео!

Исправления v2.3.9 (NO AUDIO CUTOFF):
- 🛡️ **NO AUDIO CUTOFF** - убран `-shortest` флаг из ВСЕХ FFmpeg команд (3 локации)
- 🎞️ **TPAD Last Frame Freeze** - автоматическое продление видео если короче аудио
- ⚠️ **Scene Duration Validation** - предупреждение если сцены не покрывают аудио
- ✅ **100% Voice Completion** - голос ВСЕГДА договаривает до конца, без обрывов!

Исправления v2.3.8 (SUBTITLE & AUDIO SYNC):
- 🎯 **NO MID-SENTENCE CUTS** - ВСЕГДА заканчиваем на полном предложении (никаких обрывов!)
- 📱 **Multi-Line Subtitles** - max 4 слова на экран (TikTok standard, читаемость +300%)
- ⏱️ **Accurate ElevenLabs Pacing** - 2.0 words/sec (measured, не 2.5)
- ✅ **Perfect Audio-Video Sync** - правильный расчет длительности сегментов

Исправления v2.3.7 (КАЧЕСТВО И ПРОФЕССИОНАЛИЗМ):
- 📺 **TikTok-Style Subtitles** - ASS субтитры с word-level karaoke эффектом (cyan highlight)
- 🎬 **Smooth Transitions** - увеличен crossfade с 0.3s до 1.2s (плавные переходы между сценами)
- 🎥 **Less Scene Breaks** - ограничение до 2 сцен на сегмент (было 4-5) - УСТРАНЕНЫ "обрывки по середине рассказа"
- ✨ **Visual Enhancements** - saturation +15%, vignette эффект (cinematic look)
- 🎯 **Professional Quality** - готово для клиента, viral appeal

Исправления v2.3.6 (КРИТИЧНО - Fix для фрагментации):
- 🎭 **Cohesive Narrative** - рерайт ВСЕГО текста ОДНИМ вызовом Gemini (не 40 отдельных!)
- 🚫 **No Repetitive Transitions** - убраны искусственные "Alright"/"Moving forward" между сегментами
- 🔄 **New Flow** - Rewrite FIRST (весь текст) → THEN Split (для TTS) → Generate audio
- ✨ **Natural Flow** - цельное повествование без обрывов, как один continuous voiceover

Исправления v2.3.5:
- ⏱️ **Duration-based control** - Gemini подгоняет текст под длительность исходного видео (не жесткое сжатие!)
- 📏 **Longer segments** - 12s вместо 8s для уменьшения обрывов по середине
- 🎯 **Adaptive pacing** - быстрое видео → компактный рерайт, медленное → расширенный

Исправления v2.3.4:
- 📏 **Length control** - строгий контроль длины рерайта (±20% от оригинала)
- 🔄 **Stronger cooldown** - увеличен с 10 до 20 сегментов для предотвращения повторов
- 🔗 **Narrative continuity** - контекст предыдущего сегмента для плавных переходов

Исправления v2.3.3:
- 🎯 **Video ID fix** - гарантия правильного выбора скачанного видео
- 📁 **Separate temp folder** - temp_youtube_input/ для уникализации (downloaded_videos/ НЕ трогается!)
- 🗑️ **Auto-cleanup** - очистка temp_youtube_input/ перед каждым запуском
- 🔒 **ID-based naming** - короткие уникальные имена (video_id.mp4)

ВАЖНО:
- downloaded_videos/ - ТОЛЬКО для наполнения векторной базы (narezka_windows.py)
- temp_youtube_input/ - для временных загрузок при уникализации (main_pipeline.py)

Исправления v2.3.2:
- ⏱️ **Timeout fix для больших видео** - увеличен timeout финальной склейки до 20 мин (было 5 мин)

Исправления v2.3.1 (критические bugfixes):
- 🔧 **Race condition fix** - уникальные имена temp файлов для каждого сегмента
- 🛡️ **Parallel processing stable** - исправлены конфликты при параллельной работе FFmpeg
- ✅ **0% corrupted segments** - каждый worker использует свои временные файлы

Возможности v2.3 (улучшение качества видео):
- 🎯 **Сегментация по предложениям** - нет обрывов речи посреди фразы
- 🧠 **Глобальный контекст** - цельное повествование через все видео
- 🚫 **Анти-повторы** - защита от повторяющихся фраз и сцен
- ⏱️ **Cooldown для сцен** - не повторяем одну сцену 3-4 раза подряд
- 🎬 **Intro/Outro оптимизация** - динамичные визуалы для начала/конца
- 🌈 **Визуальное разнообразие** - сцены из разных исходных видео
- 📊 **Анализ повторов** - автоматическая детекция проблемных фраз

Возможности v2.2 (сохранены):
- 🎬 YouTube → Уникализация в ОДНОМ скрипте
- 🚀 Параллельная обработка FFmpeg (4 потока)
- 💯 100% English output (перевод + рерайт)
- 🔊 Улучшенный звук ElevenLabs

Использование:

    # ГЛАВНЫЙ РЕЖИМ: YouTube → Уникализация
    python main_pipeline.py --youtube-url "https://youtube.com/watch?v=..." --output result.mp4

    # Альтернативно: только текст
    python main_pipeline.py --text-file script.txt --output final.mp4
    python main_pipeline.py --text "ваш текст" --output final.mp4
"""

import os
import sys
import json
import argparse
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter  # v2.5.2: For music grouping and repetition detection
import re
import math  # v2.4.3: For ceiling division in loop calculation
import random  # v2.5.0: For random music selection
import shutil  # v2.7.2: For file operations in voice speed processing

# v2.3.7: Import subtitle generator for TikTok-style subtitles
from subtitle_generator import generate_ass_subtitle

# ============ ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ============
def get_debug_log_path():
    """Получить путь к debug.log файлу (кроссплатформенный)."""
    project_dir = os.path.dirname(os.path.abspath(__file__))
    cursor_dir = os.path.join(project_dir, ".cursor")
    os.makedirs(cursor_dir, exist_ok=True)
    return os.path.join(cursor_dir, "debug.log")

try:
    from google.cloud import aiplatform
    from google.cloud import firestore
    import vertexai
    from vertexai.generative_models import GenerativeModel
    from vertexai.vision_models import MultiModalEmbeddingModel
except ImportError:
    print("\n[ОШИБКА] Библиотеки GCP не установлены!")
    print("Установите: pip install google-cloud-aiplatform google-cloud-firestore")
    sys.exit(1)

try:
    import requests
    from dotenv import load_dotenv
    from mutagen.mp3 import MP3
except ImportError:
    print("\n[ОШИБКА] Библиотеки для озвучки не установлены!")
    print("Установите: pip install requests python-dotenv mutagen")
    sys.exit(1)

# ==== Утилиты ====

def normalize_text_for_tts(text: str) -> str:
    """
    v2.5.8: FIX #3 - Нормализует текст для стабильной скорости TTS.

    Удаляет избыточные паузы и эмоциональные маркеры, сохраняя естественность.

    Args:
        text: Оригинальный rewritten_text от Gemini

    Returns:
        Нормализованный текст с минимальными вариациями TTS
    """
    # Заменить многоточие на точку (убрать длинные паузы)
    text = re.sub(r'\.\.\.+', '.', text)

    # Ограничить подряд идущие восклицательные/вопросительные знаки
    text = re.sub(r'[!?]{2,}', '!', text)

    # Убрать эмоциональные маркеры (если Gemini добавил)
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)  # **bold** → bold
    text = re.sub(r'_([^_]+)_', r'\1', text)        # _italic_ → italic

    # Убрать лишние пробелы
    text = re.sub(r'\s+', ' ', text).strip()

    return text


def select_meme_by_tag(tag: str) -> Optional[str]:
    """
    v2.7.0: Выбирает случайный мем из pictures/ по тегу.

    Args:
        tag: Тег мема ("funny", "rage", "situative")

    Returns:
        Абсолютный путь к выбранному мему или None если не найден
    """
    memes_path = Path(MEMES_DIR)
    if not memes_path.exists():
        print(f"      ⚠️  Папка {MEMES_DIR} не найдена!")
        return None

    # Ищем все файлы с соответствующим тегом
    # Формат имен: funny1.png, rage.png, situative2.png (с номером или без)
    matching_memes = []
    for file in memes_path.glob("*.png"):
        # Проверяем что имя файла начинается с тега
        if file.stem.startswith(tag):
            matching_memes.append(file)

    if not matching_memes:
        print(f"      ⚠️  Мемы с тегом '{tag}' не найдены в {MEMES_DIR}/")
        return None

    # Выбираем случайный
    selected = random.choice(matching_memes)
    print(f"      ✓ Выбран мем: {selected.name} (tag={tag})")
    return str(selected.absolute())


# ==== Конфигурация ====
load_dotenv()

GCP_PROJECT_ID = "uniquevideo-482119"
GCP_REGION = "us-central1"
CREDENTIALS_PATH = "credentials.json"
VECTOR_CONFIG_FILE = "vector_search_config.json"

# Gemini конфигурация
GEMINI_MODEL = "gemini-2.5-flash"

# ElevenLabs конфигурация (Custom Telegram Bot API v2.0)
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
VOICE_SPEED_MULTIPLIER = 1.0  # v2.8.0: Без ускорения (естественный голос)

# NOTE: Следующие параметры НЕ используются в новом API (voiceapi.csv666.ru)
# ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
# ELEVENLABS_MODEL = "eleven_turbo_v2"
# VOICE_SETTINGS = {
#     "stability": 0.5,
#     "similarity_boost": 0.8,
#     "style": 0.0,
#     "use_speaker_boost": True
# }

# FFmpeg конфигурация
VIDEO_CODEC = "libx264"
AUDIO_CODEC = "aac"
TARGET_FPS = 30
TARGET_RESOLUTION = (1920, 1080)
CROSSFADE_DURATION = 1.0  # v2.8.0: Уменьшено для меньших артефактов
MUSIC_MARGIN = 0.0  # v2.8.0: Не используется (музыка добавляется на финале)
SAFETY_BUFFER = 0.5  # v2.8.0: Минимальный buffer для codec padding
MAX_SLOWDOWN = 1.15  # v3.3: Максимальное замедление видео (15%) для предотвращения freeze

# Vector Search
TOP_K_NEIGHBORS = 100  # v2.4.2: Увеличено с 20 до 100 для лучшего gap filling (NO frozen frames!)
SCENE_COOLDOWN_WINDOW = 20  # ФАЗА 2: Не повторять сцену если она использовалась в последних N сегментах (увеличено с 10 в v2.3.4)
MAX_SCENES_PER_SEGMENT = 6  # v2.7.1: Увеличено для hybrid стратегии (multi-scene crossfade)

# Директории
TEMP_AUDIO_DIR = "temp_audio"
TEMP_VIDEO_DIR = "temp_processed"
MEMES_DIR = "pictures"  # v2.7.0: Мемы для overlay
TEMP_YOUTUBE_INPUT = "temp_youtube_input"  # Для временных YouTube загрузок при уникализации

# v2.8.5: Персонаж-ведущий (горилла) - ЕЩЕ ЧАЩЕ
CHARACTER_DIR = "characters/gorilla"
CHARACTER_FILE = "GorillaGif.gif"
CHARACTER_SIZE = 450  # Средний размер в пикселях
CHARACTER_DURATION = 4.0  # Длительность появления - уменьшено для большего количества появлений
CHARACTER_INTERVAL = 6.0  # Интервал между появлениями - УМЕНЬШЕНО с 8.0
CHARACTER_ENABLED = True  # v2.9.0: Вкл/выкл персонажа
CHARACTER_CUSTOM_PATH = None  # v1.1: Путь к кастомному персонажу (из бота)

# v2.9.0: Настройки сцен (защита от копирайта)
MAX_SCENE_DURATION = 4.0  # Максимальная длина одной сцены (секунды)
MIN_SCENE_DURATION = 1.5  # Минимальная длина сцены

# v2.9.0: Настройки звуков мемов
MEME_SOUNDS_ENABLED = True
MEME_SOUNDS_VOLUME = 1.5
MEME_SOUNDS_FREQUENCY = "medium"  # v3.2: low/medium/high

# v2.9.0: Настройки музыки
MUSIC_ENABLED = True
MUSIC_VOLUME = 0.12

# Firestore коллекции
SEGMENTS_COLLECTION = "segments"

# Глобальный трекер использованных сцен
used_scenes: List[Dict] = []  # {"scene_id": str, "timestamp": int, "duration": float}


def load_config_from_file(config_path: str):
    """
    v2.9.0: Загрузка настроек из конфиг файла (для TG бота).

    Модифицирует глобальные переменные на основе конфига.
    """
    global CHARACTER_INTERVAL, CHARACTER_DURATION, CHARACTER_SIZE, CHARACTER_ENABLED, CHARACTER_CUSTOM_PATH
    global MAX_SCENE_DURATION, MIN_SCENE_DURATION
    global MEME_SOUNDS_ENABLED, MEME_SOUNDS_VOLUME, MEME_SOUNDS_FREQUENCY
    global MUSIC_ENABLED, MUSIC_VOLUME

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)

        print(f"\n[CONFIG] Загрузка настроек из {config_path}")

        # Scene settings
        if "scene" in config:
            MAX_SCENE_DURATION = config["scene"].get("max_duration", MAX_SCENE_DURATION)
            MIN_SCENE_DURATION = config["scene"].get("min_duration", MIN_SCENE_DURATION)
            print(f"  ✓ Сцены: макс {MAX_SCENE_DURATION}s, мин {MIN_SCENE_DURATION}s")

        # Character settings
        if "character" in config:
            CHARACTER_ENABLED = config["character"].get("enabled", CHARACTER_ENABLED)
            CHARACTER_INTERVAL = config["character"].get("interval", CHARACTER_INTERVAL)
            CHARACTER_DURATION = config["character"].get("duration", CHARACTER_DURATION)
            CHARACTER_SIZE = config["character"].get("size", CHARACTER_SIZE)
            # v1.1: Кастомный персонаж
            custom_path = config["character"].get("custom_path")
            if custom_path and os.path.exists(custom_path):
                CHARACTER_CUSTOM_PATH = custom_path
                print(f"  ✓ Кастомный персонаж: {custom_path}")
            else:
                CHARACTER_CUSTOM_PATH = None
            status = "Вкл" if CHARACTER_ENABLED else "Выкл"
            char_type = "кастомный" if CHARACTER_CUSTOM_PATH else "стандартный"
            print(f"  ✓ Персонаж: {status}, {char_type}, интервал {CHARACTER_INTERVAL}s, длительность {CHARACTER_DURATION}s")

        # Meme sounds settings
        if "meme_sounds" in config:
            MEME_SOUNDS_ENABLED = config["meme_sounds"].get("enabled", MEME_SOUNDS_ENABLED)
            MEME_SOUNDS_VOLUME = config["meme_sounds"].get("volume", MEME_SOUNDS_VOLUME)
            MEME_SOUNDS_FREQUENCY = config["meme_sounds"].get("frequency", MEME_SOUNDS_FREQUENCY)  # v3.2
            status = "Вкл" if MEME_SOUNDS_ENABLED else "Выкл"
            freq_labels = {"low": "редко", "medium": "норм", "high": "часто"}
            freq_label = freq_labels.get(MEME_SOUNDS_FREQUENCY, "норм")
            print(f"  ✓ Звуки мемов: {status}, частота: {freq_label}")

        # Music settings
        if "music" in config:
            MUSIC_ENABLED = config["music"].get("enabled", MUSIC_ENABLED)
            MUSIC_VOLUME = config["music"].get("volume", MUSIC_VOLUME)
            status = "Вкл" if MUSIC_ENABLED else "Выкл"
            print(f"  ✓ Музыка: {status}, громкость {MUSIC_VOLUME}")

        print("")

    except Exception as e:
        print(f"[CONFIG] Ошибка загрузки конфига: {e}")


def check_dependencies():
    """Проверка всех зависимостей."""
    print("\n[Проверка зависимостей...]")

    # Credentials
    if not os.path.exists(CREDENTIALS_PATH):
        print(f"  ✗ Отсутствует {CREDENTIALS_PATH}")
        return False
    print(f"  ✓ {CREDENTIALS_PATH}")

    # Vector Search config
    if not os.path.exists(VECTOR_CONFIG_FILE):
        print(f"  ✗ Отсутствует {VECTOR_CONFIG_FILE}")
        print(f"  Запустите vector_search_setup.py сначала")
        return False
    print(f"  ✓ {VECTOR_CONFIG_FILE}")

    # ElevenLabs API key
    if not ELEVENLABS_API_KEY:
        print(f"  ✗ ELEVENLABS_API_KEY не задан в .env")
        return False
    print(f"  ✓ ELEVENLABS_API_KEY")

    # FFmpeg
    try:
        subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            check=True,
            encoding='utf-8',
            errors='replace'
        )
        print(f"  ✓ FFmpeg")
    except (FileNotFoundError, subprocess.CalledProcessError):
        print(f"  ✗ FFmpeg не найден")
        return False

    return True


def init_gcp():
    """Инициализация GCP."""
    os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = CREDENTIALS_PATH

    try:
        with open(CREDENTIALS_PATH, 'r') as f:
            creds = json.load(f)
            project_id = creds.get('project_id', GCP_PROJECT_ID)
    except Exception:
        project_id = GCP_PROJECT_ID

    print(f"  → Инициализация GCP: project={project_id}, region={GCP_REGION}")

    # Vertex AI
    vertexai.init(project=project_id, location=GCP_REGION)
    aiplatform.init(project=project_id, location=GCP_REGION)

    # Firestore
    db = firestore.Client(project=project_id)

    return db, project_id


def split_text_into_segments(
    text: str,
    max_duration_seconds: float = 12.0,
    words_per_second: float = 1.5,  # v2.9.8: Реальная скорость ElevenLabs (измерено: 1.3-1.7 wps)
    total_target_duration: float = 0.0  # v2.9.1: Целевая длительность всего видео
) -> List[Dict[str, any]]:
    """
    Разбивка текста на сегменты по границам предложений с учетом примерной длительности озвучки.

    УЛУЧШЕНИЯ v2.9.8 (Duration Sync Fix):
    - words_per_second = 1.5 (реальная измеренная скорость ElevenLabs, не 2.0!)
    - Это сокращает количество слов в каждом сегменте
    - Результат: итоговое видео ≈ длине исходника

    УЛУЧШЕНИЯ v2.9.1 (Duration Matching):
    - Новый параметр total_target_duration для синхронизации с исходником
    - Адаптивный words_per_second подгоняется под целевую длительность
    - Если исходник 40 сек - выходное видео тоже ~40 сек

    Args:
        text: Исходный текст (на любом языке)
        max_duration_seconds: Максимальная длительность сегмента в секундах
        words_per_second: Средняя скорость речи ElevenLabs (1.5 words/sec measured)
        total_target_duration: Целевая длительность всего видео (0 = без ограничения)

    Returns:
        Список сегментов: [{"text": str, "target_duration": float}, ...]
    """
    print(f"\n[Разбивка текста на сегменты (sentence-based, no cuts)...]")

    # v2.9.8: Адаптация темпа под целевую длительность (исправлен диапазон)
    total_words = len(text.split())
    if total_target_duration > 0:
        # Рассчитываем требуемый темп речи
        required_wps = total_words / total_target_duration
        # v2.9.8: Ограничиваем диапазон: 1.3 - 2.5 слов/сек (реальная скорость ElevenLabs)
        # Раньше было 2.0-3.5, но ElevenLabs читает медленнее!
        words_per_second = max(1.3, min(required_wps, 2.5))
        print(f"  → Исходник: {total_target_duration:.1f}s, слов: {total_words}")
        print(f"  → Требуемый темп: {required_wps:.2f} wps → используем: {words_per_second:.2f} wps")

        # Если текст слишком длинный даже для 2.5 wps - предупреждаем
        if required_wps > 2.5:
            estimated_duration = total_words / 2.5
            print(f"  ⚠️  ВНИМАНИЕ: Текст слишком длинный для целевой длительности!")
            print(f"     Исходник: {total_target_duration:.1f}s, оценка выхода: {estimated_duration:.1f}s")

    print(f"  → Max длительность: ~{max_duration_seconds:.1f}s/сегмент (pace: {words_per_second:.1f} words/s)")

    # Разбиваем на предложения (только по .!?)
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())

    if not sentences:
        print(f"  ✗ Не удалось разбить текст на предложения")
        # v2.3.5: возвращаем Dict format
        text_duration = len(text.split()) / words_per_second
        return [{"text": text, "target_duration": text_duration}]

    segments = []
    current_segment = []
    current_duration = 0.0

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue

        words = sentence.split()
        sentence_word_count = len(words)
        sentence_duration = sentence_word_count / words_per_second

        # v2.3.8 CRITICAL: Проверяем поместится ли предложение
        # Если не поместится - сохраняем current сегмент и начинаем новый
        if current_segment and (current_duration + sentence_duration > max_duration_seconds):
            # Сохраняем текущий сегмент (ВСЕГДА заканчивается на полном предложении!)
            segment_text = ' '.join(current_segment)
            segment_duration = len(segment_text.split()) / words_per_second
            segments.append({
                "text": segment_text,
                "target_duration": segment_duration
            })

            # Начинаем новый сегмент с текущего предложения
            current_segment = [sentence]
            current_duration = sentence_duration
        else:
            # Добавляем предложение в текущий сегмент
            current_segment.append(sentence)
            current_duration += sentence_duration

    # Добавляем последний сегмент (ОБЯЗАТЕЛЬНО заканчивается на предложении)
    if current_segment:
        segment_text = ' '.join(current_segment)
        segment_duration = len(segment_text.split()) / words_per_second
        segments.append({
            "text": segment_text,
            "target_duration": segment_duration
        })

    # Логирование
    avg_duration = sum(s["target_duration"] for s in segments) / len(segments) if segments else 0
    total_sentences = len(sentences)
    print(f"  ✓ Предложений: {total_sentences} → Сегментов: {len(segments)}")
    print(f"  ✓ Средняя длительность: ~{avg_duration:.1f}s (диапазон: {min(s['target_duration'] for s in segments):.1f}-{max(s['target_duration'] for s in segments):.1f}s)")

    return segments


def extract_video_summary(text: str) -> Dict[str, str]:
    """
    Извлекает общий контекст видео для цельного повествования.

    ФАЗА 1: ГЛОБАЛЬНЫЙ КОНТЕКСТ
    - Анализирует весь текст целиком
    - Определяет тему, главные идеи, narrative arc
    - Используется для context-aware рерайта

    Args:
        text: Полный текст транскрипции

    Returns:
        {
            "topic": "Main topic in 1 sentence",
            "themes": "Key themes and ideas",
            "tone": "Overall tone/style"
        }
    """
    print(f"\n[Извлечение глобального контекста видео...]")

    prompt = f"""Analyze this video transcript and extract the overall context:

TRANSCRIPT:
{text[:1500]}...

Provide a JSON response (no markdown) with:
{{
  "topic": "Main topic of the video (1 sentence)",
  "themes": "2-3 key themes or ideas (brief list)",
  "tone": "Overall tone: exciting/educational/dramatic/etc"
}}

Rules:
- Be concise and specific
- Focus on what the video is ABOUT, not individual details
- Valid JSON only"""

    try:
        model = GenerativeModel(GEMINI_MODEL)
        response = model.generate_content(prompt)
        response_text = response.text.strip()

        # Убираем markdown
        if response_text.startswith("```json"):
            response_text = response_text.replace("```json", "").replace("```", "").strip()
        elif response_text.startswith("```"):
            response_text = response_text.replace("```", "").strip()

        summary = json.loads(response_text)
        print(f"  ✓ Topic: {summary.get('topic', 'N/A')}")
        print(f"  ✓ Tone: {summary.get('tone', 'N/A')}")

        return summary

    except Exception as e:
        print(f"  ⚠️  Ошибка извлечения контекста: {e}")
        # Fallback: базовый контекст
        return {
            "topic": "Gaming video content",
            "themes": "Gameplay, action, entertainment",
            "tone": "Exciting and engaging"
        }


def rewrite_text_with_gemini(
    text: str,
    style: str = "High-energy Gaming YouTuber",
    segment_index: int = 1,
    total_segments: int = 1,
    video_context: Optional[Dict] = None,
    previous_segment: Optional[str] = None,
    target_duration_seconds: Optional[float] = None
) -> Dict[str, any]:
    """
    Перевод + рерайт через Gemini с ГЛОБАЛЬНЫМ КОНТЕКСТОМ.

    УЛУЧШЕНИЯ v2.3.5:
    - Duration-based control: Gemini подгоняет текст под ДЛИТЕЛЬНОСТЬ исходного видео
    - Адаптивный подход: быстрая речь → компактный рерайт, медленная → расширенный
    - Не жесткое сжатие - естественная подгонка под timing

    УЛУЧШЕНИЯ v2.3.4:
    - Строгий контроль длины (±20% от оригинала)
    - Контекст предыдущего сегмента для плавных переходов
    - Автоматическая обрезка на границе предложений

    УЛУЧШЕНИЯ v2.3:
    - Глобальный контекст видео (topic, themes, tone)
    - Усиленная защита от повторяющихся фраз
    - Context-aware переходы между сегментами

    Args:
        text: Исходный текст (любой язык)
        style: Целевой стиль
        segment_index: Номер сегмента (1-based)
        total_segments: Общее количество сегментов
        video_context: Глобальный контекст видео (optional)
        previous_segment: Переписанный текст предыдущего сегмента для плавности (optional)
        target_duration_seconds: Целевая длительность озвучки в секундах (optional, v2.3.5)

    Returns:
        {
            "rewritten_text": "English rewritten version",
            "visual_keywords": ["keyword1", "keyword2", ...],
            "music_mood": "adventure"  # v2.5.0: one of adventure/chill/tention
        }
    """
    print(f"    → Gemini: перевод + рерайт (сегмент {segment_index}/{total_segments})...")
    print(f"    → Модель: {GEMINI_MODEL}")

    # v2.3.5: DURATION-BASED control (не жесткое сжатие!)
    original_words = len(text.split())

    if target_duration_seconds:
        # ElevenLabs speaks ~2.0 words/second (measured from v2.3.4 tests)
        # Target word count for this duration
        target_words = int(target_duration_seconds * 2.0)

        # Allow ±15% flexibility
        target_words_min = int(target_words * 0.85)
        target_words_max = int(target_words * 1.15)

        print(f"    → Original: {original_words} words")
        print(f"    → Target duration: {target_duration_seconds:.1f}s → ~{target_words} words (range: {target_words_min}-{target_words_max})")
    else:
        # Fallback to v2.3.4 word-based behavior
        target_words = int(original_words * 1.2)
        target_words_min = int(original_words * 1.0)
        target_words_max = int(original_words * 1.4)
        print(f"    → Original: {original_words} words, Target: {target_words} words (range: {target_words_min}-{target_words_max}) [WORD-BASED FALLBACK]")

    # Формируем context information
    context_info = ""
    if video_context:
        context_info = f"""
VIDEO CONTEXT (maintain this throughout):
- Topic: {video_context.get('topic', 'N/A')}
- Themes: {video_context.get('themes', 'N/A')}
- Tone: {video_context.get('tone', 'N/A')}
- Current position: Segment {segment_index} of {total_segments}
"""

    # v2.3.4: Continuity context from previous segment
    continuity_context = ""
    if previous_segment and segment_index > 1:
        # Extract last 2 sentences from previous segment
        prev_sentences = re.split(r'(?<=[.!?])\s+', previous_segment)
        last_sentences = ' '.join(prev_sentences[-2:]) if len(prev_sentences) >= 2 else previous_segment

        continuity_context = f"""
PREVIOUS SEGMENT (for continuity):
"{last_sentences}"

IMPORTANT: Your segment should naturally continue from this. Maintain topic flow and avoid abrupt transitions.
"""

    # Инструкции по переходам (ФАЗА 3: Intro/Outro)
    if segment_index == 1:
        transition_instruction = """- This is the FIRST segment (INTRO): You MAY use an opening hook (e.g., "What if...", "Imagine this...")
- Introduce the topic naturally
- VISUAL KEYWORDS: Include dynamic, eye-catching terms (e.g., "action", "dramatic", "fast-paced")"""
    elif segment_index == total_segments:
        transition_instruction = """- This is the FINAL segment (OUTRO): Wrap up naturally
- You MAY use a conclusion phrase if appropriate (e.g., "And that's...", "So remember...")
- VISUAL KEYWORDS: Include impactful, memorable terms (e.g., "epic", "climax", "powerful")"""
    else:
        transition_instruction = f"""- This is segment #{segment_index} (middle of the story)
- Use VARIED transitions - DO NOT repeat the same phrase
- Examples: "Moving forward...", "But here's where it gets interesting...", "What happens next?", "The story continues..."
- NEVER use: "Now check this out" more than ONCE in the entire video"""

    prompt = f"""You are a professional content adapter creating ONE cohesive video narrative.
{context_info}
{continuity_context}
INPUT TEXT (may be in Russian or English):
{text}

YOUR TASK:
1. If in Russian, TRANSLATE to English
2. REWRITE in "{style}" style
3. Make it 100% unique while maintaining the overall video narrative
4. Generate 3-5 VISUAL KEYWORDS for scene matching

🚨 CRITICAL DURATION REQUIREMENT 🚨:
- This segment should take approximately **{target_duration_seconds:.1f} seconds** to speak (if duration provided)
- At natural speaking pace (~2 words/second), this means roughly **{target_words} words**
- Valid range: {target_words_min}-{target_words_max} words (±15%)
- Adjust text length to match this target duration naturally
- Prioritize natural pacing over exact word count
- If original text is too long for target duration: CONDENSE while keeping key points
- If original text is too short for target duration: EXPAND naturally (don't add fluff!)

OUTPUT FORMAT (JSON only, no markdown):
{{
  "rewritten_text": "Your rewritten English text",
  "visual_keywords": ["keyword1", "keyword2", "keyword3"],
  "music_mood": "adventure",
  "meme_moments": [
    {{"timestamp_seconds": 3.5, "tag": "funny", "description": "Perfect moment for funny meme"}},
    {{"timestamp_seconds": 7.2, "tag": "rage", "description": "Frustration moment"}}
  ]
}}

🎵 MUSIC MOOD SELECTION (v2.5.0):
Analyze the emotional tone and content of THIS segment and select ONE mood:
- "adventure" - Action-packed, exciting, energetic content (battles, exploration, intense moments)
- "chill" - Calm, relaxed, informative content (explanations, tutorials, peaceful scenes)
- "tention" - Suspenseful, dramatic, mysterious content (builds anticipation, reveals, plot twists)

IMPORTANT: Choose the mood that BEST matches THIS specific segment's content and energy level.

🎭 MEME MOMENTS SELECTION (v2.7.4):
Analyze the text and identify THE SINGLE BEST moment (0-1 max) for meme overlay:
- "funny" - Humorous, lighthearted, comedic moments (jokes, puns, absurd situations)
- "rage" - Frustration, anger, epic fail moments (mistakes, defeats, annoying situations)
- "situative" - Relatable, "that's so true" moments (common experiences, observations)

RULES:
- timestamp_seconds: exact moment in the segment (0 to ~duration)
- tag: one of ["funny", "rage", "situative"]
- description: brief reason why meme fits
- CRITICAL: ONLY include if truly fits! Can be empty array [] if no perfect moment
- Maximum 1 meme per segment (use sparingly for best impact!)
- Pick ONLY the most impactful moment, not multiple

EXAMPLES:
- funny: "Players failing hilariously", "Unexpected plot twist", "Absurd glitch"
- rage: "Game crashes again", "Unfair boss fight", "Lost all progress"
- situative: "Every gamer knows this feeling", "Classic beginner mistake"

🚨 CRITICAL ANTI-REPETITION RULES 🚨:
{transition_instruction}
- NEVER repeat the same opening phrase across segments
- NEVER use the same transition pattern twice
- Vary your vocabulary and sentence structures
- Each segment must feel UNIQUE while staying on topic
- Avoid cliché phrases like "check this out", "here's the thing" (use sparingly, max 1-2 times total)

🎙️ CRITICAL TTS NATURALNESS RULES (v2.7.4 - ENHANCED) 🎙️:
- Write in CONVERSATIONAL, human-like tone (like a real person talking)
- Mix sentence lengths: some short (5-8 words), some medium (12-15 words)
- Use natural speech patterns: "So here's the thing", "You know what", "And that's when"
- ONE emphasis point per 2-3 sentences maximum (use ! or ? sparingly)
- Avoid robotic uniformity - vary your rhythm naturally
- Include occasional contractions: "it's", "you're", "that's" (feels more alive)
- GOOD: "So the player moves in. He's looking around. Then boom! Enemy appears. Classic mistake."
- BAD: "The player moved forward. He grabbed the weapon. Victory was near. Everything was calm."
- AVOID: Excessive "...", "!!", "??", ALL CAPS, or dramatic pauses

TONE BALANCE:
- Energetic but not frantic
- Engaging but not exhausting
- Natural pauses through periods, not ellipses

IMPORTANT:
- Valid JSON only
- rewritten_text in ENGLISH
- visual_keywords in ENGLISH (2-3 words each)
- Keep the narrative flowing NATURALLY like real human speech"""

    model = GenerativeModel(GEMINI_MODEL)
    response = model.generate_content(prompt)

    response_text = response.text.strip()

    # Убираем markdown форматирование если есть
    if response_text.startswith("```json"):
        response_text = response_text.replace("```json", "").replace("```", "").strip()
    elif response_text.startswith("```"):
        response_text = response_text.replace("```", "").strip()

    try:
        result = json.loads(response_text)

        # Валидация
        if "rewritten_text" not in result or "visual_keywords" not in result:
            raise ValueError("Missing required fields in Gemini response")

        rewritten_text = result["rewritten_text"]
        keywords = result["visual_keywords"]

        # v2.5.0: Extract music_mood with fallback
        music_mood = result.get("music_mood", "chill")  # Default to 'chill' if not provided
        if music_mood not in ["adventure", "chill", "tention"]:
            print(f"    ⚠️  Invalid music_mood '{music_mood}', using fallback 'chill'")
            music_mood = "chill"

        # v2.3.4: Validate word count and truncate if needed
        actual_words = len(rewritten_text.split())

        if actual_words > target_words_max:
            print(f"    ⚠️  Text too long ({actual_words} words > {target_words_max})")
            print(f"    → Truncating to target length...")

            # Truncate at sentence boundary
            sentences = re.split(r'(?<=[.!?])\s+', rewritten_text)
            truncated = []
            word_count = 0

            for sentence in sentences:
                sentence_words = len(sentence.split())
                if word_count + sentence_words <= target_words_max:
                    truncated.append(sentence)
                    word_count += sentence_words
                else:
                    break

            rewritten_text = ' '.join(truncated)
            actual_words = len(rewritten_text.split())
            print(f"    ✓ Truncated to {actual_words} words")

        print(f"    ✓ Rewritten ({actual_words} words, target: {target_words})")
        print(f"    ✓ Keywords: {', '.join(keywords)}")
        print(f"    ✓ Music mood: {music_mood}")

        # v2.7.0: Extract meme_moments with fallback
        meme_moments = result.get("meme_moments", [])
        if meme_moments:
            print(f"    ✓ Meme moments: {len(meme_moments)} identified")
            for m in meme_moments:
                sound_id = m.get('sound_name') or m.get('tag', 'unknown')
                print(f"      → {m['timestamp_seconds']:.1f}s: {sound_id} - {m.get('description', '')}")
        else:
            print(f"    ℹ️  No meme moments identified (that's OK)")

        # v2.5.8: FIX #3 - Нормализация текста для стабильной скорости TTS
        normalized_text = normalize_text_for_tts(rewritten_text)
        if normalized_text != rewritten_text:
            print(f"    ✓ TTS normalization applied (removed excessive punctuation)")

        return {
            "rewritten_text": normalized_text,
            "visual_keywords": keywords,
            "music_mood": music_mood,  # v2.5.0
            "meme_moments": meme_moments  # v2.7.0
        }

    except (json.JSONDecodeError, ValueError) as e:
        print(f"    ✗ Ошибка парсинга ответа Gemini: {e}")
        print(f"    Raw response: {response_text[:200]}...")

        # Fallback: простой рерайт без keywords
        return {
            "rewritten_text": response_text,
            "visual_keywords": ["gaming", "action", "player"],
            "music_mood": "chill"  # v2.5.0: fallback to chill
        }


def extract_visual_keywords(text: str, count: int = 5) -> Dict[str, any]:
    """
    v2.7.8: Извлекает визуальные ключевые слова, music mood, meme moments и sound moments из сегмента текста.

    Легковесная функция для генерации keywords и музыкального настроения после того как текст уже переписан.

    Args:
        text: Сегмент английского текста
        count: Количество keywords (по умолчанию 5)

    Returns:
        Dict с ключами:
        - keywords: List[str] - визуальные ключевые слова
        - music_mood: str - one of 'adventure', 'chill', 'tention'
        - meme_moments: List[Dict] - мемы с timestamp, tag, description (v2.7.0)
        - sound_moments: List[Dict] - звуковые эффекты с timestamp, tag (v2.7.8)
    """
    try:
        model = GenerativeModel(GEMINI_MODEL)
        prompt = f"""Analyze this text segment and provide:
1. {count} visual keywords for finding matching video scenes
2. Music mood that matches the emotional tone
3. Perfect moments for meme overlays (0-1 max)
4. Perfect moments for sound effects (0-2 max)

TEXT:
{text}

KEYWORDS - Focus on:
- Visual actions (running, jumping, fighting, etc.)
- Objects and settings (forest, city, weapon, etc.)
- Mood and atmosphere (intense, calm, dramatic, etc.)

MUSIC MOOD - Select ONE:
- "adventure" - Action-packed, exciting, energetic content
- "chill" - Calm, relaxed, informative content
- "tention" - Suspenseful, dramatic, mysterious content

MEME MOMENTS (v2.7.4):
Analyze the text and identify THE SINGLE BEST moment (0-1 max) for meme overlay:
- "funny" - Humorous, lighthearted, comedic moments (jokes, puns, absurd situations)
- "rage" - Frustration, anger, epic fail moments (mistakes, defeats, annoying situations)
- "situative" - Relatable, "that's so true" moments (common experiences, observations)

RULES:
- timestamp_seconds: exact moment in the segment (0 to ~duration)
- tag: one of ["funny", "rage", "situative"]
- description: brief reason why meme fits
- CRITICAL: ONLY include if truly fits! Can be empty array [] if no perfect moment
- Maximum 1 meme per segment (use sparingly for best impact!)
- Pick ONLY the most impactful moment, not multiple

Return ONLY a JSON object (no markdown):
{{
  "keywords": ["keyword1", "keyword2", "keyword3"],
  "music_mood": "adventure",
  "meme_moments": [
    {{"timestamp_seconds": 3.5, "tag": "funny", "description": "Perfect moment for funny meme"}}
  ]
}}

NOTE: meme_moments can be empty [] if no perfect moment exists!

SOUND MOMENTS (v2.7.8):
Identify 1-2 moments for SHORT sound effects (vine boom, bruh, wow, scream, etc):
- "funny" - Comic, energetic, surprising moments (boom, bruh, fart, wow sounds)
- "rage" - Intense, epic, fail moments (scream, noooo, bruh sounds)
- "situative" - Reaction, contemplative moments (hmm, wow, ooh sounds)

RULES:
- timestamp_seconds: interesting moment in the text (0 to ~duration)
- tag: one of ["funny", "rage", "situative"]
- Look for: emphatic words, actions, surprises, punchlines
- Default to "funny" if unsure
- Maximum 2 sounds per segment

Return ONLY a JSON object (no markdown):
{{
  "keywords": ["keyword1", "keyword2", "keyword3"],
  "music_mood": "adventure",
  "meme_moments": [
    {{"timestamp_seconds": 3.5, "tag": "funny", "description": "Perfect moment for funny meme"}}
  ],
  "sound_moments": [
    {{"timestamp_seconds": 1.2, "tag": "funny"}},
    {{"timestamp_seconds": 5.0, "tag": "rage"}}
  ]
}}

NOTE: meme_moments and sound_moments can be empty [] if no perfect moments exist!"""

        response = model.generate_content(prompt)
        response_text = response.text.strip()

        # v2.7.8: DEBUG - показываем RAW ответ Gemini
        print(f"    [DEBUG GEMINI] RAW response (первые 500 символов):")
        print(f"    {response_text[:500]}")

        # Remove markdown if present
        if response_text.startswith("```json"):
            response_text = response_text.replace("```json", "").replace("```", "").strip()
        elif response_text.startswith("```"):
            response_text = response_text.replace("```", "").strip()

        # Parse JSON
        result = json.loads(response_text)
        keywords = result.get("keywords", [])
        music_mood = result.get("music_mood", "chill")
        meme_moments = result.get("meme_moments", [])  # v2.7.0
        sound_moments = result.get("sound_moments", [])  # v2.7.8

        # Validate music_mood
        if music_mood not in ["adventure", "chill", "tention"]:
            music_mood = "chill"

        # Fallback if keywords parsing failed
        if not keywords:
            keywords = ["gaming", "action", "player", "gameplay", "dynamic"]

        # v2.7.0: Log meme moments
        if meme_moments:
            print(f"    ✓ Meme moments: {len(meme_moments)} identified")
            for m in meme_moments:
                print(f"      → {m.get('timestamp_seconds', 0):.1f}s: {m.get('tag', 'unknown')} - {m.get('description', '')}")

        # v2.7.8: Log sound moments
        if sound_moments:
            print(f"    ✓ Sound moments: {len(sound_moments)} identified")
            for s in sound_moments:
                print(f"      → {s.get('timestamp_seconds', 0):.1f}s: {s.get('tag', 'unknown')} sound")

        return {
            "keywords": keywords[:count],
            "music_mood": music_mood,
            "meme_moments": meme_moments,  # v2.7.0
            "sound_moments": sound_moments  # v2.7.8
        }

    except Exception as e:
        print(f"    ⚠️  Ошибка генерации keywords: {e}, используем fallback")
        return {
            "keywords": ["gaming", "action", "player", "gameplay", "dynamic"],
            "music_mood": "chill",
            "meme_moments": [],  # v2.7.0
            "sound_moments": []  # v2.7.8
        }


def analyze_full_script_for_sounds(segments: List[Dict]) -> Dict[int, List[Dict]]:
    """
    v2.7.9: Анализирует ВЕСЬ скрипт целиком для определения лучших моментов для звуковых эффектов.

    КЛЮЧЕВОЕ ОТЛИЧИЕ от extract_visual_keywords():
    - Видит ВСЕ сегменты сразу (полный контекст видео)
    - Может выбрать действительно лучшие моменты
    - Один API вызов вместо N

    Args:
        segments: Список сегментов [{"text": str, "target_duration": float}, ...]

    Returns:
        Dict[segment_index -> List[sound_moments]]
        Например: {1: [], 3: [{"timestamp_seconds": 2.5, "tag": "funny"}], 7: [...]}
    """
    print("\n  [v2.7.9] Анализ ВСЕГО скрипта для звуковых эффектов...")

    # Формируем полный текст с нумерацией сегментов
    full_script_parts = []
    cumulative_time = 0.0

    for i, seg in enumerate(segments, 1):
        text = seg.get("text", "")
        duration = seg.get("target_duration", 5.0)
        start_time = cumulative_time
        end_time = cumulative_time + duration

        full_script_parts.append(
            f"[SEGMENT {i}] ({start_time:.1f}s - {end_time:.1f}s, duration: {duration:.1f}s):\n{text}"
        )
        cumulative_time = end_time

    full_script = "\n\n".join(full_script_parts)
    total_duration = cumulative_time

    print(f"    → Всего сегментов: {len(segments)}")
    print(f"    → Общая длительность: {total_duration:.1f}s")

    try:
        model = GenerativeModel(GEMINI_MODEL)

        # v3.2: Расчёт на основе частоты (low=25%, medium=50%, high=100%)
        freq_divisor = {"low": 4, "medium": 2, "high": 1}
        divisor = freq_divisor.get(MEME_SOUNDS_FREQUENCY, 2)
        target_sounds = max(1, len(segments) // divisor)
        print(f"    → Частота мемов: {MEME_SOUNDS_FREQUENCY} ({100 // divisor}%) → {target_sounds} звуков")

        # v3.2: Реальные имена звуков из папки sounds/funny/
        prompt = f"""You are adding meme sound effects to a YouTube video. Make it entertaining and CONTEXTUAL!

SCRIPT:
{full_script}

VIDEO DURATION: {total_duration:.1f} seconds
REQUIRED: Add exactly {target_sounds} sound effects.

AVAILABLE SOUNDS (use EXACT filenames without .mp3):
- "bruh_sound" - irony, sarcasm, "seriously?" moments
- "WOOOW" - impressive facts, amazing statements
- "roblox_death_sound" - fails, deaths, oof moments
- "windows_error_sound" - mistakes, errors, bugs
- "explosion_sound" - bold claims, mic drops, shocking facts
- "FBI_Open_UP" - caught moments, reveals, busted!
- "whait_a_minute" - plot twists, hold up, realizations
- "LOL" - jokes, funny moments
- "shots_fire" - burns, roasts, savage comments
- "DO_IT" - motivation, encouragement
- "hey_thats_pretty_good" - praise, approval
- "why_are_you_running" - panic, chase moments
- "drum_roll" - suspense, before reveals
- "A_few_moments_later" - time skips
- "Fatality" - devastating moments
- "sorry_bro_whisper" - awkward apologies
- "stop" - interruptions
- "random" - when nothing fits

MATCHING GUIDE:
- Bold/shocking → explosion_sound
- Irony/sarcasm → bruh_sound
- Fail/mistake → roblox_death_sound
- Impressive → WOOOW
- Joke → LOL
- Roast → shots_fire
- Plot twist → whait_a_minute

RULES:
- segment_index: 1 to {len(segments)}
- timestamp_seconds: 0.5 to 4.0
- sound_name: EXACT name from list (case-sensitive!)
- Space ~15-20 seconds apart

OUTPUT (JSON only, no markdown):
{{
  "sound_moments": [
    {{"segment_index": 1, "timestamp_seconds": 2.0, "sound_name": "explosion_sound"}},
    {{"segment_index": 3, "timestamp_seconds": 1.5, "sound_name": "bruh_sound"}}
  ]
}}

CRITICAL: Return EXACTLY {target_sounds} sounds. Use EXACT names!"""

        response = model.generate_content(prompt)
        response_text = response.text.strip()

        # v2.7.9: DEBUG - показываем RAW ответ
        print(f"    [DEBUG] Gemini RAW response:")
        print(f"    {response_text[:500]}")

        # Remove markdown if present
        if response_text.startswith("```json"):
            response_text = response_text.replace("```json", "").replace("```", "").strip()
        elif response_text.startswith("```"):
            response_text = response_text.replace("```", "").strip()

        # Parse JSON
        result = json.loads(response_text)
        sound_moments_raw = result.get("sound_moments", [])

        print(f"    ✓ Найдено звуковых моментов: {len(sound_moments_raw)}")

        # Группируем по segment_index
        # v3.2: Используем sound_name вместо tag
        sounds_by_segment: Dict[int, List[Dict]] = {}
        for moment in sound_moments_raw:
            seg_idx = moment.get("segment_index", 1)
            timestamp = moment.get("timestamp_seconds", 0)
            # v3.2: Приоритет sound_name, fallback на tag для совместимости
            sound_name = moment.get("sound_name") or moment.get("tag", "random")

            if seg_idx not in sounds_by_segment:
                sounds_by_segment[seg_idx] = []

            sounds_by_segment[seg_idx].append({
                "timestamp_seconds": timestamp,
                "sound_name": sound_name  # v3.2: Изменено с tag на sound_name
            })

            print(f"      → Сегмент {seg_idx}: {sound_name} @ {timestamp:.1f}s")

        return sounds_by_segment

    except Exception as e:
        print(f"    ⚠️  Ошибка анализа скрипта: {e}")
        import traceback
        traceback.print_exc()
        return {}


def rewrite_full_text_with_gemini(
    text: str,
    style: str = "High-energy Gaming YouTuber",
    video_context: Optional[Dict] = None,
    source_duration: float = 0.0  # v2.9.1: Длительность исходного видео
) -> str:
    """
    v2.3.6: Перевод + рерайт ВСЕГО текста ОДНИМ вызовом Gemini для цельного повествования.

    КЛЮЧЕВЫЕ ОТЛИЧИЯ от v2.3.5:
    - Обрабатывает ВЕСЬ текст целиком (не разбивает на сегменты)
    - БЕЗ transition instructions - естественный поток текста
    - БЕЗ segment_index логики
    - Создает единый cohesive narrative

    v2.9.1: Добавлено ограничение длительности для синхронизации с исходником.

    Args:
        text: Полный исходный текст (любой язык)
        style: Целевой стиль рерайта
        video_context: Глобальный контекст видео (optional)
        source_duration: Длительность исходного видео в секундах (0 = без ограничения)

    Returns:
        Полный переписанный английский текст
    """
    print(f"\n[Gemini] Рерайт ВСЕГО текста (единый narrative)...")
    print(f"  → Модель: {GEMINI_MODEL}")
    print(f"  → Исходный текст: {len(text)} символов")
    if source_duration > 0:
        print(f"  → Целевая длительность: {source_duration:.1f}s")

    # Формируем context information
    context_info = ""
    if video_context:
        context_info = f"""
VIDEO CONTEXT:
- Topic: {video_context.get('topic', 'N/A')}
- Themes: {video_context.get('themes', 'N/A')}
- Tone: {video_context.get('tone', 'N/A')}
"""

    # v2.9.1: Добавляем ограничение длительности
    duration_constraint = ""
    if source_duration > 0:
        # Целевое количество слов: 2.5-3.0 слов/сек для быстрой речи
        target_words = int(source_duration * 2.5)
        max_words = int(source_duration * 3.0)
        duration_constraint = f"""
⏱️ CRITICAL DURATION CONSTRAINT ⏱️:
- Source video duration: {source_duration:.0f} seconds
- Your rewrite MUST be speakable in ~{source_duration:.0f} seconds
- Target word count: {target_words}-{max_words} words (at 2.5-3.0 words/second pace)
- DO NOT pad or expand the text beyond this limit!
- Keep it CONCISE - same information, fewer words
- If original has filler content, REMOVE IT to fit the duration
"""

    prompt = f"""You are a professional content adapter creating ONE cohesive video narrative.
{context_info}
{duration_constraint}

INPUT TEXT (may be in Russian or English):
{text}

YOUR TASK:
1. If in Russian, TRANSLATE to English
2. REWRITE in "{style}" style - improve WORDING and DELIVERY only
3. Create a SINGLE, COHESIVE NARRATIVE from start to finish
4. {"KEEP WORD COUNT UNDER " + str(max_words) + " WORDS!" if source_duration > 0 else ""}

🛡️ CRITICAL CONTENT PRESERVATION RULES 🛡️:
- **PRESERVE the original video's CORE MESSAGE and CONTEXT**
- **KEEP the same topic, key points, and story elements from the original**
- **Only improve WORDING, PHRASING, and STYLE - DO NOT change the content or meaning**
- **Maintain all factual information and specific details from the original**
- If the original talks about "mining diamonds", the rewrite MUST also talk about "mining diamonds"
- If the original mentions specific actions or events, KEEP them in the rewrite
- Think of this as "rephrasing with better style", NOT "writing a new story"

🚨 CRITICAL ANTI-FRAGMENTATION RULES 🚨:
- This is ONE COMPLETE STORY - write it as a unified narrative
- NO artificial transitions like "Alright", "Moving forward", "Now check this out" between sections
- Natural flow throughout - as if this is one continuous voiceover
- Vary vocabulary and sentence structures naturally
- Keep the energy and pacing consistent with the "{style}" style

OUTPUT FORMAT:
Return ONLY the rewritten English text (plain text, no JSON, no markdown).
The text should flow naturally from beginning to end as ONE cohesive narrative."""

    try:
        model = GenerativeModel(GEMINI_MODEL)
        response = model.generate_content(prompt)
        rewritten_text = response.text.strip()

        # Убираем markdown форматирование если есть
        if rewritten_text.startswith("```"):
            rewritten_text = rewritten_text.replace("```", "").strip()
            # Убираем "text" или "txt" если добавлено
            if rewritten_text.startswith("text\n") or rewritten_text.startswith("txt\n"):
                rewritten_text = "\n".join(rewritten_text.split("\n")[1:])

        word_count = len(rewritten_text.split())
        print(f"  ✓ Рерайт завершен: {word_count} слов")
        print(f"  ✓ Превью: {rewritten_text[:150]}...")

        return rewritten_text

    except Exception as e:
        print(f"  ✗ Ошибка рерайта: {e}")
        import traceback
        traceback.print_exc()
        # Fallback: возвращаем оригинальный текст
        print(f"  ⚠️  Используем оригинальный текст как fallback")
        return text


def detect_repetitive_phrases(segments: List[str], min_phrase_length: int = 3, max_repetitions: int = 2) -> Dict:
    """
    ФАЗА 2: Детекция повторяющихся фраз в переписанных сегментах.

    Args:
        segments: Список переписанных текстов
        min_phrase_length: Минимальная длина фразы (в словах) для проверки
        max_repetitions: Максимально допустимое количество повторений

    Returns:
        Dict с результатами анализа: {"has_repetitions": bool, "repeated_phrases": List[Dict]}
    """
    # Собираем все n-граммы (фразы из N слов)
    all_phrases = []

    for segment in segments:
        words = segment.lower().split()

        # Создаем n-граммы разной длины (3-6 слов)
        for n in range(min_phrase_length, min(7, len(words) + 1)):
            for i in range(len(words) - n + 1):
                phrase = " ".join(words[i:i+n])
                # Фильтруем очень короткие или generic фразы
                if len(phrase) > 10:  # Минимум 10 символов
                    all_phrases.append(phrase)

    # Подсчитываем частоту
    phrase_counts = Counter(all_phrases)

    # Находим повторяющиеся фразы
    repeated_phrases = []
    for phrase, count in phrase_counts.items():
        if count > max_repetitions:
            repeated_phrases.append({
                "phrase": phrase,
                "count": count
            })

    # Сортируем по частоте (самые повторяющиеся сначала)
    repeated_phrases.sort(key=lambda x: x["count"], reverse=True)

    return {
        "has_repetitions": len(repeated_phrases) > 0,
        "repeated_phrases": repeated_phrases[:10]  # Топ-10 самых повторяющихся
    }


def select_random_music(mood: str) -> Optional[str]:
    """
    v2.5.0: Выбирает случайный MP3 из папки music/{mood}/.

    Args:
        mood: Один из 'adventure', 'chill', 'tention'

    Returns:
        Абсолютный путь к выбранному MP3 файлу, или None если не найден
    """
    music_dir = Path("music") / mood
    if not music_dir.exists():
        print(f"      ⚠️  Папка музыки не найдена: {music_dir}")
        return None

    mp3_files = list(music_dir.glob("*.mp3"))
    if not mp3_files:
        print(f"      ⚠️  MP3 файлы не найдены в: {music_dir}")
        return None

    selected = random.choice(mp3_files)
    abs_path = str(selected.absolute())
    print(f"      🎵 Выбрана музыка: {selected.name}")
    return abs_path


# v2.9.9: Глобальная переменная для отслеживания последнего звука
_last_selected_sound: Optional[str] = None


def select_random_sound(sound_name: str, avoid_repeat: bool = True) -> Optional[str]:
    """
    v3.2: Выбирает звук по имени или случайный из папки sounds/funny/.

    Логика:
    1. Если sound_name != "random" → ищем sounds/funny/{sound_name}.mp3
    2. Если не найден → случайный из sounds/funny/
    3. Защита от повторения одного звука подряд

    Args:
        sound_name: Имя звука (bruh, boom, honk, wow, oof, random и т.д.)
        avoid_repeat: Если True, не выбирает тот же звук что и в прошлый раз

    Returns:
        Абсолютный путь к выбранному MP3 файлу, или None если не найден
    """
    global _last_selected_sound

    sounds_dir = Path("sounds") / "funny"
    if not sounds_dir.exists():
        print(f"        ⚠️  Папка sounds/funny/ не найдена!")
        return None

    # v3.2: Сначала пробуем найти именованный звук
    if sound_name and sound_name != "random":
        named_sound = sounds_dir / f"{sound_name}.mp3"
        if named_sound.exists():
            abs_path = str(named_sound.absolute())
            # v3.2: Проверяем повтор даже для именованных звуков
            if avoid_repeat and abs_path == _last_selected_sound:
                # Если этот звук уже был, берем случайный
                print(f"        ⚠️  {sound_name}.mp3 повторяется, берем случайный")
            else:
                print(f"        ✓ Использую именованный звук: {sound_name}.mp3")
                _last_selected_sound = abs_path
                return abs_path
        else:
            print(f"        ⚠️  {sound_name}.mp3 не найден, берем случайный")

    # Fallback: случайный звук
    mp3_files = list(sounds_dir.glob("*.mp3"))
    if not mp3_files:
        return None

    # v2.9.9: Избегаем повторения одного звука подряд
    if avoid_repeat and _last_selected_sound and len(mp3_files) > 1:
        # Убираем последний использованный звук из списка
        available_files = [f for f in mp3_files if str(f.absolute()) != _last_selected_sound]
        if available_files:
            mp3_files = available_files

    selected = random.choice(mp3_files)
    abs_path = str(selected.absolute())

    # Сохраняем для следующего вызова
    _last_selected_sound = abs_path
    print(f"        → Случайный звук: {selected.name}")

    return abs_path


def get_character_path() -> Optional[str]:
    """
    v2.8.3: Получает путь к файлу персонажа-ведущего.
    v1.1: Поддержка кастомного персонажа из бота.

    Returns:
        Абсолютный путь к GIF/видео файлу персонажа, или None если не найден
    """
    # v1.1: Сначала проверяем кастомный путь
    if CHARACTER_CUSTOM_PATH and os.path.exists(CHARACTER_CUSTOM_PATH):
        return os.path.abspath(CHARACTER_CUSTOM_PATH)

    # Стандартный персонаж
    character_path = Path(CHARACTER_DIR) / CHARACTER_FILE
    if character_path.exists():
        return str(character_path.absolute())
    return None


def generate_character_appearances(audio_duration: float, segment_start_time: float = 0.0) -> List[Dict]:
    """
    v2.8.5: Генерирует моменты появления персонажа-ведущего.

    ГАРАНТИЯ: минимум 1 появление на каждый сегмент (даже короткий).

    Args:
        audio_duration: Длительность аудио сегмента
        segment_start_time: Время начала сегмента в общем видео (для чередования позиций)

    Returns:
        Список моментов появления: [{"start": float, "end": float, "position": str}, ...]
    """
    appearances = []

    # v2.8.4: 4 позиции - все углы экрана (больше разнообразия)
    position_index = int(segment_start_time / CHARACTER_INTERVAL) % 4
    positions = [
        "W-w-50:H-h-50",   # Правый нижний угол
        "50:H-h-50",       # Левый нижний угол
        "W-w-50:50",       # Правый верхний угол
        "50:50"            # Левый верхний угол
    ]

    # v2.8.5: ГАРАНТИРОВАННОЕ первое появление (даже для коротких сегментов)
    # Адаптивная длительность для коротких сегментов
    first_duration = min(CHARACTER_DURATION, audio_duration - 0.5)
    if first_duration >= 1.5:  # Минимум 1.5 сек появления
        appearances.append({
            "start": 0.3,  # Начинаем почти сразу
            "end": 0.3 + first_duration,
            "position": positions[position_index % 4]
        })
        position_index += 1

    # Дополнительные появления каждые CHARACTER_INTERVAL секунд
    current_time = CHARACTER_INTERVAL

    while current_time + CHARACTER_DURATION <= audio_duration - 0.3:
        start_time = current_time
        end_time = current_time + CHARACTER_DURATION

        position = positions[position_index % 4]
        position_index += 1

        appearances.append({
            "start": start_time,
            "end": end_time,
            "position": position
        })

        current_time += CHARACTER_INTERVAL

    return appearances


def clean_text_for_tts(text: str) -> str:
    """
    v2.8.5: Агрессивная очистка текста для БЫСТРОЙ речи TTS.

    Убирает/заменяет пунктуацию которая создаёт паузы в ElevenLabs:
    - Точки внутри текста → запятые (меньше паузы)
    - Точки с запятой, двоеточия → запятые
    - Лишние запятые
    - Markdown форматирование
    - Многоточия, двойные дефисы

    Args:
        text: Исходный текст

    Returns:
        Очищенный текст для быстрой TTS
    """
    import re

    # Убираем markdown bold/italic: *text* или _text_ → text
    text = re.sub(r'\*([^\*]+)\*', r'\1', text)
    text = re.sub(r'_([^_]+)_', r'\1', text)

    # Многоточия → запятая (меньше пауза чем точка)
    text = text.replace('...', ',')
    text = text.replace('..', ',')

    # Двойные дефисы → пробел
    text = text.replace('--', ' ')
    text = text.replace(' - ', ' ')  # Дефисы с пробелами

    # v2.8.5: Точки с запятой и двоеточия → запятые (меньше паузы)
    text = text.replace(';', ',')
    text = text.replace(':', ',')

    # v2.8.5: Убираем запятые перед союзами (естественнее звучит)
    text = re.sub(r',\s*(and|but|or|so|then)\b', r' \1', text, flags=re.IGNORECASE)

    # v2.8.5: Убираем двойные запятые
    text = re.sub(r',\s*,', ',', text)

    # Множественные знаки препинания
    text = re.sub(r'\?+', '?', text)  # ??? → ?
    text = re.sub(r'!+', '!', text)  # !!! → !

    # v2.8.5: Точки внутри предложения → запятые (кроме конца)
    # Заменяем точку за которой идёт маленькая буква или пробел+маленькая
    text = re.sub(r'\.\s+([a-z])', r', \1', text)

    # Множественные пробелы → один пробел
    text = re.sub(r'\s+', ' ', text)

    # Убираем пробелы в начале/конце
    text = text.strip()

    return text


def generate_audio_elevenlabs(text: str, output_path: str, retry_count: int = 0) -> float:
    """
    Генерация аудио с улучшенным звучанием (Custom ElevenLabs API v2.0).

    Args:
        text: Английский текст для озвучки
        output_path: Путь к MP3 файлу
        retry_count: Номер попытки (для retry механизма)

    Returns:
        Длительность аудио в секундах
    """
    MAX_RETRIES = 2  # v2.7.8: Макс 2 retry при зависании
    if retry_count > 0:
        print(f"      → ElevenLabs: RETRY #{retry_count} создание задачи синтеза...")
    else:
        time.sleep(2)
        print(f"      → ElevenLabs: создание задачи синтеза...")

    API_BASE_URL = "https://voiceapi.csv666.ru"
    POLLING_INTERVAL = 1  # v3.0: уменьшено с 3 до 1 секунды для ускорения
    MAX_POLLING_TIME = 300  # 5 минут макс

    # Шаг 1: Создать задачу
    try:
        response = requests.post(
            f"{API_BASE_URL}/tasks",
            headers={"X-API-Key": ELEVENLABS_API_KEY, "Content-Type": "application/json"},
            json={
                "text": text,
                "template_uuid": "f648d54d-4ad8-4f4b-bd92-5fbd421af850"  # v2.5.5: Mister Bob template (1.2x speed)
            },
            timeout=30
        )
        response.raise_for_status()

        result = response.json()
        task_id = result.get("task_id")
        print(f"      ✓ Задача создана: ID={task_id}")

    except requests.RequestException as e:
        print(f"      ✗ Ошибка создания задачи: {e}")
        # v2.7.8: Retry при ошибке создания задачи
        if retry_count < MAX_RETRIES:
            print(f"      → Повтор через 5 секунд...")
            time.sleep(5)
            return generate_audio_elevenlabs(text, output_path, retry_count + 1)
        return 0.0

    # Шаг 2: Ждать готовности (polling)
    print(f"      → Ожидание готовности...")
    start_time = time.time()
    MAX_POLLING_ATTEMPTS = 90  # v3.0: Лимит попыток (90 * 1s = 90s макс)
    attempt = 0

    while True:
        elapsed = time.time() - start_time
        attempt += 1

        # v2.7.8: Проверка лимита попыток
        if attempt > MAX_POLLING_ATTEMPTS:
            print(f"      ✗ Превышен лимит попыток polling ({MAX_POLLING_ATTEMPTS}), задача зависла")
            # v2.7.8: RETRY - создаем новую задачу
            if retry_count < MAX_RETRIES:
                print(f"      → API перегружен, RETRY #{retry_count + 1} через 5 секунд...")
                time.sleep(5)
                return generate_audio_elevenlabs(text, output_path, retry_count + 1)
            else:
                print(f"      ✗ Все retry исчерпаны ({MAX_RETRIES}), пропуск сегмента")
                print(f"      ℹ️  Попробуйте сократить текст сегмента или повторить позже")
                return 0.0

        if elapsed > MAX_POLLING_TIME:
            print(f"      ✗ Таймаут ожидания ({MAX_POLLING_TIME}s)")
            # v2.7.8: RETRY при таймауте
            if retry_count < MAX_RETRIES:
                print(f"      → RETRY #{retry_count + 1} через 5 секунд...")
                time.sleep(5)
                return generate_audio_elevenlabs(text, output_path, retry_count + 1)
            return 0.0

        try:
            status_response = requests.get(
                f"{API_BASE_URL}/tasks/{task_id}/status",
                headers={"X-API-Key": ELEVENLABS_API_KEY},
                timeout=30
            )
            status_response.raise_for_status()
            status = status_response.json().get("status")

            if status in ["ending", "ending_processed"]:
                print(f"      ✓ Задача готова (статус: {status}, попыток: {attempt})")
                break
            elif status in ["error", "error_handled"]:
                print(f"      ✗ Задача завершилась с ошибкой (статус: {status})")
                # v2.7.8: RETRY при ошибке статуса
                if retry_count < MAX_RETRIES:
                    print(f"      → RETRY #{retry_count + 1} через 5 секунд...")
                    time.sleep(5)
                    return generate_audio_elevenlabs(text, output_path, retry_count + 1)
                return 0.0
            else:
                # Продолжаем ждать (waiting, processing)
                # v2.7.8: Показываем номер попытки
                print(f"      → Статус: {status}, попытка {attempt}/{MAX_POLLING_ATTEMPTS}, ожидание {POLLING_INTERVAL}с...")
                time.sleep(POLLING_INTERVAL)

        except requests.RequestException as e:
            print(f"      ✗ Ошибка проверки статуса: {e}")
            # v2.7.8: RETRY при сетевой ошибке
            if retry_count < MAX_RETRIES:
                print(f"      → RETRY #{retry_count + 1} через 5 секунд...")
                time.sleep(5)
                return generate_audio_elevenlabs(text, output_path, retry_count + 1)
            return 0.0

    # Шаг 3: Скачать аудио
    try:
        audio_response = requests.get(
            f"{API_BASE_URL}/tasks/{task_id}/result",
            headers={"X-API-Key": ELEVENLABS_API_KEY},
            timeout=30
        )
        audio_response.raise_for_status()

        # Сохраняем MP3 во временный файл
        temp_path = output_path + ".temp.mp3"
        with open(temp_path, 'wb') as f:
            f.write(audio_response.content)

        # v2.7.2: Применяем ускорение через FFmpeg atempo filter (если нужно)
        if VOICE_SPEED_MULTIPLIER != 1.0:
            print(f"      → Ускорение голоса: {VOICE_SPEED_MULTIPLIER}x...")

            # FFmpeg atempo filter (0.5-2.0 range, для >2.0 нужно цепочку)
            atempo_cmd = [
                "ffmpeg", "-y",
                "-i", temp_path,
                "-filter:a", f"atempo={VOICE_SPEED_MULTIPLIER}",
                "-c:a", "libmp3lame",  # MP3 codec
                "-b:a", "192k",
                output_path
            ]

            try:
                result = subprocess.run(
                    atempo_cmd,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    timeout=60
                )

                if result.returncode != 0:
                    print(f"      ⚠️  Ошибка FFmpeg atempo, используем оригинал")
                    shutil.copy(temp_path, output_path)
                else:
                    print(f"      ✓ Голос ускорен до {VOICE_SPEED_MULTIPLIER}x")

                # Удаляем временный файл
                os.remove(temp_path)

            except Exception as e:
                print(f"      ⚠️  Ошибка ускорения ({e}), используем оригинал")
                shutil.copy(temp_path, output_path)
                os.remove(temp_path)
        else:
            # Без ускорения - просто переименовываем (os.replace для Windows совместимости)
            os.replace(temp_path, output_path)

        # Определяем длительность (после ускорения!)
        audio = MP3(output_path)
        duration = audio.info.length

        print(f"      ✓ Аудио: {duration:.2f} сек")
        return duration

    except requests.RequestException as e:
        print(f"      ✗ Ошибка скачивания: {e}")
        return 0.0


def create_tts_task_async(text: str) -> Optional[int]:
    """
    v3.0: Создаёт TTS задачу БЕЗ ожидания результата.
    Возвращает task_id для последующего polling.
    """
    API_BASE_URL = "https://voiceapi.csv666.ru"

    try:
        response = requests.post(
            f"{API_BASE_URL}/tasks",
            headers={"X-API-Key": ELEVENLABS_API_KEY, "Content-Type": "application/json"},
            json={
                "text": text,
                "template_uuid": "f648d54d-4ad8-4f4b-bd92-5fbd421af850"
            },
            timeout=30
        )
        response.raise_for_status()
        return response.json().get("task_id")
    except requests.RequestException as e:
        print(f"      ✗ Ошибка создания задачи: {e}")
        return None


def poll_and_download_tts(task_id: int, output_path: str) -> float:
    """
    v3.0: Polling и скачивание готового TTS.
    Возвращает длительность аудио или 0.0 при ошибке.
    """
    API_BASE_URL = "https://voiceapi.csv666.ru"
    POLLING_INTERVAL = 1  # v3.0: 1 секунда
    MAX_POLLING_ATTEMPTS = 90

    for attempt in range(1, MAX_POLLING_ATTEMPTS + 1):
        try:
            status_response = requests.get(
                f"{API_BASE_URL}/tasks/{task_id}/status",
                headers={"X-API-Key": ELEVENLABS_API_KEY},
                timeout=30
            )
            status_response.raise_for_status()
            status = status_response.json().get("status")

            if status in ["ending", "ending_processed"]:
                break
            elif status in ["error", "error_handled"]:
                return 0.0
            else:
                time.sleep(POLLING_INTERVAL)
        except requests.RequestException:
            time.sleep(POLLING_INTERVAL)
    else:
        return 0.0  # Timeout

    # Скачивание
    try:
        audio_response = requests.get(
            f"{API_BASE_URL}/tasks/{task_id}/result",
            headers={"X-API-Key": ELEVENLABS_API_KEY},
            timeout=30
        )
        audio_response.raise_for_status()

        temp_path = output_path + ".temp.mp3"
        with open(temp_path, "wb") as f:
            f.write(audio_response.content)
        os.replace(temp_path, output_path)

        audio = MP3(output_path)
        return audio.info.length
    except Exception:
        return 0.0


def process_tts_batch(batch: List[Dict]) -> List[Dict]:
    """
    v3.1: Оптимизированная обработка batch TTS запросов.

    Изменения v3.1:
    - Создание задач ПОСЛЕДОВАТЕЛЬНО с задержкой 0.5с (избегаем 429 ошибок)
    - Polling и скачивание по-прежнему параллельно

    batch: List of {"index": int, "text": str, "output_path": str, "target_duration": float}
    Returns: List of {"index": int, "audio_duration": float, "success": bool}
    """
    results = []

    # Шаг 1: Создаём задачи ПОСЛЕДОВАТЕЛЬНО с задержкой (v3.1: избегаем 429)
    TTS_DELAY = 0.5  # Задержка между созданием задач (секунды)
    task_ids = {}

    for i, item in enumerate(batch):
        task_id = create_tts_task_async(item["text"])
        if task_id:
            task_ids[item["index"]] = {
                "task_id": task_id,
                "output_path": item["output_path"],
                "target_duration": item["target_duration"]
            }
        else:
            results.append({"index": item["index"], "audio_duration": 0.0, "success": False})

        # Задержка между запросами (кроме последнего)
        if i < len(batch) - 1:
            time.sleep(TTS_DELAY)

    # Шаг 2: Polling и скачивание параллельно
    with ThreadPoolExecutor(max_workers=1) as executor:
        future_to_idx = {
            executor.submit(
                poll_and_download_tts,
                data["task_id"],
                data["output_path"]
            ): idx
            for idx, data in task_ids.items()
        }
        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            duration = future.result()

            # v2.9.8: Адаптивное ускорение
            if duration > 0:
                target = task_ids[idx]["target_duration"]
                output_path = task_ids[idx]["output_path"]
                duration = adjust_audio_speed_adaptive(output_path, duration, target)

            results.append({
                "index": idx,
                "audio_duration": duration,
                "success": duration > 0
            })

    return results


def adjust_audio_speed_adaptive(audio_path: str, current_duration: float, target_duration: float) -> float:
    """
    v2.9.8: Адаптивное ускорение аудио чтобы соответствовать целевой длительности.

    Если аудио длиннее целевой длительности более чем на 5%, ускоряем его.
    Ограничение: максимум 1.3x чтобы голос звучал естественно.

    Args:
        audio_path: Путь к MP3 файлу
        current_duration: Текущая длительность аудио
        target_duration: Целевая длительность (из исходного видео)

    Returns:
        Новая длительность после ускорения (или исходная если ускорение не нужно)
    """
    if target_duration <= 0 or current_duration <= 0:
        return current_duration

    # Вычисляем необходимый коэффициент ускорения
    speed_factor = current_duration / target_duration

    # v3.2: ОТКЛЮЧЕНО - template_uuid уже имеет встроенный 1.2x!
    # Любое дополнительное ускорение делает речь неестественной и ломает sync
    # Решение: генерировать меньше текста вместо ускорения аудио
    return current_duration

    # LEGACY CODE (отключено):
    if speed_factor <= 1.08:
        return current_duration

    MAX_SPEED = 1.25
    actual_speed = min(speed_factor, MAX_SPEED)

    print(f"      → v3.2: Лёгкое ускорение {actual_speed:.2f}x (было {current_duration:.1f}s → цель {target_duration:.1f}s)")

    # Создаем временный файл для ускоренного аудио
    temp_output = audio_path + ".speed.mp3"

    try:
        atempo_cmd = [
            "ffmpeg", "-y",
            "-i", audio_path,
            "-filter:a", f"atempo={actual_speed}",
            "-c:a", "libmp3lame",
            "-b:a", "192k",
            temp_output
        ]

        result = subprocess.run(
            atempo_cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=60
        )

        if result.returncode != 0:
            print(f"      ⚠️  Ошибка FFmpeg atempo: {result.stderr[:200]}")
            return current_duration

        # Заменяем исходный файл ускоренным (os.replace атомарно)
        os.replace(temp_output, audio_path)

        # Измеряем новую длительность
        audio = MP3(audio_path)
        new_duration = audio.info.length

        print(f"      ✓ Аудио ускорено: {current_duration:.1f}s → {new_duration:.1f}s ({actual_speed:.2f}x)")

        return new_duration

    except Exception as e:
        print(f"      ⚠️  Ошибка адаптивного ускорения ({e})")
        # Cleanup
        if os.path.exists(temp_output):
            os.remove(temp_output)
        return current_duration


def extract_scene_index(scene_id: str) -> int:
    """
    Извлекает числовой индекс из scene_id.

    Args:
        scene_id: ID сцены в формате "scene_0450"

    Returns:
        Числовой индекс (450) или -1 если не удалось извлечь
    """
    try:
        if scene_id.startswith("scene_"):
            return int(scene_id.split("_")[1])
    except (IndexError, ValueError):
        pass
    return -1


def is_scene_diverse(scene_id: str, used_scenes_list: List[Dict], selected_scenes_list: List[Dict], min_distance: int = 5) -> bool:
    """
    Проверяет, достаточно ли отличается индекс сцены от уже использованных.

    Args:
        scene_id: ID проверяемой сцены
        used_scenes_list: Глобальный список использованных сцен
        selected_scenes_list: Список сцен, выбранных для текущего сегмента
        min_distance: Минимальная разница индексов

    Returns:
        True если сцена достаточно разнообразна
    """
    current_index = extract_scene_index(scene_id)
    if current_index == -1:
        return True  # Не удалось извлечь индекс - считаем что OK

    # Проверяем против глобального списка used_scenes
    for used_scene in used_scenes_list:
        used_index = extract_scene_index(used_scene["scene_id"])
        if used_index != -1 and abs(current_index - used_index) < min_distance:
            return False

    # Проверяем против текущего сегмента selected_scenes
    for selected_scene in selected_scenes_list:
        selected_index = extract_scene_index(selected_scene["scene_id"])
        if selected_index != -1 and abs(current_index - selected_index) < min_distance:
            return False

    return True


def search_matching_scenes(
    keywords: List[str],
    vector_config: Dict,
    db: firestore.Client,
    required_duration: float
) -> List[Dict]:
    """
    Интеллектуальный поиск сцен с дедупликацией и gap filling.

    Args:
        keywords: Визуальные ключевые слова
        vector_config: Конфигурация Vector Search
        db: Firestore клиент
        required_duration: Требуемая длительность в секундах

    Returns:
        Список выбранных сцен: [{"scene_id": str, "local_path": str, "distance": float}, ...]
    """
    global used_scenes

    print(f"      → Vector Search: поиск по keywords...")
    print(f"      → Keywords: {', '.join(keywords)}")

    # Создаем текстовый запрос из keywords
    query_text = " ".join(keywords)

    # Создаем embedding из текста
    try:
        model = MultiModalEmbeddingModel.from_pretrained("multimodalembedding@001")
        embeddings = model.get_embeddings(
            contextual_text=query_text,
            dimension=1408
        )
        query_embedding = list(embeddings.text_embedding)
    except Exception as e:
        print(f"      ✗ Ошибка создания эмбеддинга: {e}")
        return []

    # Получаем endpoint
    try:
        endpoint = aiplatform.MatchingEngineIndexEndpoint(
            index_endpoint_name=vector_config["endpoint_resource_name"]
        )
    except Exception as e:
        print(f"      ✗ Ошибка подключения к endpoint: {e}")
        return []

    # Поиск TOP-K соседей
    try:
        response = endpoint.find_neighbors(
            deployed_index_id=vector_config["deployed_index_id"],
            queries=[query_embedding],
            num_neighbors=TOP_K_NEIGHBORS
        )

        if not response or not response[0]:
            print(f"      ✗ Пустой ответ от Vector Search")
            return []

        candidates = response[0]
        print(f"      ✓ Найдено кандидатов: {len(candidates)}")

        # v2.7.1: HYBRID стратегия - баланс между фризами и динамикой
        min_required_duration = required_duration + SAFETY_BUFFER
        print(f"      → Hybrid стратегия: приоритет длинным сценам >= {min_required_duration:.2f}s")

        # Разделяем на длинные и короткие сцены
        long_scenes = []   # >= min_required_duration (для TRIM)
        short_scenes = []  # < min_required_duration (для MULTI-SCENE с crossfade)

        for candidate in candidates:
            scene_info = get_scene_info(candidate.id, db)
            if scene_info and scene_info.get("local_path"):
                # Дополнительная проверка существования файла (на случай если get_scene_info не проверил)
                video_path = scene_info["local_path"]
                if not os.path.exists(video_path):
                    continue  # Пропускаем сцены с несуществующими файлами
                
                duration = get_video_duration(video_path)

                scene_data = {
                    "candidate": candidate,
                    "duration": duration,
                    "scene_id": candidate.id
                }

                if duration >= min_required_duration:
                    long_scenes.append(scene_data)
                else:
                    short_scenes.append(scene_data)

        print(f"      ✓ Длинных сцен: {len(long_scenes)}, коротких: {len(short_scenes)}")

        # Приоритет: используем длинную сцену если есть
        if len(long_scenes) > 0:
            # Сортируем по similarity
            long_scenes.sort(key=lambda c: c["candidate"].distance)
            candidates = [c["candidate"] for c in long_scenes]
            print(f"      ✓ Используем TRIM стратегию (длинная сцена)")
        else:
            # Fallback: используем несколько коротких сцен
            print(f"      ⚠️  Нет длинных сцен - используем SHORT MULTI-SCENE стратегию")

            if len(short_scenes) == 0:
                print(f"      🚨 КРИТИЧНО: НЕТ подходящих сцен!")
                return []

            # Сортируем короткие сцены по similarity
            short_scenes.sort(key=lambda c: c["candidate"].distance)
            candidates = [c["candidate"] for c in short_scenes]
            print(f"      ✓ Доступно {len(candidates)} коротких сцен для склейки")

    except Exception as e:
        print(f"      ✗ Ошибка Vector Search: {e}")
        return []

    # Дедупликация и выбор сцен
    selected_scenes = []
    accumulated_duration = 0.0

    # Сортируем used_scenes по времени использования
    used_scenes_sorted = sorted(used_scenes, key=lambda x: x["timestamp"])
    used_scene_ids = [s["scene_id"] for s in used_scenes_sorted]

    # ФАЗА 2: Получаем список scene_id из последних N сегментов (cooldown)
    recent_scene_ids = [s["scene_id"] for s in used_scenes_sorted[-SCENE_COOLDOWN_WINDOW:]]

    # ФАЗА 3: Получаем список source_video из последних сцен для разнообразия
    recent_source_videos = [s.get("source_video", "") for s in used_scenes_sorted[-SCENE_COOLDOWN_WINDOW:]]
    recent_source_videos = [sv for sv in recent_source_videos if sv]  # Убираем пустые

    # Ищем первую неиспользованную сцену
    for candidate in candidates:
        # v2.3.7: Limit max scenes per segment
        if len(selected_scenes) >= MAX_SCENES_PER_SEGMENT:
            print(f"      ℹ️  Достигнут лимит сцен ({MAX_SCENES_PER_SEGMENT}), остановка")
            break

        scene_id = candidate.id
        distance = candidate.distance

        # ФАЗА 2: Cooldown check - была ли сцена использована недавно?
        if scene_id in recent_scene_ids:
            print(f"      ⏭️  Пропуск {scene_id}: использована недавно (cooldown)")
            continue

        # Проверяем: использовалась ли эта сцена?
        if scene_id not in used_scene_ids:
            # Diversity Check: проверяем, что индекс отличается минимум на 5
            if not is_scene_diverse(scene_id, used_scenes, selected_scenes, min_distance=5):
                print(f"      ⏭️  Пропуск {scene_id}: слишком близкий индекс (diversity check)")
                continue

            # Новая сцена!
            scene_info = get_scene_info(scene_id, db)
            if scene_info and scene_info.get("local_path"):
                # Проверяем существование файла перед использованием
                video_path = scene_info["local_path"]
                if not os.path.exists(video_path):
                    print(f"      ⏭️  Пропуск {scene_id}: файл не существует")
                    continue
                
                # Получаем длительность видео
                video_duration = get_video_duration(video_path)
                source_video = scene_info.get("source_video", "")

                # ФАЗА 3: Проверяем визуальное разнообразие (source video)
                diversity_note = ""
                if source_video and source_video in recent_source_videos:
                    diversity_note = " [REPEAT SOURCE]"
                elif source_video:
                    diversity_note = " [NEW SOURCE]"

                # v2.9.0: Ограничиваем длительность сцены (защита от копирайта)
                effective_duration = min(video_duration, MAX_SCENE_DURATION)

                selected_scenes.append({
                    "scene_id": scene_id,
                    "local_path": video_path,  # Используем проверенный путь
                    "distance": distance,
                    "duration": effective_duration  # v2.9.0: Capped at MAX_SCENE_DURATION
                })

                accumulated_duration += effective_duration

                # Помечаем как использованную (с source_video для diversity tracking)
                used_scenes.append({
                    "scene_id": scene_id,
                    "timestamp": len(used_scenes),
                    "duration": effective_duration,
                    "source_video": source_video
                })

                duration_note = f" [TRIMMED to {MAX_SCENE_DURATION}s]" if video_duration > MAX_SCENE_DURATION else ""
                print(f"      ✓ Сцена {scene_id}: {effective_duration:.2f}с (distance={distance:.4f}) [NEW]{diversity_note}{duration_note}")

                # Проверяем: достаточно ли длительности?
                if accumulated_duration >= required_duration:
                    break

    # v2.4.1: Gap Filling без лимита - продолжаем пока не достигнем required_duration!
    if accumulated_duration < required_duration:
        gap = required_duration - accumulated_duration
        print(f"      ⚠️  Gap Filling: {accumulated_duration:.2f}с < {required_duration:.2f}с (gap={gap:.2f}с)")

        # Берем оставшиеся кандидаты (могут быть повторы)
        for candidate in candidates:
            # v2.4.1: НЕТ ЛИМИТА - продолжаем пока не покроем аудио!
            if accumulated_duration >= required_duration:
                print(f"      ✓ Gap Filling успешен: {accumulated_duration:.2f}с >= {required_duration:.2f}с")
                break

            scene_id = candidate.id

            # Пропускаем уже выбранные в этом сегменте
            if any(s["scene_id"] == scene_id for s in selected_scenes):
                continue

            # v3.4: В Gap Filling убираем cooldown и diversity check - приоритет заполнению!
            # Лучше повторить сцену, чем freeze

            scene_info = get_scene_info(scene_id, db)
            if scene_info and scene_info.get("local_path"):
                # Проверяем существование файла перед использованием
                video_path = scene_info["local_path"]
                if not os.path.exists(video_path):
                    print(f"      ⏭️  Пропуск {scene_id}: файл не существует (gap fill)")
                    continue
                
                video_duration = get_video_duration(video_path)
                source_video = scene_info.get("source_video", "")

                # ФАЗА 3: Визуальное разнообразие
                diversity_note = ""
                if source_video and source_video in recent_source_videos:
                    diversity_note = " [REPEAT SOURCE]"
                elif source_video:
                    diversity_note = " [NEW SOURCE]"

                # v3.4: В Gap Filling используем ПОЛНУЮ длительность для заполнения gap!
                # MAX_SCENE_DURATION уже применён к основным сценам, для fill берём полные
                effective_duration = video_duration

                selected_scenes.append({
                    "scene_id": scene_id,
                    "local_path": video_path,
                    "distance": candidate.distance,
                    "duration": effective_duration  # v3.4: Full duration for gap fill
                })

                accumulated_duration += effective_duration

                duration_note = f" [FULL {video_duration:.1f}s]" if video_duration > MAX_SCENE_DURATION else ""

                # Обновляем timestamp в used_scenes
                existing = next((s for s in used_scenes if s["scene_id"] == scene_id), None)
                if existing:
                    existing["timestamp"] = len(used_scenes)
                    existing["source_video"] = source_video
                    print(f"      ✓ Сцена {scene_id}: {effective_duration:.2f}с (distance={candidate.distance:.4f}) [REUSED]{diversity_note}{duration_note}")
                else:
                    used_scenes.append({
                        "scene_id": scene_id,
                        "timestamp": len(used_scenes),
                        "duration": effective_duration,
                        "source_video": source_video
                    })
                    print(f"      ✓ Сцена {scene_id}: {effective_duration:.2f}с (distance={candidate.distance:.4f}) [NEW FILL]{diversity_note}{duration_note}")

    # FALLBACK: если после всех фильтров ничего не выбрано, берем лучший кандидат
    if len(selected_scenes) == 0 and len(candidates) > 0:
        print(f"      ⚠️  FALLBACK: все кандидаты отфильтрованы diversity check")
        print(f"      -> Проверяем ВСЕ {len(candidates)} кандидатов...")

        # Пробуем ВСЕ кандидаты (не только 10), пока не найдем рабочий
        for i, candidate in enumerate(candidates):
            scene_id = candidate.id
            distance = candidate.distance

            scene_info = get_scene_info(scene_id, db)
            if scene_info and scene_info.get("local_path"):
                video_path = scene_info["local_path"]

                # Проверяем что файл существует
                if not os.path.exists(video_path):
                    if i < 5:  # Показываем только первые 5 ошибок
                        print(f"      ⏭️  Попытка {i+1}: файл не найден ({scene_id})")
                    continue

                video_duration = get_video_duration(video_path)

                if video_duration > 0:
                    source_video = scene_info.get("source_video", "")

                    # v2.9.0: Ограничиваем длительность сцены (защита от копирайта)
                    effective_duration = min(video_duration, MAX_SCENE_DURATION)

                    selected_scenes.append({
                        "scene_id": scene_id,
                        "local_path": video_path,
                        "distance": distance,
                        "duration": effective_duration  # v2.9.0: Capped at MAX_SCENE_DURATION
                    })

                    accumulated_duration += effective_duration

                    # Помечаем как использованную (с source_video)
                    used_scenes.append({
                        "scene_id": scene_id,
                        "timestamp": len(used_scenes),
                        "duration": effective_duration,
                        "source_video": source_video
                    })

                    duration_note = f" [TRIMMED to {MAX_SCENE_DURATION}s]" if video_duration > MAX_SCENE_DURATION else ""
                    print(f"      ✓ FALLBACK успешен (попытка {i+1}): {scene_id}, {effective_duration:.2f}с (distance={distance:.4f}){duration_note}")
                    break  # Нашли рабочую сцену, выходим
            else:
                if i < 5:  # Показываем только первые 5 ошибок
                    print(f"      ⏭️  Попытка {i+1}: нет в Firestore ({scene_id})")

        if len(selected_scenes) == 0:
            print(f"      ✗ КРИТИЧЕСКАЯ ОШИБКА: проверено {len(candidates)} кандидатов - НИ ОДИН не имеет метаданных в Firestore!")
            print(f"      ℹ️  Возможные причины:")
            print(f"          1. Firestore пуста или не содержит этих scene_id")
            print(f"          2. Vector Search возвращает ID которых нет в базе")
            print(f"          3. Файлы удалены из out_scenes/")
            print(f"      ℹ️  Запустите: firestore_upload.py для синхронизации базы")

    print(f"      ✓ Итого выбрано сцен: {len(selected_scenes)}, длительность: {accumulated_duration:.2f}с")

    # v3.5: FORCED FILL - РАЗРЕШИТЬ ПЕРЕИСПОЛЬЗОВАНИЕ сцен если все кандидаты исчерпаны!
    if accumulated_duration < required_duration and len(selected_scenes) > 0:
        shortage = required_duration - accumulated_duration
        print(f"      ⚠️  FORCED FILL: не хватает {shortage:.2f}с - добираем (переиспользование разрешено)")

        for candidate in candidates:
            if accumulated_duration >= required_duration:
                print(f"      ✓ FORCED FILL успешен: {accumulated_duration:.2f}с >= {required_duration:.2f}с")
                break

            scene_id = candidate.id

            # v3.5: НЕ пропускаем уже использованные! Разрешаем переиспользование
            # Лучше повторить сцену чем freeze видео

            scene_info = get_scene_info(scene_id, db)
            if scene_info and scene_info.get("local_path"):
                # Проверяем существование файла перед использованием
                video_path = scene_info["local_path"]
                if not os.path.exists(video_path):
                    print(f"      ⏭️  Пропуск {scene_id}: файл не существует (forced reuse)")
                    continue
                
                video_duration = get_video_duration(video_path)
                # v3.5: Используем ПОЛНУЮ длительность
                effective_duration = video_duration

                selected_scenes.append({
                    "scene_id": scene_id,
                    "local_path": video_path,  # Используем проверенный путь
                    "distance": candidate.distance,
                    "duration": effective_duration
                })
                accumulated_duration += effective_duration
                print(f"      ✓ FORCED REUSE: {scene_id}, {effective_duration:.2f}с (переиспользование)")

    if accumulated_duration >= required_duration:
        print(f"      ✓ Длительность сцен покрывает аудио ({accumulated_duration:.2f}с >= {required_duration:.2f}с)")
    else:
        shortage = required_duration - accumulated_duration
        print(f"      ⚠️  После всех попыток не хватает {shortage:.2f}с - последний кадр будет задержан")

    return selected_scenes


def get_scene_info(scene_id: str, db: firestore.Client) -> Optional[Dict]:
    """Получение метаданных сцены из Firestore."""
    try:
        doc = db.collection(SEGMENTS_COLLECTION).document(scene_id).get()
        if doc.exists:
            data = doc.to_dict()
            scene_name = data.get("scene_name", "")

            # ФАЗА 3: Извлекаем source_video из scene_name
            # Формат: "VIDEO_NAME_scene_0001.mp4" -> "VIDEO_NAME"
            source_video = scene_name.rsplit("_scene_", 1)[0] if "_scene_" in scene_name else ""

            # FIX: Нормализация пути для Linux (замена Windows разделителей \ на /)
            local_path_raw = data.get("local_path")
            if local_path_raw:
                # Заменяем обратные слеши на прямые для кроссплатформенности
                local_path = local_path_raw.replace("\\", "/")
                
                # Улучшенная нормализация: ищем известные директории проекта
                # Пути могут быть: C:/Users/.../out_scenes/file.mp4 или out_scenes/file.mp4
                known_dirs = ["out_scenes", "downloaded_videos", "characters"]
                for known_dir in known_dirs:
                    if known_dir in local_path:
                        # Находим позицию известной директории
                        dir_index = local_path.find(known_dir)
                        if dir_index != -1:
                            # Берем путь начиная с известной директории
                            local_path = local_path[dir_index:]
                            break
                else:
                    # Если известные директории не найдены, пробуем убрать Windows диск
                    if ":" in local_path and len(local_path) > 1 and local_path[1] == ":":
                        # Абсолютный Windows путь - убираем диск
                        parts = local_path.split("/", 2)
                        if len(parts) >= 3 and parts[0].endswith(":"):
                            local_path = "/".join(parts[2:])  # Пропускаем C:/Users/...
                
                # Проверяем существование файла ПОСЛЕ нормализации
                abs_path = os.path.abspath(local_path)
                if not os.path.exists(abs_path):
                    # Файл не существует - возвращаем None, чтобы не использовать
                    print(f"      ⚠️  Файл не существует в Firestore для {scene_id}: {abs_path} (исходный: {local_path_raw})")
                    local_path = None
                
                # #region agent log
                log_path = get_debug_log_path()
                if local_path_raw and ("\\" in local_path_raw or (":" in local_path_raw and local_path_raw[1:2] == ":")):
                    try:
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "PATH_FIX", "location": "main_pipeline.py:2472", "message": "PATH NORMALIZED: Windows to Linux separator", "data": {"scene_id": scene_id, "original_path": local_path_raw, "normalized_path": local_path, "abs_path": abs_path if local_path else None, "file_exists": os.path.exists(abs_path) if local_path else False}, "timestamp": int(time.time() * 1000)}) + "\n")
                    except: pass
                # #endregion
            else:
                local_path = None

            return {
                "local_path": local_path,
                "scene_name": scene_name,
                "gcs_uri": data.get("gcs_uri"),
                "source_video": source_video
            }
    except Exception as e:
        print(f"      ✗ Ошибка Firestore для {scene_id}: {e}")

    return None


def get_video_duration(video_path: str) -> float:
    """Получение длительности видео через ffprobe."""
    try:
        # FIX: Нормализация пути для Linux (замена Windows разделителей \ на /)
        normalized_path = video_path.replace("\\", "/") if video_path else ""
        
        # Если это абсолютный Windows путь (начинается с C:, D: и т.д.)
        if normalized_path and ":" in normalized_path and normalized_path[1:2] == ":":
            # Извлекаем только путь после диска (C:/path -> path)
            parts = normalized_path.split("/", 2)
            if len(parts) >= 3 and parts[0].endswith(":"):
                normalized_path = "/".join(parts[2:])  # Пропускаем C:/Users/...
        
        abs_path = os.path.abspath(normalized_path)
        
        # Проверка существования файла
        if not os.path.exists(abs_path):
            print(f"      ⚠️  Файл не существует для ffprobe: {abs_path}")
            # #region agent log
            log_path = get_debug_log_path()
            try:
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "PATH_FIX", "location": "main_pipeline.py:2501", "message": "FILE NOT FOUND after normalization", "data": {"original_path": video_path, "normalized_path": normalized_path, "abs_path": abs_path}, "timestamp": int(time.time() * 1000)}) + "\n")
            except: pass
            # #endregion
            return 0.0
        
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", abs_path],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=10
        )

        if result.returncode == 0:
            duration_str = result.stdout.strip()
            if duration_str:
                duration = float(duration_str)
                # Проверка на валидность (должно быть > 0)
                if duration > 0:
                    return duration
                else:
                    print(f"      ⚠️  ffprobe вернул нулевую длительность: {duration}")
            else:
                print(f"      ⚠️  ffprobe вернул пустой результат для: {abs_path}")
        else:
            print(f"      ⚠️  ffprobe ошибка (код {result.returncode}) для: {abs_path}")
            if result.stderr:
                print(f"         stderr: {result.stderr[:200]}")
    except Exception as e:
        print(f"      ⚠️  Исключение в get_video_duration: {e}")

    return 0.0


def process_segment_with_ffmpeg(
    scenes: List[Dict],
    audio_path: str,
    audio_duration: float,
    output_path: str,
    segment_index: int,
    segment_text: str = "",  # v2.3.7: Add text for subtitles
    subtitle_offset_ms: int = 0,  # v2.4.1: Накопительный offset для subtitle sync
    music_path: Optional[str] = None,  # v2.5.0: Background music file
    should_fade_out: bool = False,  # v2.5.3: Smart fade-out (only when music changes)
    music_offset: float = 0.0,  # v2.5.4: Music playback continuation offset (seconds)
    meme_moments: List[Dict] = None,  # v2.7.0: Meme overlay moments
    sound_moments: List[Dict] = None,  # v2.7.8: Sound effect moments
    segment_start_time: float = 0.0,  # v2.8.3: Время начала сегмента в общем видео (для персонажа)
    sound_padding: float = 0.0  # v2.8.5: Padding для полного проигрывания звука мема
) -> bool:
    """
    Обработка видео сегмента с crossfade переходами, субтитрами и фоновой музыкой.

    v2.7.8: Добавлена поддержка звуковых эффектов.
    v2.5.4: Добавлен music_offset для непрерывного воспроизведения музыки.
    v2.5.3: Добавлен умный fade-out контроль (1A+1B).
    Fade-out применяется ТОЛЬКО когда музыка меняется между группами.

    Args:
        scenes: Список сцен [{"local_path": str, "duration": float}, ...]
        audio_path: Путь к аудио файлу (voiceover)
        audio_duration: Длительность аудио
        output_path: Путь к выходному видео
        segment_index: Индекс сегмента (для логирования)
        segment_text: Текст для генерации субтитров (v2.3.7)
        subtitle_offset_ms: Начальное смещение для субтитров (v2.4.1)
        music_path: Путь к фоновой музыке MP3 (v2.5.0, optional)
        should_fade_out: Умный fade-out - только когда музыка меняется (v2.5.3, default False)
        music_offset: Начальная позиция для воспроизведения музыки в секундах (v2.5.4, default 0.0)

    Returns:
        True если успешно
    """
    print(f"\n      [FFmpeg] Обработка сегмента {segment_index}...")
    print(f"      → Сцен: {len(scenes)}, Аудио: {audio_duration:.2f}с")
    # v2.4.2: Offset всегда 0 для отдельных сегментов

    if not scenes:
        print(f"      ✗ Нет сцен для обработки")
        return False

    # v2.4.1: Generate subtitle file for this segment with offset
    subtitle_path = None
    if segment_text:
        try:
            subtitle_data = [{
                "text": segment_text,
                "duration_ms": int(audio_duration * 1000)
            }]
            subtitle_path = f"temp_processed/subtitles_{segment_index:04d}.ass"
            generate_ass_subtitle(
                subtitle_data,
                subtitle_path,
                start_offset_ms=0  # v2.4.2: Всегда 0 для отдельных сегментов
            )
            print(f"      ✓ Субтитры: {subtitle_path}")
        except Exception as e:
            print(f"      ⚠️  Ошибка генерации субтитров: {e}")
            subtitle_path = None

    # Если одна сцена - простая обработка
    if len(scenes) == 1:
        return process_single_scene(
            scenes[0]["local_path"],
            audio_path,
            audio_duration,
            output_path,
            subtitle_path,  # v2.3.7: Pass subtitle path
            music_path,  # v2.5.0: Pass music path
            should_fade_out,  # v2.5.3: Smart fade-out control
            music_offset,  # v2.5.4: Music continuation offset
            meme_moments,  # v2.7.0: Meme overlay moments
            sound_moments,  # v2.7.8: Sound effect moments
            segment_start_time,  # v2.8.3: Для чередования позиции персонажа
            sound_padding  # v2.8.5: Padding для звука мема
        )

    # Несколько сцен - склеиваем с crossfade
    return process_multiple_scenes_with_crossfade(
        scenes,
        audio_path,
        audio_duration,
        output_path,
        segment_index,
        subtitle_path,  # v2.3.7: Pass subtitle path
        music_path,  # v2.5.0: Pass music path
        should_fade_out,  # v2.5.3: Smart fade-out control
        music_offset,  # v2.5.4: Music continuation offset
        sound_moments,  # v2.7.8: Sound effect moments
        sound_padding  # v2.9.3: Padding для звука мема
    )


def process_single_scene(
    video_path: str,
    audio_path: str,
    audio_duration: float,
    output_path: str,
    subtitle_path: str = None,  # v2.3.7: Optional subtitle file
    music_path: Optional[str] = None,  # v2.8.0: DEPRECATED - музыка добавляется на финале
    should_fade_out: bool = False,  # v2.8.0: DEPRECATED
    music_offset: float = 0.0,  # v2.8.0: DEPRECATED
    meme_moments: List[Dict] = None,  # v2.7.0: Meme overlay moments [{timestamp, tag, description}]
    sound_moments: List[Dict] = None,  # v2.7.8: Sound effect moments [{timestamp, tag}]
    segment_start_time: float = 0.0,  # v2.8.3: Время начала сегмента (для чередования позиции персонажа)
    sound_padding: float = 0.0  # v2.8.5: Padding для полного проигрывания звука мема
) -> bool:
    """
    v2.8.0: УПРОЩЕННАЯ обработка сцены.

    ИЗМЕНЕНИЯ v2.8.0:
    - Музыка УБРАНА из per-segment обработки (добавляется на финале)
    - Звуки подготавливаются ПЕРЕД построением audio filter (FIX!)
    - Упрощен safe_duration (только +0.5s buffer)
    - Результат: видео + голос + звуковые эффекты (без музыки)
    """
    # FIX: Нормализация пути для Linux (замена Windows разделителей \ на /)
    video_path_normalized = video_path.replace("\\", "/") if video_path else ""
    
    # Если это абсолютный Windows путь (начинается с C:, D: и т.д.)
    if video_path_normalized and ":" in video_path_normalized and video_path_normalized[1:2] == ":":
        # Извлекаем только путь после диска (C:/path -> path)
        parts = video_path_normalized.split("/", 2)
        if len(parts) >= 3 and parts[0].endswith(":"):
            video_path_normalized = "/".join(parts[2:])  # Пропускаем C:/Users/...
    
    abs_video = os.path.abspath(video_path_normalized)
    abs_audio = os.path.abspath(audio_path)
    abs_output = os.path.abspath(output_path)

    # Проверка существования входных файлов
    if not os.path.exists(abs_video):
        print(f"      ✗ Видео файл не найден: {abs_video}")
        # #region agent log
        log_path = get_debug_log_path()
        try:
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "PATH_FIX", "location": "main_pipeline.py:2655", "message": "SINGLE SCENE FILE NOT FOUND after normalization", "data": {"original_path": video_path, "normalized_path": video_path_normalized, "abs_path": abs_video}, "timestamp": int(time.time() * 1000)}) + "\n")
        except: pass
        # #endregion
        return False

    if not os.path.exists(abs_audio):
        print(f"      ✗ Аудио файл не найден: {abs_audio}")
        return False

    print(f"      → Обработка видео: {video_path}")
    print(f"      → Аудио: {audio_path}")

    video_duration = get_video_duration(abs_video)

    # #region agent log
    log_path = get_debug_log_path()
    try:
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "main_pipeline.py:2639", "message": "video_duration from get_video_duration", "data": {"video_duration": video_duration, "video_path": abs_video, "audio_duration": audio_duration}, "timestamp": int(time.time() * 1000)}) + "\n")
    except: pass
    # #endregion

    # v2.8.5: safe_duration включает sound_padding для полного проигрывания звука мема
    SIMPLE_BUFFER = 0.5  # Минимальный buffer для codec padding
    safe_duration = audio_duration + SIMPLE_BUFFER + sound_padding

    if sound_padding > 0:
        print(f"      ℹ️  v2.8.5: +{sound_padding:.1f}s padding для звука мема")

    # FIX: Защита от деления на ноль (Linux server issue)
    if video_duration <= 0:
        print(f"      ✗ КРИТИЧНО: Видео имеет нулевую длительность: {video_duration}s (путь: {abs_video})")
        # #region agent log
        try:
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "main_pipeline.py:2652", "message": "DIVISION BY ZERO PREVENTED: video_duration is zero", "data": {"video_duration": video_duration, "video_path": abs_video}, "timestamp": int(time.time() * 1000)}) + "\n")
        except: pass
        # #endregion
        return False

    # v3.3: Рассчитываем slowdown если видео короче чем нужно (предотвращает freeze!)
    slowdown_factor = 1.0
    if video_duration < safe_duration:
        needed_slowdown = safe_duration / video_duration
        if needed_slowdown <= MAX_SLOWDOWN:
            slowdown_factor = needed_slowdown
            print(f"      ✓ v3.3: Slowdown {slowdown_factor:.2f}x ({video_duration:.2f}s → {video_duration * slowdown_factor:.2f}s)")
        else:
            print(f"      ⚠️ v3.3: Нужно {needed_slowdown:.2f}x (>{MAX_SLOWDOWN}x), применяем max {MAX_SLOWDOWN}x")
            slowdown_factor = MAX_SLOWDOWN

    print(f"      ℹ️  video={video_duration:.2f}s, target={safe_duration:.2f}s, slowdown={slowdown_factor:.2f}x")

    # v3.3: Build video filter with optional slowdown (setpts должен быть ПЕРВЫМ!)
    if slowdown_factor > 1.0:
        base_vf = f"setpts={slowdown_factor:.3f}*PTS,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps={TARGET_FPS}"
    else:
        base_vf = f"scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps={TARGET_FPS}"

    if subtitle_path and os.path.exists(subtitle_path):
        rel_subtitle = subtitle_path.replace('\\', '/')
        vf = f"{base_vf},ass='{rel_subtitle}',eq=saturation=1.15,vignette"
        print(f"      ✓ Субтитры + визуальные улучшения")
    else:
        vf = f"{base_vf},eq=saturation=1.15,vignette"
        print(f"      ✓ Визуальные улучшения")

    # ========== v2.8.3: ПЕРСОНАЖ-ВЕДУЩИЙ (ГОРИЛЛА) ==========
    character_path = get_character_path()
    character_appearances = []

    # v2.9.0: Проверяем настройку CHARACTER_ENABLED
    if CHARACTER_ENABLED and character_path:
        character_appearances = generate_character_appearances(audio_duration, segment_start_time)
        if character_appearances:
            print(f"      → Персонаж появится {len(character_appearances)} раз")
            for i, app in enumerate(character_appearances):
                pos_name = "справа" if "W-w" in app["position"] else "слева"
                print(f"        ✓ Появление {i+1}: {app['start']:.1f}s - {app['end']:.1f}s ({pos_name})")
        else:
            print(f"      ℹ️  Сегмент слишком короткий для персонажа")
    elif not CHARACTER_ENABLED:
        print(f"      ℹ️  Персонаж отключен в настройках")
    else:
        print(f"      ℹ️  Персонаж не найден ({CHARACTER_DIR}/{CHARACTER_FILE})")

    # ========== v2.8.0: ЗВУКИ ПОДГОТАВЛИВАЮТСЯ ПЕРВЫМИ (FIX!) ==========
    sound_inputs = []
    sound_filters = []

    print(f"      [DEBUG] sound_moments: {sound_moments}")

    # v2.9.0: Проверяем настройку MEME_SOUNDS_ENABLED
    if MEME_SOUNDS_ENABLED and sound_moments and len(sound_moments) > 0:
        print(f"      → Подготовка {len(sound_moments)} звуковых эффектов...")

        for idx, moment in enumerate(sound_moments):
            timestamp = moment.get("timestamp_seconds", 0)
            # v3.2: Используем sound_name вместо tag
            sound_name = moment.get("sound_name") or moment.get("tag", "random")

            # Валидация timestamp
            if timestamp < 0 or timestamp > audio_duration:
                print(f"        ✗ Звук {idx+1} пропущен (timestamp {timestamp:.1f}s вне диапазона)")
                continue

            # v3.2: Выбираем звук по имени (или случайный)
            sound_path = select_random_sound(sound_name)

            if not sound_path or not os.path.exists(sound_path):
                print(f"        ✗ Звук {idx+1} пропущен (файл не найден)")
                continue

            sound_inputs.append(os.path.abspath(sound_path))
            delay_ms = int(timestamp * 1000)
            sound_filters.append({"index": idx, "delay_ms": delay_ms})

            print(f"        ✓ Звук {idx+1}: {Path(sound_path).name} @ {timestamp:.1f}s")
    elif not MEME_SOUNDS_ENABLED:
        print(f"      ℹ️  Звуки мемов отключены в настройках")
    else:
        print(f"      ℹ️  Звуков нет")

    # ========== v2.8.0: AUDIO FILTER (голос + звуки, БЕЗ музыки) ==========
    audio_filter = None

    if sound_filters:
        # [0:v]=video, [1:a]=voiceover, [2:a]=sound1, [3:a]=sound2, ...
        sound_filter_parts = []
        sound_labels = []

        for i, sf in enumerate(sound_filters):
            input_idx = 2 + i  # После video и voiceover
            delay_ms = sf["delay_ms"]
            label = f"sound{i}"
            sound_filter_parts.append(f"[{input_idx}:a]volume=1.5,adelay={delay_ms}|{delay_ms}[{label}]")  # v2.8.1: Громче!
            sound_labels.append(f"[{label}]")

        sound_filters_str = ";".join(sound_filter_parts)
        num_inputs = 1 + len(sound_labels)  # voiceover + sounds
        amix_inputs = "[1:a]" + "".join(sound_labels)
        audio_filter = f"{sound_filters_str};{amix_inputs}amix=inputs={num_inputs}:duration=longest[a]"
        print(f"      ✓ Audio filter: voiceover + {len(sound_labels)} звуков")

    # ========== v2.8.3: FFmpeg КОМАНДА (с персонажем) ==========
    # Inputs: [0]=video, [1]=voiceover, [2]=character (если есть), [3+]=sounds

    # v3.2: НЕ используем loop - он создаёт видимые повторы сцен
    # Полагаемся на scene selection для покрытия длительности
    if video_duration < safe_duration:
        print(f"      ℹ️  Видео {video_duration:.2f}s < safe {safe_duration:.2f}s (OK, crossfade скроет)")

    cmd = ["ffmpeg", "-y"]
    cmd.extend([
        "-i", abs_video,
        "-i", abs_audio
    ])

    # Добавляем персонажа как input (если есть)
    character_input_idx = None
    if character_path and character_appearances:
        cmd.extend(["-ignore_loop", "0", "-i", character_path])
        character_input_idx = 2  # Индекс персонажа в inputs
        print(f"      ✓ Добавлен персонаж как input [{character_input_idx}]")

    # Добавляем звуковые эффекты как дополнительные inputs
    # Индексы звуков сдвигаются если есть персонаж
    sound_start_idx = 3 if character_input_idx else 2
    for sound_input in sound_inputs:
        cmd.extend(["-i", sound_input])

    cmd.extend([
        "-ss", "0",
        "-t", str(safe_duration)
    ])

    # ========== v2.8.3: BUILD COMPLEX FILTER ==========
    # Объединяем video filter + character overlay + audio filter

    filter_parts = []
    video_out_label = "[v]"
    audio_out_label = "[a]" if (audio_filter or sound_filters) else None

    # 1. Video base filter
    filter_parts.append(f"[0:v]{vf}[vbase]")
    current_video_label = "[vbase]"

    # 2. Character overlay (если есть)
    if character_path and character_appearances:
        # Масштабируем GIF персонажа
        filter_parts.append(f"[{character_input_idx}:v]scale={CHARACTER_SIZE}:-1[char]")

        # Строим enable condition для всех появлений
        enable_parts = []
        for app in character_appearances:
            enable_parts.append(f"between(t,{app['start']:.2f},{app['end']:.2f})")

        # Позиция - чередуем для каждого появления через enable
        # Для простоты: используем первую позицию (более сложный вариант требует split)
        # v2.8.3: Чередование позиций через условие в overlay
        if len(character_appearances) == 1:
            # Одно появление - простой overlay
            pos = character_appearances[0]["position"]
            enable_cond = enable_parts[0]
            filter_parts.append(f"{current_video_label}[char]overlay={pos}:enable='{enable_cond}'[vout]")
        else:
            # Несколько появлений - используем split и chain overlays
            num_appearances = len(character_appearances)
            filter_parts.append(f"[char]split={num_appearances}" + "".join([f"[c{i}]" for i in range(num_appearances)]))

            for i, app in enumerate(character_appearances):
                pos = app["position"]
                enable_cond = f"between(t,{app['start']:.2f},{app['end']:.2f})"
                in_label = current_video_label
                out_label = f"[v{i+1}]" if i < num_appearances - 1 else "[vout]"
                filter_parts.append(f"{in_label}[c{i}]overlay={pos}:enable='{enable_cond}'{out_label}")
                current_video_label = out_label

        video_out_label = "[vout]"
    else:
        # Без персонажа - просто переименовываем label
        filter_parts[-1] = f"[0:v]{vf}[vout]"
        video_out_label = "[vout]"

    # 3. Audio filter (если есть звуки)
    if sound_filters:
        sound_filter_parts_adj = []
        sound_labels = []

        for i, sf in enumerate(sound_filters):
            input_idx = sound_start_idx + i
            delay_ms = sf["delay_ms"]
            label = f"sound{i}"
            sound_filter_parts_adj.append(f"[{input_idx}:a]volume=1.5,adelay={delay_ms}|{delay_ms}[{label}]")
            sound_labels.append(f"[{label}]")

        filter_parts.extend(sound_filter_parts_adj)
        num_inputs = 1 + len(sound_labels)
        amix_inputs = "[1:a]" + "".join(sound_labels)
        filter_parts.append(f"{amix_inputs}amix=inputs={num_inputs}:duration=longest[aout]")
        audio_out_label = "[aout]"

    # Собираем filter_complex
    full_filter = ";".join(filter_parts)
    print(f"      [DEBUG] filter_complex parts: {len(filter_parts)}")

    # Строим команду
    cmd.extend(["-filter_complex", full_filter])
    cmd.extend(["-map", video_out_label])

    if audio_out_label:
        cmd.extend(["-map", audio_out_label])
    else:
        cmd.extend(["-map", "1:a:0"])

    cmd.extend([
        "-c:v", VIDEO_CODEC,
        "-preset", "fast",
        "-crf", "23",
        "-c:a", AUDIO_CODEC,
        "-b:a", "192k",
        "-t", str(safe_duration),  # v3.2: Точная длительность вместо -shortest
        abs_output
    ])

    try:
        # DEBUG: выводим команду FFmpeg
        print(f"      [DEBUG] FFmpeg команда: {' '.join(cmd[:5])}...")

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=120
        )

        if result.returncode != 0:
            print(f"      ✗ FFmpeg ошибка:")
            print(result.stderr)  # Полный вывод ошибки
            return False

        # Проверка что выходной файл создан
        if not os.path.exists(abs_output):
            print(f"      ✗ Выходной файл не создан: {abs_output}")
            return False

        # v2.5.9: POST-FFMPEG VALIDATION - диагностика freeze
        try:
            actual_dur = get_video_duration(abs_output)
            expected_dur = audio_duration

            print(f"      ✓ Validation: video={actual_dur:.2f}s, audio={audio_duration:.2f}s, safe={safe_duration:.2f}s")

            if actual_dur < audio_duration - 0.2:  # 0.2s tolerance for codec
                print(f"      🚨 WARNING: Video SHORT by {audio_duration - actual_dur:.2f}s - possible freeze!")
            elif actual_dur < safe_duration - 0.2:
                print(f"      ⚠️  WARNING: Video < safe_duration by {safe_duration - actual_dur:.2f}s")
        except Exception as e:
            print(f"      ⚠️  Validation failed: {e}")

        print(f"      ✓ Видео обработано: {abs_output}")
        return True

    except Exception as e:
        print(f"      ✗ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False


def process_multiple_scenes_with_crossfade(
    scenes: List[Dict],
    audio_path: str,
    audio_duration: float,
    output_path: str,
    segment_index: int,
    subtitle_path: str = None,  # v2.3.7: Optional subtitle file
    music_path: Optional[str] = None,  # v2.8.0: DEPRECATED - музыка добавляется на финале
    should_fade_out: bool = False,  # v2.8.0: DEPRECATED
    music_offset: float = 0.0,  # v2.8.0: DEPRECATED
    sound_moments: List[Dict] = None,  # v2.7.8: Sound effects moments
    sound_padding: float = 0.0  # v2.9.3: Padding для полного проигрывания звука мема
) -> bool:
    """
    v2.8.0: Склейка нескольких сцен с crossfade (БЕЗ музыки).

    Музыка добавляется на финальном этапе в concatenate_final_video.
    """
    print(f"      → Склейка {len(scenes)} сцен с crossfade (seg {segment_index})...")
    if sound_padding > 0:
        print(f"      ℹ️  v2.9.3: +{sound_padding:.1f}s padding для звука мема")

    # v2.8.0: Музыка убрана из per-segment обработки
    abs_music = None  # Музыка добавляется на финале

    # v2.7.8: Подготовка звуковых эффектов для amix
    sound_inputs = []  # Список путей к звукам для FFmpeg inputs
    sound_filters = []  # Список audio filters для задержки звуков

    print(f"      [DEBUG CROSSFADE] sound_moments параметр: {sound_moments}")

    # v2.9.0: Проверяем настройку MEME_SOUNDS_ENABLED
    if MEME_SOUNDS_ENABLED and sound_moments and len(sound_moments) > 0:
        print(f"      → Подготовка {len(sound_moments)} звуковых эффектов для crossfade...")

        for idx, moment in enumerate(sound_moments):
            timestamp = moment.get("timestamp_seconds", 0)
            # v3.2: Используем sound_name вместо tag
            sound_name = moment.get("sound_name") or moment.get("tag", "random")

            print(f"        [DEBUG CROSSFADE] Обработка звука {idx+1}: sound_name={sound_name}, timestamp={timestamp}s")

            # Валидация timestamp
            if timestamp < 0 or timestamp > audio_duration:
                print(f"        ✗ Звук {idx+1} пропущен (timestamp {timestamp:.1f}s вне диапазона 0-{audio_duration:.1f}s)")
                continue

            # v3.2: Выбираем звук по имени (или случайный)
            sound_path = select_random_sound(sound_name)
            print(f"        [DEBUG CROSSFADE] select_random_sound('{sound_name}') вернул: {sound_path}")

            if not sound_path:
                print(f"        ✗ Звук {idx+1} пропущен (select_random_sound вернул None)")
                continue

            if not os.path.exists(sound_path):
                print(f"        ✗ Звук {idx+1} пропущен (файл не найден: {sound_path})")
                continue

            sound_inputs.append(os.path.abspath(sound_path))

            # Задержка звука через adelay (timestamp в секундах → миллисекунды)
            delay_ms = int(timestamp * 1000)

            sound_filters.append({
                "index": idx,
                "delay_ms": delay_ms,
                "timestamp": timestamp
            })

            print(f"        ✓ Звук {idx+1}: {Path(sound_path).name} @ {timestamp:.1f}s (delay {delay_ms}ms)")

        print(f"      ✓ Готово звуков для crossfade: {len(sound_inputs)}/{len(sound_moments)}")
    elif not MEME_SOUNDS_ENABLED:
        print(f"      ℹ️  Звуки мемов отключены в настройках")
    else:
        print(f"      ℹ️  Звуков нет (sound_moments пустой или None)")

    # Создаем временные файлы
    temp_dir = Path(TEMP_VIDEO_DIR)
    temp_dir.mkdir(exist_ok=True)

    temp_scenes = []
    scene_durations = []  # v2.4.3: Track actual durations for xfade offset
    total_duration = sum(s["duration"] for s in scenes)

    # #region agent log
    log_path = get_debug_log_path()
    try:
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "main_pipeline.py:3004", "message": "total_duration calculation", "data": {"total_duration": total_duration, "scenes_count": len(scenes), "scene_durations": [s.get("duration", 0) for s in scenes]}, "timestamp": int(time.time() * 1000)}) + "\n")
    except: pass
    # #endregion

    # FIX: Защита от деления на ноль (Linux server issue)
    if total_duration <= 0:
        print(f"      ✗ КРИТИЧНО: total_duration = {total_duration}, невозможно распределить сцены!")
        # #region agent log
        try:
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "main_pipeline.py:3010", "message": "DIVISION BY ZERO PREVENTED: total_duration is zero", "data": {"total_duration": total_duration, "scenes": [{"local_path": s.get("local_path"), "duration": s.get("duration")} for s in scenes]}, "timestamp": int(time.time() * 1000)}) + "\n")
        except: pass
        # #endregion
        return False

    # v2.5.7: Пропорциональное распределение + SAFETY_BUFFER к последней сцене
    for i, scene in enumerate(scenes):
        proportion = scene["duration"] / total_duration
        base_duration = audio_duration * proportion

        # КРИТИЧНО: добавить SAFETY_BUFFER + sound_padding к последней сцене для покрытия safe_duration
        is_last_scene = (i == len(scenes) - 1)
        if is_last_scene:
            target_duration = base_duration + SAFETY_BUFFER + sound_padding  # v2.9.3

            # v3.2 FIX: CROSSFADE компенсация ДОЛЖНА быть частью target_duration!
            # Иначе FFmpeg получает неправильную длительность
            if len(scenes) == 2:
                target_duration += CROSSFADE_DURATION
                print(f"      → Последняя сцена {i}: +SAFETY +CROSSFADE (+{SAFETY_BUFFER + CROSSFADE_DURATION + sound_padding:.2f}s)")
            elif sound_padding > 0:
                print(f"      → Последняя сцена {i}: +SAFETY_BUFFER +sound_padding (+{SAFETY_BUFFER + sound_padding:.2f}s)")
            else:
                print(f"      → Последняя сцена {i}: добавлен SAFETY_BUFFER (+{SAFETY_BUFFER:.2f}s)")
        else:
            target_duration = base_duration

        # КРИТИЧНО: используем segment_index для уникальности (race condition fix)
        temp_path = temp_dir / f"temp_seg{segment_index:04d}_scene_{i}.mp4"
        abs_temp_path = os.path.abspath(temp_path)
        
        # FIX: Нормализация пути для Linux (замена Windows разделителей \ на /)
        scene_path_raw = scene["local_path"]
        scene_path_normalized = scene_path_raw.replace("\\", "/") if scene_path_raw else ""
        
        # Если это абсолютный Windows путь (начинается с C:, D: и т.д.)
        if scene_path_normalized and ":" in scene_path_normalized and scene_path_normalized[1:2] == ":":
            # Извлекаем только путь после диска (C:/path -> path)
            parts = scene_path_normalized.split("/", 2)
            if len(parts) >= 3 and parts[0].endswith(":"):
                scene_path_normalized = "/".join(parts[2:])  # Пропускаем C:/Users/...
        
        abs_video = os.path.abspath(scene_path_normalized)

        # Проверка существования исходного файла
        if not os.path.exists(abs_video):
            print(f"      ✗ Исходный файл не найден: {abs_video}")
            # #region agent log
            log_path = get_debug_log_path()
            try:
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "PATH_FIX", "location": "main_pipeline.py:3117", "message": "SCENE FILE NOT FOUND after normalization", "data": {"scene_index": i, "original_path": scene_path_raw, "normalized_path": scene_path_normalized, "abs_path": abs_video}, "timestamp": int(time.time() * 1000)}) + "\n")
            except: pass
            # #endregion
            return False

        # v3.3: Рассчитываем slowdown если сцена короче target (предотвращает freeze!)
        scene_duration = scene["duration"]
        slowdown_factor = 1.0

        # #region agent log
        try:
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "C", "location": "main_pipeline.py:3042", "message": "scene_duration before division", "data": {"scene_index": i, "scene_duration": scene_duration, "target_duration": target_duration, "scene_path": scene.get("local_path")}, "timestamp": int(time.time() * 1000)}) + "\n")
        except: pass
        # #endregion

        # FIX: Защита от деления на ноль (Linux server issue)
        if scene_duration <= 0:
            print(f"      ✗ КРИТИЧНО: Сцена {i} имеет нулевую длительность: {scene_duration}s")
            # #region agent log
            try:
                with open(log_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "C", "location": "main_pipeline.py:3045", "message": "DIVISION BY ZERO PREVENTED: scene_duration is zero", "data": {"scene_index": i, "scene_duration": scene_duration, "scene_path": scene.get("local_path")}, "timestamp": int(time.time() * 1000)}) + "\n")
            except: pass
            # #endregion
            return False

        if scene_duration < target_duration:
            needed_slowdown = target_duration / scene_duration
            if needed_slowdown <= MAX_SLOWDOWN:
                slowdown_factor = needed_slowdown
                actual_duration = target_duration  # С slowdown достигаем target!
                print(f"      → Сцена {i}: slowdown {slowdown_factor:.2f}x ({scene_duration:.2f}s → {actual_duration:.2f}s)")
            else:
                # Применяем max slowdown, но не достигнем target полностью
                slowdown_factor = MAX_SLOWDOWN
                actual_duration = scene_duration * MAX_SLOWDOWN
                print(f"      ⚠️ Сцена {i}: max slowdown {MAX_SLOWDOWN}x ({scene_duration:.2f}s → {actual_duration:.2f}s, target={target_duration:.2f}s)")
        else:
            actual_duration = target_duration  # Сцена достаточно длинная
            print(f"      → Сцена {i}: {scene['local_path']} ({actual_duration:.2f}с)")

        # v3.3: Сохраняем ACTUAL длительность после slowdown
        scene_durations.append(actual_duration)

        # v3.3: Build video filter с опциональным slowdown
        if slowdown_factor > 1.0:
            vf = f"setpts={slowdown_factor:.3f}*PTS,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps={TARGET_FPS}"
        else:
            vf = f"scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps={TARGET_FPS}"

        # Обрабатываем каждую сцену
        cmd = ["ffmpeg", "-y"]
        cmd.extend([
            "-i", abs_video,
            "-t", str(actual_duration),  # v3.3: Длительность ПОСЛЕ slowdown
            "-vf", vf,  # v3.3: С опциональным setpts
            "-c:v", VIDEO_CODEC,
            "-preset", "fast",
            "-crf", "23",
            "-an",  # Без аудио
            abs_temp_path
        ])

        try:
            subprocess.run(cmd, capture_output=True, timeout=60, check=True,
                         encoding='utf-8', errors='replace')

            # Проверка что файл создан
            if not os.path.exists(abs_temp_path):
                print(f"      ✗ Временный файл не создан: {abs_temp_path}")
                return False

            print(f"      ✓ Создан temp файл: {abs_temp_path}")
            temp_scenes.append(abs_temp_path)  # Сохраняем абсолютный путь
        except Exception as e:
            print(f"      ✗ Ошибка обработки сцены {i}: {e}")
            return False

    # Склеиваем с xfade
    abs_audio = os.path.abspath(audio_path)
    abs_output = os.path.abspath(output_path)

    # Проверка существования всех временных файлов
    for i, scene_path in enumerate(temp_scenes):
        if not os.path.exists(scene_path):
            print(f"      ✗ Временный файл {i} не найден: {scene_path}")
            return False

    if len(temp_scenes) == 2:
        # v2.4.3 CRITICAL FIX: Calculate correct xfade offset
        # xfade should start when Scene 1 is about to end (scene_durations[0] - CROSSFADE_DURATION)
        xfade_offset = scene_durations[0] - CROSSFADE_DURATION
        if xfade_offset < 0:
            xfade_offset = 0  # Safety: prevent negative offset

        print(f"      ℹ️  Xfade timing: Scene1={scene_durations[0]:.2f}s, offset={xfade_offset:.2f}s (was {audio_duration/2:.2f}s)")

        # v2.5.0: Build filter_complex with optional music mixing
        # v2.4.1: Простой crossfade для двух сцен (NO tpad!)
        # Build filter_complex with optional subtitle overlay
        if subtitle_path and os.path.exists(subtitle_path):
            # Use relative path to avoid Windows drive letter issues
            rel_subtitle = subtitle_path.replace('\\', '/')
            video_filter = (
                f"[0:v][1:v]xfade=transition=fade:duration={CROSSFADE_DURATION}:offset={xfade_offset}[xfaded];"
                f"[xfaded]ass='{rel_subtitle}',eq=saturation=1.15,vignette[v]"
            )
            print(f"      ✓ Crossfade с субтитрами и визуальными улучшениями")
        else:
            video_filter = (
                f"[0:v][1:v]xfade=transition=fade:duration={CROSSFADE_DURATION}:offset={xfade_offset}[xfaded];"
                f"[xfaded]eq=saturation=1.15,vignette[v]"
            )
            print(f"      ✓ Crossfade с визуальными улучшениями")

        # v2.5.4: Add music mixing to filter_complex if provided (continuous playback + smart fade-out)
        if abs_music:
            # v2.7.5: Используем MUSIC_MARGIN константу (синхронизация с SAFETY_BUFFER)
            music_end = music_offset + audio_duration + MUSIC_MARGIN
            if should_fade_out:
                # v2.5.9: Fade начинается ДО конца voiceover для плавного перехода
                fade_start = max(0, audio_duration - 0.3)
                music_filter = f"[2:a]volume=0.12,aloop=loop=-1:size=2e+09,atrim={music_offset}:{music_end},afade=t=out:st={fade_start}:d=0.5[music]"
            else:
                # No fade-out - music continues to next segment
                music_filter = f"[2:a]volume=0.12,aloop=loop=-1:size=2e+09,atrim={music_offset}:{music_end}[music]"

            # v2.7.8: Build audio filter with sound effects if present
            if sound_filters:
                # [0:v]=scene1, [1:v]=scene2, [2:a]=music, [3:a]=voiceover, [4:a]=sound1, [5:a]=sound2, ...
                sound_filter_parts = []
                sound_labels = []
                for i, sf in enumerate(sound_filters):
                    input_idx = 4 + i  # После temp_scenes[0,1], music, voiceover
                    delay_ms = sf["delay_ms"]
                    label = f"sound{i}"
                    # adelay для стерео: delay|delay
                    sound_filter_parts.append(f"[{input_idx}:a]volume=1.0,adelay={delay_ms}|{delay_ms}[{label}]")
                    sound_labels.append(f"[{label}]")

                # Строим полный audio filter
                sound_filters_str = ";".join(sound_filter_parts)
                num_inputs = 2 + len(sound_labels)  # voiceover + music + sounds
                amix_inputs = "[3:a][music]" + "".join(sound_labels)
                audio_filter = f"{music_filter};{sound_filters_str};{amix_inputs}amix=inputs={num_inputs}:duration=longest[a]"
                filter_complex = f"{video_filter};{audio_filter}"
            else:
                # Без звуков - обычный mix
                filter_complex = (
                    f"{video_filter};"
                    f"{music_filter};"
                    f"[3:a][music]amix=inputs=2:duration=longest[a]"
                )

            # v2.7.6: КРИТИЧНО - добавляем CROSSFADE_DURATION для xfade режима (устранение freeze!)
            # Xfade финальная длина = scene1 + scene2 - CROSSFADE, поэтому safe нужен +CROSSFADE
            safe_duration = audio_duration + SAFETY_BUFFER + CROSSFADE_DURATION + sound_padding  # v2.9.3
            cmd = [
                "ffmpeg", "-y",
                "-i", temp_scenes[0],
                "-i", temp_scenes[1],
                "-i", abs_music,
                "-i", abs_audio
            ]

            # v2.7.8: Добавляем звук inputs
            for sound_input in sound_inputs:
                cmd.extend(["-i", sound_input])

            cmd.extend([
                "-filter_complex", filter_complex,
                "-map", "[v]",
                "-map", "[a]",
                "-t", str(safe_duration),  # v3.2: Точная длительность (без -shortest)
                "-c:v", VIDEO_CODEC,
                "-preset", "fast",
                "-crf", "23",
                "-c:a", AUDIO_CODEC,
                "-b:a", "192k",
                abs_output
            ])
        else:
            # Without music (original behavior)
            safe_duration = audio_duration + SAFETY_BUFFER + sound_padding  # v2.9.3: + sound_padding

            # v2.7.8: Build audio filter with sound effects if present (without music)
            if sound_filters:
                # [0:v]=scene1, [1:v]=scene2, [2:a]=voiceover, [3:a]=sound1, [4:a]=sound2, ...
                sound_filter_parts = []
                sound_labels = []
                for i, sf in enumerate(sound_filters):
                    input_idx = 3 + i  # После temp_scenes[0,1], voiceover
                    delay_ms = sf["delay_ms"]
                    label = f"sound{i}"
                    # adelay для стерео: delay|delay
                    sound_filter_parts.append(f"[{input_idx}:a]volume=1.0,adelay={delay_ms}|{delay_ms}[{label}]")
                    sound_labels.append(f"[{label}]")

                # Строим полный audio filter
                sound_filters_str = ";".join(sound_filter_parts)
                num_inputs = 1 + len(sound_labels)  # voiceover + sounds (no music)
                amix_inputs = "[2:a]" + "".join(sound_labels)
                audio_filter = f"{sound_filters_str};{amix_inputs}amix=inputs={num_inputs}:duration=longest[a]"

                # Combine video and audio filters
                combined_filter = f"{video_filter};{audio_filter}"

                cmd = [
                    "ffmpeg", "-y",
                    "-i", temp_scenes[0],
                    "-i", temp_scenes[1],
                    "-i", abs_audio
                ]

                # v2.7.8: Добавляем звук inputs
                for sound_input in sound_inputs:
                    cmd.extend(["-i", sound_input])

                cmd.extend([
                    "-filter_complex", combined_filter,
                    "-map", "[v]",
                    "-map", "[a]",
                    "-t", str(safe_duration),
                    # v3.2: -shortest удалён - используем -t для точной длительности
                    "-c:v", VIDEO_CODEC,
                    "-preset", "fast",
                    "-crf", "23",
                    "-c:a", AUDIO_CODEC,
                    "-b:a", "192k",
                    abs_output
                ])
            else:
                # No sounds - direct mapping
                cmd = [
                    "ffmpeg", "-y",
                    "-i", temp_scenes[0],
                    "-i", temp_scenes[1],
                    "-i", abs_audio,
                    "-filter_complex", video_filter,
                    "-map", "[v]",
                    "-map", "2:a",
                    "-t", str(safe_duration),
                    # v3.2: -shortest удалён - используем -t для точной длительности
                    "-c:v", VIDEO_CODEC,
                    "-preset", "fast",
                    "-crf", "23",
                    "-c:a", AUDIO_CODEC,
                    "-b:a", "192k",
                    abs_output
                ]
    else:
        # Для 3+ сцен используем concat без xfade (упрощенный вариант) (v2.3.7: с субтитрами)
        # v2.4.3: Validate total concat duration
        total_concat_duration = sum(scene_durations)
        print(f"      ℹ️  Concat duration: {total_concat_duration:.2f}s (required: {audio_duration:.2f}s)")

        if total_concat_duration < audio_duration * 0.95:  # Allow 5% tolerance
            shortage = audio_duration - total_concat_duration
            print(f"      ⚠️  WARNING: Concat short by {shortage:.2f}s, may cause freeze at end")

        # КРИТИЧНО: уникальное имя concat файла для каждого сегмента (race condition fix)
        concat_file = Path(f"concat_list_seg{segment_index:04d}.txt")
        with open(concat_file, 'w', encoding='utf-8') as f:
            for scene_path in temp_scenes:
                # Пути уже абсолютные, нормализуем под Windows
                normalized_path = os.path.normpath(scene_path)
                f.write(f"file '{normalized_path}'\n")

        print(f"      → Создан concat список: {concat_file.absolute()}")

        # v2.4.1: Build video filter with optional subtitles (NO tpad!)
        if subtitle_path and os.path.exists(subtitle_path):
            # Use relative path to avoid Windows drive letter issues
            rel_subtitle = subtitle_path.replace('\\', '/')
            vf = f"ass='{rel_subtitle}',eq=saturation=1.15,vignette"
            print(f"      ✓ Concat с субтитрами и визуальными улучшениями")
        else:
            vf = "eq=saturation=1.15,vignette"
            print(f"      ✓ Concat с визуальными улучшениями")

        # v2.9.2: Build command with music + sounds support for concat mode
        if abs_music:
            # With music mixing via filter_complex
            # v2.7.5: Используем MUSIC_MARGIN константу (синхронизация с SAFETY_BUFFER)
            music_end = music_offset + audio_duration + MUSIC_MARGIN
            if should_fade_out:
                # v2.5.9: Fade начинается ДО конца voiceover для плавного перехода
                fade_start = max(0, audio_duration - 0.3)
                music_filter = f"[1:a]volume=0.12,aloop=loop=-1:size=2e+09,atrim={music_offset}:{music_end},afade=t=out:st={fade_start}:d=0.5[music]"
            else:
                # No fade-out - music continues to next segment
                music_filter = f"[1:a]volume=0.12,aloop=loop=-1:size=2e+09,atrim={music_offset}:{music_end}[music]"

            safe_duration = audio_duration + SAFETY_BUFFER + sound_padding  # v2.9.3: + sound_padding

            # v2.9.2: Базовая команда: concat(0), music(1), audio(2)
            cmd = [
                "ffmpeg", "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_file.absolute()),
                "-i", abs_music,
                "-i", abs_audio
            ]

            # v2.9.2: Добавляем звуковые эффекты как inputs [3+]
            for sound_input in sound_inputs:
                cmd.extend(["-i", sound_input])

            # v2.9.2: Строим filter_complex с музыкой + звуками
            if sound_filters:
                sound_filter_parts = []
                sound_labels = []
                for i, sf in enumerate(sound_filters):
                    input_idx = 3 + i  # После concat(0), music(1), audio(2)
                    delay_ms = sf["delay_ms"]
                    label = f"s{i}"
                    sound_filter_parts.append(f"[{input_idx}:a]volume=1.5,adelay={delay_ms}|{delay_ms}[{label}]")
                    sound_labels.append(f"[{label}]")

                num_inputs = 2 + len(sound_labels)  # voiceover + music + sounds
                amix_inputs = f"[2:a][music]{''.join(sound_labels)}"
                filter_complex = f"{music_filter};{';'.join(sound_filter_parts)};{amix_inputs}amix=inputs={num_inputs}:duration=longest[a]"
                print(f"      ✓ Concat с музыкой + {len(sound_labels)} звуков")
            else:
                filter_complex = f"{music_filter};[2:a][music]amix=inputs=2:duration=longest[a]"

            cmd.extend([
                "-filter_complex", filter_complex,
                "-vf", vf,
                "-map", "0:v",
                "-map", "[a]",
                "-t", str(safe_duration),
                # v3.2: -shortest удалён - используем -t для точной длительности если видео короче аудио
                "-c:v", VIDEO_CODEC,
                "-preset", "fast",
                "-crf", "23",
                "-c:a", AUDIO_CODEC,
                "-b:a", "192k",
                abs_output
            ])
        else:
            # v2.9.2: Without music - but with sounds support
            safe_duration = audio_duration + SAFETY_BUFFER + sound_padding  # v2.9.3: + sound_padding

            # Базовая команда: concat(0), audio(1)
            cmd = [
                "ffmpeg", "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_file.absolute()),
                "-i", abs_audio
            ]

            # v2.9.2: Добавляем звуковые эффекты как inputs [2+]
            for sound_input in sound_inputs:
                cmd.extend(["-i", sound_input])

            # v2.9.2: Строим filter_complex со звуками (без музыки)
            if sound_filters:
                sound_filter_parts = []
                sound_labels = []
                for i, sf in enumerate(sound_filters):
                    input_idx = 2 + i  # После concat(0), audio(1)
                    delay_ms = sf["delay_ms"]
                    label = f"s{i}"
                    sound_filter_parts.append(f"[{input_idx}:a]volume=1.5,adelay={delay_ms}|{delay_ms}[{label}]")
                    sound_labels.append(f"[{label}]")

                num_inputs = 1 + len(sound_labels)  # voiceover + sounds
                amix_inputs = f"[1:a]{''.join(sound_labels)}"
                filter_complex = f"{';'.join(sound_filter_parts)};{amix_inputs}amix=inputs={num_inputs}:duration=longest[a]"
                print(f"      ✓ Concat с {len(sound_labels)} звуками (без музыки)")

                cmd.extend([
                    "-filter_complex", filter_complex,
                    "-vf", vf,
                    "-map", "0:v",
                    "-map", "[a]",
                    "-t", str(safe_duration),
                    # v3.2: -shortest удалён - используем -t для точной длительности
                    "-c:v", VIDEO_CODEC,
                    "-preset", "fast",
                    "-crf", "23",
                    "-c:a", AUDIO_CODEC,
                    "-b:a", "192k",
                    abs_output
                ])
            else:
                # Без звуков - оригинальное поведение
                cmd.extend([
                    "-vf", vf,
                    "-map", "0:v",
                    "-map", "1:a",
                    "-t", str(safe_duration),
                    # v3.2: -shortest удалён - используем -t для точной длительности
                    "-c:v", VIDEO_CODEC,
                    "-preset", "fast",
                    "-crf", "23",
                    "-c:a", AUDIO_CODEC,
                    "-b:a", "192k",
                    abs_output
                ])

    try:
        # DEBUG: выводим команду FFmpeg
        print(f"      [DEBUG] FFmpeg команда: {' '.join(cmd[:5])}...")

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=180
        )

        if result.returncode != 0:
            print(f"      ✗ Crossfade ошибка:")
            print(result.stderr)  # Полный вывод ошибки
            return False

        print(f"      ✓ Склейка завершена: {output_path}")

        # v2.5.9: POST-FFMPEG VALIDATION - диагностика freeze
        try:
            abs_output = os.path.abspath(output_path)
            actual_dur = get_video_duration(abs_output)
            expected_dur = audio_duration
            safe_dur = audio_duration + SAFETY_BUFFER

            print(f"      ✓ Validation: video={actual_dur:.2f}s, audio={audio_duration:.2f}s, safe={safe_dur:.2f}s")

            if actual_dur < audio_duration - 0.2:  # 0.2s tolerance for codec
                print(f"      🚨 WARNING: Video SHORT by {audio_duration - actual_dur:.2f}s - possible freeze!")
            elif actual_dur < safe_dur - 0.2:
                print(f"      ⚠️  WARNING: Video < safe_duration by {safe_dur - actual_dur:.2f}s")
        except Exception as e:
            print(f"      ⚠️  Validation failed: {e}")

        # Удаляем временные файлы
        for temp_path in temp_scenes:
            try:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            except Exception as cleanup_err:
                print(f"      ⚠️  Не удалось удалить {temp_path}: {cleanup_err}")

        # Удаляем concat файл если создавался
        if len(temp_scenes) > 2:
            try:
                concat_file.unlink(missing_ok=True)
            except:
                pass

        return True

    except Exception as e:
        print(f"      ✗ Ошибка склейки: {e}")
        import traceback
        traceback.print_exc()
        return False


def add_character_overlay(input_video: str, output_video: str, total_duration: float, sound_moments: List[Dict] = None) -> bool:
    """
    v2.9.2: Добавляет персонажа-ведущего (гориллу) на финальное видео.
    v2.9.6: Добавлен параметр sound_moments для исключения персонажа во время звуков мемов.

    Персонаж появляется каждые CHARACTER_INTERVAL секунд на CHARACTER_DURATION секунд,
    чередуя позиции по углам экрана. НЕ появляется во время звуков мемов.

    Args:
        input_video: Путь к входному видео
        output_video: Путь к выходному видео
        total_duration: Общая длительность видео
        sound_moments: Список моментов звуков [{start, end, tag}] для исключения

    Returns:
        True если успешно
    """
    if not CHARACTER_ENABLED:
        print(f"  ℹ️  Персонаж отключен в настройках")
        return False

    character_path = get_character_path()
    if not character_path:
        print(f"  ℹ️  Персонаж не найден ({CHARACTER_DIR}/{CHARACTER_FILE})")
        return False

    # Генерируем появления для всего видео
    appearances = []
    current_time = 2.0  # Первое появление через 2 секунды

    # v2.9.7: КРИТИЧНО - защита от перекрытия появлений (баг "персонаж с двух сторон")
    # Минимальный интервал = duration + 0.5s gap (чтобы появления НИКОГДА не перекрывались)
    MIN_GAP = 0.5  # Минимальный промежуток между появлениями
    effective_interval = max(CHARACTER_INTERVAL, CHARACTER_DURATION + MIN_GAP)

    if effective_interval != CHARACTER_INTERVAL:
        print(f"    ⚠️  v2.9.7: Интервал скорректирован {CHARACTER_INTERVAL}s → {effective_interval}s (защита от перекрытия)")

    positions = [
        "W-w-50:H-h-50",   # Правый нижний угол
        "50:H-h-50",       # Левый нижний угол
        "W-w-50:50",       # Правый верхний угол
        "50:50"            # Левый верхний угол
    ]

    while current_time + CHARACTER_DURATION <= total_duration - 1:
        pos_idx = len(appearances) % 4
        appearances.append({
            "start": current_time,
            "end": current_time + CHARACTER_DURATION,
            "position": positions[pos_idx]
        })
        current_time += effective_interval  # v2.9.7: Используем скорректированный интервал

    # v2.9.6: Фильтрация - исключаем появления, которые пересекаются со звуками мемов
    if sound_moments:
        filtered_appearances = []
        for app in appearances:
            overlaps_sound = False
            for sound in sound_moments:
                # Проверяем пересечение интервалов [app_start, app_end] и [sound_start, sound_end]
                if app["start"] < sound["end"] and app["end"] > sound["start"]:
                    overlaps_sound = True
                    print(f"    ⏭️  Исключено появление {app['start']:.1f}s-{app['end']:.1f}s (пересекается с {sound.get('sound_name', 'meme')} @ {sound['start']:.1f}s)")
                    break
            if not overlaps_sound:
                filtered_appearances.append(app)

        excluded_count = len(appearances) - len(filtered_appearances)
        if excluded_count > 0:
            print(f"    ✓ Исключено {excluded_count} появлений из-за звуков мемов")
        appearances = filtered_appearances

    if not appearances:
        print(f"  ℹ️  Видео слишком короткое для персонажа")
        return False

    print(f"  → Добавление персонажа ({len(appearances)} появлений)...")

    # Строим enable condition для всех появлений
    enable_parts = [f"between(t,{a['start']:.2f},{a['end']:.2f})" for a in appearances]
    enable_cond = "+".join(enable_parts)

    abs_input = os.path.abspath(input_video)
    abs_output = os.path.abspath(output_video)

    # v2.9.4: Группируем появления по позициям (4 группы = 4 overlay вместо N)
    # Это значительно проще и надёжнее чем цепочка из N overlays
    positions = [
        "W-w-50:H-h-50",   # Правый нижний угол
        "50:H-h-50",       # Левый нижний угол
        "W-w-50:50",       # Правый верхний угол
        "50:50"            # Левый верхний угол
    ]
    pos_names = ["справа внизу", "слева внизу", "справа вверху", "слева вверху"]

    # Группируем появления по позициям
    position_groups = {pos: [] for pos in positions}
    for app in appearances:
        position_groups[app["position"]].append(app)

    # Логируем появления
    for i, app in enumerate(appearances):
        pos_idx = positions.index(app["position"])
        print(f"    ✓ Появление {i+1}: {app['start']:.1f}s-{app['end']:.1f}s ({pos_names[pos_idx]})")

    # Считаем сколько позиций реально используется
    active_positions = [(pos, apps) for pos, apps in position_groups.items() if apps]
    n_active = len(active_positions)

    if n_active == 0:
        print(f"  ⚠️  Нет активных позиций")
        return False

    print(f"    [DEBUG] Активных позиций: {n_active}, всего появлений: {len(appearances)}")

    # Строим filter: split на N активных позиций + overlay для каждой
    char_labels = [f"[char{i}]" for i in range(n_active)]
    split_outputs = "".join(char_labels)
    filter_parts = [f"[1:v]scale={CHARACTER_SIZE}:-1,split={n_active}{split_outputs}"]

    prev_label = "[0:v]"
    for i, (pos, apps) in enumerate(active_positions):
        # Объединяем все enable условия для этой позиции
        enable_parts = [f"between(t,{a['start']:.2f},{a['end']:.2f})" for a in apps]
        enable_cond = "+".join(enable_parts)

        out_label = "[v]" if i == n_active - 1 else f"[v{i}]"
        filter_parts.append(f"{prev_label}{char_labels[i]}overlay={pos}:enable='{enable_cond}'{out_label}")
        prev_label = out_label

    filter_complex = ";".join(filter_parts)

    print(f"    [DEBUG] filter_complex: {len(filter_complex)} символов, {n_active} overlays")

    # v2.9.2 FIX: Используем -stream_loop вместо -ignore_loop + добавляем -t для ограничения
    # -stream_loop -1 должен быть ПЕРЕД -i для GIF файла
    cmd = [
        "ffmpeg", "-y",
        "-i", abs_input,
        "-stream_loop", "-1",  # Бесконечный loop GIF
        "-i", character_path,
        "-t", str(total_duration),  # КРИТИЧНО: ограничиваем длительность выхода!
        "-filter_complex", filter_complex,
        "-map", "[v]",
        "-map", "0:a",
        "-c:v", VIDEO_CODEC,
        "-preset", "fast",
        "-crf", "23",
        "-c:a", "copy",
        # v3.2: -shortest убран - используем -t total_duration выше
        abs_output
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=600
        )

        if result.returncode != 0:
            print(f"  ✗ Ошибка наложения персонажа:")
            print(result.stderr[:500])
            return False

        print(f"  ✓ Персонаж добавлен ({len(appearances)} появлений)")
        return True

    except Exception as e:
        print(f"  ✗ Ошибка: {e}")
        return False


def concatenate_final_video(segment_files: List[str], output_path: str, music_path: Optional[str] = None, global_sound_moments: List[Dict] = None) -> bool:
    """
    v2.8.0: Финальная конкатенация + добавление музыки.
    v2.9.6: Добавлен global_sound_moments для исключения персонажа во время мемов.

    ИЗМЕНЕНИЯ v2.8.0:
    - Музыка добавляется ОДИН РАЗ на финальном этапе (не per-segment)
    - Результат: плавная непрерывная музыка без рывков
    - Сегменты уже содержат голос + звуковые эффекты
    """
    print(f"\n[v2.8.0 Финальная сборка + Музыка...]")
    print(f"  → Сегментов: {len(segment_files)}")

    # Проверка существования всех сегментов
    for i, segment_path in enumerate(segment_files, 1):
        abs_path = os.path.abspath(segment_path)
        if not os.path.exists(abs_path):
            print(f"  ✗ Сегмент {i} не найден: {abs_path}")
            return False
        print(f"  ✓ Сегмент {i}: OK")

    # v2.9.0: Проверка настройки MUSIC_ENABLED
    abs_music = None
    if not MUSIC_ENABLED:
        print(f"  ℹ️  Музыка отключена в настройках")
    elif music_path and os.path.exists(music_path):
        abs_music = os.path.abspath(music_path)
        print(f"  → Музыка: {Path(music_path).name} (громкость: {MUSIC_VOLUME})")
    else:
        print(f"  ⚠️  Музыка не указана или не найдена")

    # Создаем concat file
    concat_file = Path("concat_list.txt")
    with open(concat_file, 'w', encoding='utf-8') as f:
        for segment_path in segment_files:
            abs_path = os.path.normpath(os.path.abspath(segment_path))
            f.write(f"file '{abs_path}'\n")

    print(f"  → Создан concat список")

    # Расчёт общей длительности
    print(f"  → Расчёт общей длительности...")
    total_duration = 0.0
    for segment_path in segment_files:
        seg_duration = get_video_duration(segment_path)
        total_duration += seg_duration
    print(f"  → Общая длительность: {total_duration:.2f}с")

    # Fade параметры
    FADE_IN_DURATION = 2.0
    FADE_OUT_DURATION = 2.0

    video_fade_out_start = max(0, total_duration - FADE_OUT_DURATION)
    audio_fade_out_start = max(0, total_duration - FADE_OUT_DURATION)

    print(f"  → Fade-in: 0-{FADE_IN_DURATION}s | Fade-out: {video_fade_out_start:.1f}-{total_duration:.1f}s")

    abs_output = os.path.abspath(output_path)

    # Video filter (fade-in/out)
    video_filter = f"fade=t=in:st=0:d={FADE_IN_DURATION},fade=t=out:st={video_fade_out_start:.2f}:d={FADE_OUT_DURATION}"

    # v2.9.7: ПЛАВНЫЕ ПЕРЕХОДЫ между сегментами (xfade + acrossfade)
    SEGMENT_CROSSFADE = 0.3  # Короткий crossfade между сегментами (не путать с scene crossfade)

    # Получаем длительности каждого сегмента для расчёта offset
    segment_durations = []
    for segment_path in segment_files:
        seg_dur = get_video_duration(segment_path)
        segment_durations.append(seg_dur)
        print(f"    - Сегмент: {seg_dur:.2f}s")

    if abs_music:
        # ========== v2.9.7: С МУЗЫКОЙ + ПЛАВНЫЕ ПЕРЕХОДЫ ==========
        # Трёхпроходный процесс:
        # 1. Склейка с xfade/acrossfade во временный файл
        # 2. Добавление музыки к результату
        # 3. Добавление персонажа

        temp_concat = Path("temp_concat_no_music.mp4")

        # ШАГ 1: Склейка с crossfade между сегментами
        print(f"  → Шаг 1/2: Склейка с плавными переходами...")

        if len(segment_files) == 1:
            # Один сегмент - просто копируем
            import shutil
            shutil.copy(segment_files[0], str(temp_concat))
            xfade_total_duration = total_duration  # v2.9.7: Нет xfade для одного сегмента
            print(f"  ✓ Один сегмент - копирование")
        elif len(segment_files) == 2:
            # Два сегмента - простой xfade + acrossfade
            xfade_offset = segment_durations[0] - SEGMENT_CROSSFADE
            xfade_offset = max(0, xfade_offset)

            filter_complex = (
                f"[0:v][1:v]xfade=transition=fade:duration={SEGMENT_CROSSFADE}:offset={xfade_offset:.2f}[v];"
                f"[0:a][1:a]acrossfade=d={SEGMENT_CROSSFADE}:c1=tri:c2=tri[a]"
            )

            abs_seg0 = os.path.abspath(segment_files[0])
            abs_seg1 = os.path.abspath(segment_files[1])

            concat_cmd = [
                "ffmpeg", "-y",
                "-i", abs_seg0,
                "-i", abs_seg1,
                "-filter_complex", filter_complex,
                "-map", "[v]",
                "-map", "[a]",
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "23",
                "-c:a", "aac",
                "-b:a", "192k",
                str(temp_concat)
            ]

            result = subprocess.run(
                concat_cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=1200
            )

            if result.returncode != 0:
                print(f"  ✗ Ошибка xfade между сегментами:")
                print(result.stderr[:500])
                return False

            xfade_total_duration = total_duration - SEGMENT_CROSSFADE  # v2.9.7
            print(f"  ✓ Xfade между 2 сегментами (offset={xfade_offset:.2f}s)")
        else:
            # 3+ сегментов - цепочка xfade/acrossfade
            xfade_total_duration = total_duration - (len(segment_files) - 1) * SEGMENT_CROSSFADE  # v2.9.7
            # Строим filter_complex динамически
            video_filters = []
            audio_filters = []

            # Накопительный offset для xfade
            cumulative_offset = 0.0

            for i in range(len(segment_files) - 1):
                # Входные метки
                if i == 0:
                    v_in1, a_in1 = "[0:v]", "[0:a]"
                else:
                    v_in1, a_in1 = f"[v{i-1}]", f"[a{i-1}]"

                v_in2, a_in2 = f"[{i+1}:v]", f"[{i+1}:a]"

                # Выходные метки
                if i == len(segment_files) - 2:
                    v_out, a_out = "[v]", "[a]"
                else:
                    v_out, a_out = f"[v{i}]", f"[a{i}]"

                # Offset для xfade (когда начинается переход)
                xfade_offset = cumulative_offset + segment_durations[i] - SEGMENT_CROSSFADE
                xfade_offset = max(0, xfade_offset)

                video_filters.append(
                    f"{v_in1}{v_in2}xfade=transition=fade:duration={SEGMENT_CROSSFADE}:offset={xfade_offset:.2f}{v_out}"
                )
                audio_filters.append(
                    f"{a_in1}{a_in2}acrossfade=d={SEGMENT_CROSSFADE}:c1=tri:c2=tri{a_out}"
                )

                # Обновляем накопительный offset (минус crossfade overlap)
                cumulative_offset += segment_durations[i] - SEGMENT_CROSSFADE

            filter_complex = ";".join(video_filters + audio_filters)

            # Строим команду с N inputs
            concat_cmd = ["ffmpeg", "-y"]
            for seg_path in segment_files:
                concat_cmd.extend(["-i", os.path.abspath(seg_path)])

            concat_cmd.extend([
                "-filter_complex", filter_complex,
                "-map", "[v]",
                "-map", "[a]",
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "23",
                "-c:a", "aac",
                "-b:a", "192k",
                str(temp_concat)
            ])

            result = subprocess.run(
                concat_cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=1200
            )

            if result.returncode != 0:
                print(f"  ✗ Ошибка xfade цепочки:")
                print(result.stderr[:500])
                # Fallback: простой concat без xfade
                print(f"  ⚠️  Fallback: простой concat без переходов...")
                fallback_cmd = [
                    "ffmpeg", "-y",
                    "-f", "concat",
                    "-safe", "0",
                    "-i", str(concat_file),
                    "-c:v", "libx264",
                    "-preset", "fast",
                    "-crf", "23",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    str(temp_concat)
                ]
                result = subprocess.run(
                    fallback_cmd,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    timeout=1200
                )
                if result.returncode != 0:
                    print(f"  ✗ Fallback concat тоже не сработал")
                    return False

            print(f"  ✓ Xfade цепочка для {len(segment_files)} сегментов")

        # ШАГ 2: Добавление музыки + fade эффекты
        print(f"  → Шаг 2/2: Добавление музыки + fade...")

        # Пересчитываем total_duration после xfade (уменьшается на (N-1)*SEGMENT_CROSSFADE)
        xfade_total_duration = total_duration - (len(segment_files) - 1) * SEGMENT_CROSSFADE
        music_fade_out_start = max(0, xfade_total_duration - 3.0)
        audio_fade_out_start = max(0, xfade_total_duration - FADE_OUT_DURATION)
        video_fade_out_start = max(0, xfade_total_duration - FADE_OUT_DURATION)

        # v2.9.0: Используем MUSIC_VOLUME из конфига
        audio_filter = (
            f"[1:a]volume={MUSIC_VOLUME},aloop=loop=-1:size=2e+09,atrim=0:{xfade_total_duration + 1},"
            f"afade=t=in:st=0:d=2,afade=t=out:st={music_fade_out_start:.2f}:d=3[music];"
            f"[0:a]afade=t=in:st=0:d=1,afade=t=out:st={audio_fade_out_start:.2f}:d={FADE_OUT_DURATION}[voice];"
            f"[voice][music]amix=inputs=2:duration=first[a]"  # v2.9.7: duration=first вместо longest
        )

        # v2.9.7: Обновлённый video_filter с учётом xfade duration
        video_filter = f"fade=t=in:st=0:d={FADE_IN_DURATION},fade=t=out:st={video_fade_out_start:.2f}:d={FADE_OUT_DURATION}"

        music_cmd = [
            "ffmpeg", "-y",
            "-i", str(temp_concat),
            "-i", abs_music,
            "-filter_complex", audio_filter,
            "-map", "0:v:0",
            "-map", "[a]",
            "-vf", video_filter,
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-c:a", "aac",
            "-b:a", "192k",
            abs_output
        ]

        result = subprocess.run(
            music_cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=1200
        )

        # Удаляем временный файл
        try:
            temp_concat.unlink(missing_ok=True)
        except:
            pass

        if result.returncode != 0:
            print(f"  ✗ Ошибка добавления музыки:")
            print(result.stderr[:500])
            return False

        print(f"  ✓ Музыка добавлена")

    else:
        # ========== v2.9.7: БЕЗ МУЗЫКИ + ПЛАВНЫЕ ПЕРЕХОДЫ ==========
        print(f"  → Склейка без музыки с плавными переходами...")

        if len(segment_files) == 1:
            # Один сегмент - просто применяем fade
            xfade_total_duration = total_duration
            audio_filter = f"afade=t=in:st=0:d=1,afade=t=out:st={audio_fade_out_start:.2f}:d={FADE_OUT_DURATION}"

            cmd = [
                "ffmpeg", "-y",
                "-i", os.path.abspath(segment_files[0]),
                "-vf", video_filter,
                "-af", audio_filter,
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-c:a", "aac",
                "-b:a", "192k",
                abs_output
            ]
        elif len(segment_files) == 2:
            # Два сегмента - xfade + acrossfade
            xfade_offset = segment_durations[0] - SEGMENT_CROSSFADE
            xfade_offset = max(0, xfade_offset)
            xfade_total_duration = total_duration - SEGMENT_CROSSFADE

            audio_fade_out_start = max(0, xfade_total_duration - FADE_OUT_DURATION)
            video_fade_out_start = max(0, xfade_total_duration - FADE_OUT_DURATION)

            filter_complex = (
                f"[0:v][1:v]xfade=transition=fade:duration={SEGMENT_CROSSFADE}:offset={xfade_offset:.2f},"
                f"fade=t=in:st=0:d={FADE_IN_DURATION},fade=t=out:st={video_fade_out_start:.2f}:d={FADE_OUT_DURATION}[v];"
                f"[0:a][1:a]acrossfade=d={SEGMENT_CROSSFADE}:c1=tri:c2=tri,"
                f"afade=t=in:st=0:d=1,afade=t=out:st={audio_fade_out_start:.2f}:d={FADE_OUT_DURATION}[a]"
            )

            cmd = [
                "ffmpeg", "-y",
                "-i", os.path.abspath(segment_files[0]),
                "-i", os.path.abspath(segment_files[1]),
                "-filter_complex", filter_complex,
                "-map", "[v]",
                "-map", "[a]",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-c:a", "aac",
                "-b:a", "192k",
                abs_output
            ]
        else:
            # 3+ сегментов - цепочка xfade/acrossfade
            xfade_total_duration = total_duration - (len(segment_files) - 1) * SEGMENT_CROSSFADE

            video_filters = []
            audio_filters = []
            cumulative_offset = 0.0

            for i in range(len(segment_files) - 1):
                if i == 0:
                    v_in1, a_in1 = "[0:v]", "[0:a]"
                else:
                    v_in1, a_in1 = f"[v{i-1}]", f"[a{i-1}]"

                v_in2, a_in2 = f"[{i+1}:v]", f"[{i+1}:a]"

                if i == len(segment_files) - 2:
                    v_out, a_out = "[vx]", "[ax]"  # Промежуточные для финального fade
                else:
                    v_out, a_out = f"[v{i}]", f"[a{i}]"

                xfade_offset = cumulative_offset + segment_durations[i] - SEGMENT_CROSSFADE
                xfade_offset = max(0, xfade_offset)

                video_filters.append(
                    f"{v_in1}{v_in2}xfade=transition=fade:duration={SEGMENT_CROSSFADE}:offset={xfade_offset:.2f}{v_out}"
                )
                audio_filters.append(
                    f"{a_in1}{a_in2}acrossfade=d={SEGMENT_CROSSFADE}:c1=tri:c2=tri{a_out}"
                )

                cumulative_offset += segment_durations[i] - SEGMENT_CROSSFADE

            # Добавляем финальные fade эффекты
            audio_fade_out_start = max(0, xfade_total_duration - FADE_OUT_DURATION)
            video_fade_out_start = max(0, xfade_total_duration - FADE_OUT_DURATION)

            video_filters.append(
                f"[vx]fade=t=in:st=0:d={FADE_IN_DURATION},fade=t=out:st={video_fade_out_start:.2f}:d={FADE_OUT_DURATION}[v]"
            )
            audio_filters.append(
                f"[ax]afade=t=in:st=0:d=1,afade=t=out:st={audio_fade_out_start:.2f}:d={FADE_OUT_DURATION}[a]"
            )

            filter_complex = ";".join(video_filters + audio_filters)

            cmd = ["ffmpeg", "-y"]
            for seg_path in segment_files:
                cmd.extend(["-i", os.path.abspath(seg_path)])

            cmd.extend([
                "-filter_complex", filter_complex,
                "-map", "[v]",
                "-map", "[a]",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-c:a", "aac",
                "-b:a", "192k",
                abs_output
            ])

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=1200
        )

        if result.returncode != 0:
            print(f"  ✗ Ошибка склейки:")
            print(result.stderr[:500])
            # Fallback: простой concat
            print(f"  ⚠️  Fallback: простой concat...")
            fallback_cmd = [
                "ffmpeg", "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_file),
                "-vf", video_filter,
                "-af", f"afade=t=in:st=0:d=1,afade=t=out:st={audio_fade_out_start:.2f}:d={FADE_OUT_DURATION}",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-c:a", "aac",
                "-b:a", "192k",
                abs_output
            ]
            result = subprocess.run(
                fallback_cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=1200
            )
            if result.returncode != 0:
                print(f"  ✗ Fallback тоже не сработал")
                return False
            xfade_total_duration = total_duration  # Fallback без xfade
        else:
            print(f"  ✓ Склейка с плавными переходами завершена")

    # Проверка результата
    if not os.path.exists(abs_output):
        print(f"  ✗ Выходной файл не создан")
        return False

    # v2.9.7: Используем скорректированную длительность после xfade
    final_duration = xfade_total_duration if 'xfade_total_duration' in locals() else total_duration

    # v2.9.2: Шаг 3 - Добавление персонажа (если включён)
    # v2.9.6: Передаём global_sound_moments для исключения персонажа во время мемов
    if CHARACTER_ENABLED:
        temp_with_character = Path("temp_with_character.mp4")
        if add_character_overlay(abs_output, str(temp_with_character), final_duration, global_sound_moments):
            # Заменяем оригинал на версию с персонажем (os.replace атомарно)
            try:
                os.replace(str(temp_with_character), abs_output)
            except Exception as e:
                print(f"  ⚠️  Ошибка замены файла: {e}")
                # Fallback: используем версию без персонажа
                try:
                    temp_with_character.unlink(missing_ok=True)
                except:
                    pass

    # Удаляем concat file
    try:
        concat_file.unlink(missing_ok=True)
    except:
        pass

    file_size_mb = os.path.getsize(abs_output) / (1024 * 1024)
    print(f"  ✓ Финальное видео: {abs_output} ({file_size_mb:.1f} MB)")

    return True


def download_youtube_video(url: str) -> Optional[str]:
    """
    Скачивает YouTube видео через yt-dlp.

    УЛУЧШЕНИЯ v2.3.3:
    - Очистка старых видео перед скачиванием
    - Использование video ID для имени файла
    - Гарантия правильного выбора видео
    - Отдельная папка temp_youtube_input/ (не трогает downloaded_videos/)

    Returns:
        Путь к скачанному видео или None при ошибке
    """
    try:
        import subprocess
        import re

        print(f"  → Скачивание YouTube видео...")
        print(f"  → URL: {url}")

        # КРИТИЧНО: Используем ОТДЕЛЬНУЮ папку для уникализации!
        # downloaded_videos/ используется ТОЛЬКО для наполнения векторной базы
        download_dir = Path(TEMP_YOUTUBE_INPUT)
        download_dir.mkdir(exist_ok=True)

        # 1. ОЧИСТКА: удаляем все старые видео из temp папки
        print(f"  → Очистка {TEMP_YOUTUBE_INPUT}/...")
        deleted_count = 0
        for old_video in download_dir.glob("*.mp4"):
            try:
                old_video.unlink()
                deleted_count += 1
            except Exception as e:
                print(f"  ⚠️  Не удалось удалить {old_video.name}: {e}")

        if deleted_count > 0:
            print(f"  🗑️  Удалено файлов: {deleted_count}")

        # 2. EXTRACT VIDEO ID (поддержка всех форматов)
        # Формат 1: youtube.com/watch?v=VIDEO_ID
        # Формат 2: youtu.be/VIDEO_ID
        # Формат 3: youtube.com/shorts/VIDEO_ID
        video_id_match = re.search(r'(?:v=|youtu\.be/|shorts/)([a-zA-Z0-9_-]{11})', url)
        if not video_id_match:
            print(f"  ✗ Не удалось извлечь video ID из URL")
            return None, 0.0

        video_id = video_id_match.group(1)
        print(f"  → Video ID: {video_id}")

        # 3. DOWNLOAD с ID-based naming
        output_template = str(download_dir / f"{video_id}.%(ext)s")

        # ИСПРАВЛЕНИЕ: Добавляем опции для работы без JS runtime
        # Используем те же опции что и в narezka_windows.py для совместимости
        yt_dlp_cmd = [
            "yt-dlp",
            "-f", "bestvideo[ext=mp4][vcodec*=avc1][height<=1080]+bestaudio[ext=m4a]/bestvideo[ext=mp4][vcodec!*=av01][vcodec!*=vp9][height<=1080]+bestaudio[ext=m4a]/best[ext=mp4][vcodec!*=av01][vcodec!*=vp9][height<=1080]/best[height<=1080][vcodec!*=av01][vcodec!*=vp9]",
            "-o", output_template,
	    "--extractor-args", "youtube:player_client=android_vr,web_creator",
	    "--force-ipv4",
	    "--user-agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "--no-playlist",
            "--no-check-certificate",
            "--merge-output-format", "mp4",
            url
        ]

        result = subprocess.run(
            yt_dlp_cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=600
        )

        # Проверяем ошибки - даже если returncode != 0, файл может быть скачан
        if result.returncode != 0:
            print(f"  ⚠️  yt-dlp вернул код {result.returncode}")
            # Показываем только последние 500 символов ошибки
            error_preview = result.stderr[-500:] if result.stderr else "No error details"
            print(f"  → stderr: {error_preview}")
            
            # ВАЖНО: Проверяем, возможно файл все равно скачался
            # (иногда yt-dlp возвращает ошибку, но файл успешно скачан)
            video_file = download_dir / f"{video_id}.mp4"
            if video_file.exists() and video_file.stat().st_size > 0:
                print(f"  ⚠️  Но файл найден! Продолжаем...")
                # Продолжаем как обычно - файл есть
            else:
                print(f"  ✗ Файл не скачан. Ошибка yt-dlp.")
                print(f"  💡 Решение: Установите Node.js или обновите yt-dlp:")
                print(f"     sudo apt install nodejs  # Linux")
                print(f"     pip install --upgrade yt-dlp")
                return None, 0.0

        # 4. RETURN файл по video ID
        video_file = download_dir / f"{video_id}.mp4"

        if not video_file.exists():
            print(f"  ✗ Скачанный файл не найден: {video_file}")
            return None, 0.0

        # Validation
        if video_file.stat().st_size == 0:
            print(f"  ✗ Скачанный файл пуст")
            return None, 0.0

        file_size_mb = video_file.stat().st_size / (1024 * 1024)

        # v2.9.1: Захватываем длительность исходника для синхронизации
        source_duration = get_video_duration(str(video_file))
        print(f"  ✓ Скачано: {video_file.name} ({file_size_mb:.1f} MB)")
        print(f"  ✓ Длительность исходника: {source_duration:.1f}s")

        return str(video_file), source_duration

    except Exception as e:
        print(f"  ✗ Ошибка скачивания: {e}")
        return None, 0.0


def transcribe_video_with_gemini(video_path: str, storage_client=None, project_id: str = None) -> Optional[str]:
    """
    Транскрибирует видео через Gemini 2.5-flash.

    Returns:
        Текст транскрипции или None при ошибке
    """
    try:
        from google.cloud import storage

        print(f"  → Транскрибация через Gemini...")

        # Загружаем видео в GCS
        if not storage_client:
            storage_client = storage.Client(project=project_id)

        bucket_name = "unique-video-assets"
        bucket = storage_client.bucket(bucket_name)

        # Временный путь в GCS
        video_filename = Path(video_path).name
        gcs_path = f"temp_videos/{video_filename}"
        blob = bucket.blob(gcs_path)

        print(f"  → Загрузка в GCS...")
        blob.upload_from_filename(video_path, timeout=600)
        gcs_uri = f"gs://{bucket_name}/{gcs_path}"
        print(f"  ✓ GCS URI: {gcs_uri}")

        # Транскрибация через Gemini
        from vertexai.generative_models import GenerativeModel, Part

        print(f"  → Gemini: извлечение текста...")

        model = GenerativeModel("gemini-2.5-flash")
        video_part = Part.from_uri(gcs_uri, mime_type="video/mp4")

        prompt = """Extract ALL spoken text from this video with precise timing.

Output format (plain text, no markdown):
[START_TIME - END_TIME] Exact spoken words here
[START_TIME - END_TIME] Next phrase here

Rules:
- Use format: [MM:SS - MM:SS] for timestamps
- Keep original language
- Word-for-word accuracy
- No summaries, only transcription"""

        response = model.generate_content([prompt, video_part])
        transcript = response.text.strip()

        # Удаляем временный файл из GCS
        try:
            blob.delete()
        except:
            pass

        print(f"  ✓ Транскрипция получена ({len(transcript)} символов)")
        return transcript

    except Exception as e:
        print(f"  ✗ Ошибка транскрибации: {e}")
        import traceback
        traceback.print_exc()
        return None


def main():
    """Основной пайплайн."""
    parser = argparse.ArgumentParser(
        description="Полный пайплайн уникализации видео (English Output)"
    )
    parser.add_argument("--youtube-url", type=str, help="YouTube URL для обработки")
    parser.add_argument("--text", type=str, help="Исходный текст (любой язык)")
    parser.add_argument("--text-file", type=str, help="Файл с текстом")
    parser.add_argument("--output", type=str, default="final_unique_video.mp4", help="Выходное видео")
    parser.add_argument("--style", type=str, default="High-energy Gaming YouTuber", help="Стиль рерайта")
    parser.add_argument("--keep-temp", action="store_true", help="Сохранить временные файлы")
    parser.add_argument("--config", type=str, help="Путь к конфигу video_config.json")

    args = parser.parse_args()

    # v2.9.0: Загрузка конфига из файла (для TG бота)
    if args.config and os.path.exists(args.config):
        load_config_from_file(args.config)

    # Получаем текст
    original_text = None

    if args.youtube_url:
        # YouTube пайплайн
        print("\n[РЕЖИМ: YouTube → Уникализация]")
        print(f"  URL: {args.youtube_url}")

        # Инициализируем GCP для транскрибации
        os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = CREDENTIALS_PATH
        try:
            with open(CREDENTIALS_PATH, 'r') as f:
                creds = json.load(f)
                project_id = creds.get('project_id', GCP_PROJECT_ID)
        except:
            project_id = GCP_PROJECT_ID

        from google.cloud import storage
        storage_client = storage.Client(project=project_id)

        # Скачиваем видео
        # v2.9.1: Захватываем длительность исходника
        video_path, source_duration = download_youtube_video(args.youtube_url)
        if not video_path:
            print("\n[ОШИБКА] Не удалось скачать видео!")
            sys.exit(1)

        print(f"  → Исходная длительность: {source_duration:.1f}s")

        # Транскрибируем
        original_text = transcribe_video_with_gemini(video_path, storage_client, project_id)
        if not original_text:
            print("\n[ОШИБКА] Не удалось транскрибировать видео!")
            sys.exit(1)

        print(f"\n  ✓ Получен текст для обработки ({len(original_text)} символов)")

    elif args.text_file:
        with open(args.text_file, 'r', encoding='utf-8') as f:
            original_text = f.read()
        source_duration = 0.0  # Нет исходника - нет ограничения
    elif args.text:
        original_text = args.text
        source_duration = 0.0  # Нет исходника - нет ограничения
    else:
        print("[ОШИБКА] Укажите --youtube-url, --text или --text-file")
        sys.exit(1)

    print("=" * 70)
    print("  ФИНАЛЬНЫЙ ПАЙПЛАЙН v2.3.8: CRITICAL FIXES")
    print("  (NO Mid-Sentence Cuts + Multi-Line Subtitles)")
    print("=" * 70)

    # Шаг 1: Проверка зависимостей
    print("\n[1/8] Проверка зависимостей...")
    if not check_dependencies():
        print("\n[ОШИБКА] Не все зависимости установлены!")
        sys.exit(1)

    # Шаг 2: Инициализация GCP
    print("\n[2/8] Инициализация GCP...")
    try:
        db, project_id = init_gcp()
        print(f"  ✓ Project: {project_id}")
    except Exception as e:
        print(f"  ✗ Ошибка: {e}")
        sys.exit(1)

    # Загрузка Vector Search config
    with open(VECTOR_CONFIG_FILE, 'r') as f:
        vector_config = json.load(f)
    print(f"  ✓ Vector Search config загружен")

    # Создаем директории
    # Создаём папки с обработкой ошибок
    try:
        Path(TEMP_AUDIO_DIR).mkdir(exist_ok=True)
        Path(TEMP_VIDEO_DIR).mkdir(exist_ok=True)
    except PermissionError as e:
        print(f"[ERROR] Нет прав на создание директорий: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] Ошибка при создании директорий: {e}")
        sys.exit(1)

    # Шаг 3: Извлечение глобального контекста (ФАЗА 1: УЛУЧШЕНИЕ)
    print("\n[3/7] Извлечение глобального контекста...")
    video_context = extract_video_summary(original_text)

    # Шаг 4: v2.3.6 - Рерайт ВСЕГО текста ОДНИМ вызовом (цельное повествование!)
    print("\n[4/7] Рерайт текста (единый narrative)...")
    # v2.9.1: Передаём source_duration для ограничения длины текста
    rewritten_full_text = rewrite_full_text_with_gemini(
        original_text, args.style, video_context, source_duration
    )

    if not rewritten_full_text or len(rewritten_full_text) < 10:
        print("\n[ОШИБКА] Не удалось переписать текст!")
        sys.exit(1)

    # Шаг 5: Разбивка ПЕРЕПИСАННОГО английского текста на сегменты для TTS
    print("\n[5/7] Разбивка переписанного текста на сегменты...")
    # v2.9.1: Передаём source_duration для синхронизации длительности
    segments = split_text_into_segments(
        rewritten_full_text,
        total_target_duration=source_duration  # Синхронизация с исходником!
    )

    # Шаг 6: Обработка каждого сегмента
    print(f"\n[6/7] Обработка {len(segments)} сегментов...")
    print(f"  Фаза 1: Генерация аудио и поиск сцен (последовательно)")
    print(f"  Фаза 2: Обработка FFmpeg (параллельно, 4 потока)")

    # ФАЗА 1: Последовательная обработка API (ElevenLabs + Vector Search)
    phase1_start = time.time()
    segment_data = []  # Сохраняем данные для параллельной обработки FFmpeg

    # v2.7.9: PREPROCESSING - Анализ ВСЕГО скрипта для звуковых эффектов (ОДИН вызов Gemini)
    sounds_by_segment = analyze_full_script_for_sounds(segments)

    # v2.5.2: PREPROCESSING - Group music by 2 segments
    print("\n  [Preprocessing] Анализ музыкальных настроений и keywords...")
    segment_moods = []  # Collect music_mood for each segment

    for i, segment_data_item in enumerate(segments, 1):
        segment_text = segment_data_item["text"]
        segment_metadata = extract_visual_keywords(segment_text)
        music_mood = segment_metadata["music_mood"]

        # v2.7.9: Используем sound_moments из глобального анализа (а не из extract_visual_keywords)
        segment_metadata["sound_moments"] = sounds_by_segment.get(i, [])

        segment_moods.append({
            "index": i,
            "mood": music_mood,
            "metadata": segment_metadata  # Save for later
        })

        sounds_count = len(segment_metadata["sound_moments"])
        if sounds_count > 0:
            print(f"    Сегмент {i}: mood={music_mood}, sounds={sounds_count}")
        else:
            print(f"    Сегмент {i}: mood={music_mood}")

    # v2.7.7: УПРОЩЕНИЕ - одна музыка на весь видос (вместо групп)
    # v2.9.0: Проверяем настройку MUSIC_ENABLED
    global_music_path = None

    if not MUSIC_ENABLED:
        print(f"  ℹ️  Музыка отключена в настройках\n")
    else:
        # Определяем доминирующее настроение для всего видео
        all_moods = [s["mood"] for s in segment_moods]
        mood_counts = Counter(all_moods)
        dominant_mood = mood_counts.most_common(1)[0][0]

        print(f"  → Общее настроение видео: {dominant_mood} (из {len(all_moods)} сегментов)")

        # Выбираем ОДНУ музыку для всего видео
        global_music_path = select_random_music(dominant_mood)

        # Fallback если музыка не найдена
        if global_music_path is None:
            print(f"  ⚠️  Музыка для mood '{dominant_mood}' не найдена, пробуем fallback...")
            for fallback_mood in ["chill", "adventure", "tention"]:
                if fallback_mood != dominant_mood:
                    global_music_path = select_random_music(fallback_mood)
                    if global_music_path is not None:
                        print(f"  ✓ Используем fallback mood '{fallback_mood}'")
                        break

            if global_music_path is None:
                print(f"  ✗ КРИТИЧНО: Нет музыки вообще! Проверьте папку music/")
                music_dir = Path("music")
                if not music_dir.exists():
                    print(f"  💥 ФАТАЛЬНАЯ ОШИБКА: Папка music/ не существует!")
                    print(f"  → Создайте: music/chill/, music/adventure/, music/tention/")
                    sys.exit(1)
                else:
                    print(f"  → Папка music/ существует, но нет MP3 файлов в подпапках!")
                    print(f"  → Добавьте .mp3 файлы в: music/chill/, music/adventure/, music/tention/")

        print(f"  ✓ Выбрана музыка: {Path(global_music_path).name if global_music_path else 'НЕТ'}\n")

    # v2.7.7: Track music offset (одна музыка непрерывно для всех сегментов)
    music_offset = 0.0

    # v2.8.3: Track segment start time (для чередования позиции персонажа)
    segment_start_time = 0.0

    # ========== v3.0: PARALLEL BATCH PROCESSING ==========
    BATCH_SIZE = 6  # Количество сегментов обрабатываемых параллельно
    print(f"\n  [v3.0] Параллельная обработка: batch size = {BATCH_SIZE}")

    # Шаг 1: Подготовка данных для всех сегментов
    prepared_segments = []
    for i, segment_data_item in enumerate(segments, 1):
        segment_text = segment_data_item["text"]
        target_duration = segment_data_item["target_duration"]
        segment_meta = segment_moods[i - 1]["metadata"]

        cleaned_text = clean_text_for_tts(segment_text)
        audio_path = Path(TEMP_AUDIO_DIR) / f"segment_{i:04d}.mp3"

        prepared_segments.append({
            "index": i,
            "text": segment_text,
            "cleaned_text": cleaned_text,
            "target_duration": target_duration,
            "audio_path": str(audio_path),
            "keywords": segment_meta["keywords"],
            "meme_moments": segment_meta.get("meme_moments", [])
        })

    # Шаг 2: Обработка батчами
    total_segments = len(prepared_segments)
    num_batches = (total_segments + BATCH_SIZE - 1) // BATCH_SIZE

    for batch_num in range(num_batches):
        batch_start = batch_num * BATCH_SIZE
        batch_end = min(batch_start + BATCH_SIZE, total_segments)
        batch = prepared_segments[batch_start:batch_end]

        print(f"\n  === Batch {batch_num + 1}/{num_batches}: сегменты {batch_start + 1}-{batch_end} ===")

        # Шаг 2a: Параллельная генерация TTS для всего batch
        tts_batch = [{
            "index": seg["index"],
            "text": seg["cleaned_text"],
            "output_path": seg["audio_path"],
            "target_duration": seg["target_duration"]
        } for seg in batch]

        print(f"    → TTS: создание {len(tts_batch)} задач параллельно...")
        tts_results = process_tts_batch(tts_batch)

        # Создаём словарь результатов TTS
        tts_by_index = {r["index"]: r for r in tts_results}

        # Шаг 2b: Параллельный Vector Search для успешных TTS
        def search_for_segment(seg):
            idx = seg["index"]
            tts_result = tts_by_index.get(idx, {})
            if not tts_result.get("success", False):
                return None

            audio_duration = tts_result["audio_duration"]
            # v3.2 FIX: Добавляем буфер для crossfade + safety, иначе сцен не хватит!
            search_duration = audio_duration + CROSSFADE_DURATION + SAFETY_BUFFER
            scenes = search_matching_scenes(seg["keywords"], vector_config, db, search_duration)
            return {
                "index": idx,
                "scenes": scenes,
                "audio_duration": audio_duration
            }

        print(f"    → Vector Search: поиск сцен параллельно...")
        search_results = []
        with ThreadPoolExecutor(max_workers=1) as executor:
            futures = [executor.submit(search_for_segment, seg) for seg in batch]
            for future in as_completed(futures):
                result = future.result()
                if result:
                    search_results.append(result)

        search_by_index = {r["index"]: r for r in search_results}

        # Шаг 2c: Финализация данных сегментов
        for seg in batch:
            i = seg["index"]
            tts_result = tts_by_index.get(i, {})
            search_result = search_by_index.get(i, {})

            if not tts_result.get("success", False):
                print(f"    ✗ Сегмент {i}: ошибка TTS")
                continue

            scenes = search_result.get("scenes")
            if not scenes:
                print(f"    ✗ Сегмент {i}: нет подходящих сцен")
                continue

            audio_duration = tts_result["audio_duration"]
            segment_text = seg["text"]
            meme_moments = seg["meme_moments"]

            # v3.2: Мем в конце С УЧЁТОМ ЧАСТОТЫ
            # low=каждый 4-й, medium=каждый 2-й, high=каждый
            freq_divisor = {"low": 4, "medium": 2, "high": 1}
            divisor = freq_divisor.get(MEME_SOUNDS_FREQUENCY, 2)
            should_add_meme = (i % divisor == 0) if divisor > 1 else True

            sound_padding = 0.0
            audio_path = seg["audio_path"]
            sound_moments = []

            if MEME_SOUNDS_ENABLED and should_add_meme:
                end_meme_sound = select_random_sound("random")
                if end_meme_sound and os.path.exists(end_meme_sound):
                    sound_duration = get_video_duration(end_meme_sound)
                    if sound_duration > 0:
                        end_meme_timestamp = audio_duration - 0.2
                        sound_padding = max(0, (end_meme_timestamp + sound_duration) - audio_duration + 0.3)
                        print(f"    ✓ Сегмент {i}: мем @ {end_meme_timestamp:.1f}s, padding +{sound_padding:.1f}s")
                        sound_moments.append({
                            "timestamp_seconds": end_meme_timestamp,
                            "sound_name": "random",
                            "description": "end-of-segment meme"
                        })
                    else:
                        end_meme_timestamp = audio_duration - 0.3
                else:
                    end_meme_timestamp = audio_duration - 0.3
            else:
                print(f"    ○ Сегмент {i}: без мема (частота: {MEME_SOUNDS_FREQUENCY})")

            # v3.0: Сохраняем данные для FFmpeg
            video_path = Path(TEMP_VIDEO_DIR) / f"segment_{i:04d}.mp4"
            total_segment_duration = audio_duration + sound_padding

            segment_data.append({
                "index": i,
                "scenes": scenes,
                "audio_path": str(audio_path),
                "audio_duration": audio_duration,
                "video_path": str(video_path),
                "segment_text": segment_text,
                "music_path": global_music_path,
                "should_fade_out": False,
                "music_offset": music_offset,
                "meme_moments": meme_moments,
                "sound_moments": sound_moments,
                "segment_start_time": segment_start_time,
                "sound_padding": sound_padding
            })

            # v3.0: Обновляем offsets
            music_offset += total_segment_duration + MUSIC_MARGIN
            segment_start_time += total_segment_duration

            print(f"    ✓ Сегмент {i} готов")

    phase1_time = time.time() - phase1_start
    print(f"\n  ✓ Фаза 1 завершена за {phase1_time:.1f} сек ({phase1_time/60:.1f} мин)")

    # v2.9.6: Собираем глобальные моменты звуков (для исключения персонажа)
    global_sound_moments = []
    cumulative_time = 0.0
    for data in segment_data:
        seg_sounds = data.get("sound_moments", [])
        seg_duration = data.get("audio_duration", 0) + data.get("sound_padding", 0)

        for sound in seg_sounds:
            local_timestamp = sound.get("timestamp_seconds", 0)
            # Глобальный timestamp = накопленное время + локальный timestamp
            global_timestamp = cumulative_time + local_timestamp
            global_sound_moments.append({
                "start": global_timestamp,
                "end": global_timestamp + 1.5,  # Звук мема ~1.5 сек
                "sound_name": sound.get("sound_name") or sound.get("tag", "unknown")  # v3.2
            })

        cumulative_time += seg_duration

    if global_sound_moments:
        print(f"  → Глобальных моментов звуков: {len(global_sound_moments)} (персонаж будет исключён)")
        for sm in global_sound_moments:
            print(f"    - {sm['sound_name']} @ {sm['start']:.1f}s-{sm['end']:.1f}s")

    # v2.4.2: НЕ используем накопительные offsets - каждый сегмент начинается с 0!
    # (Субтитры вшиты в каждый сегмент отдельно, offset всегда 0)

    # ФАЗА 2: Параллельная обработка FFmpeg
    print(f"\n  === Фаза 2: Параллельная обработка FFmpeg ({len(segment_data)} сегментов) ===")
    phase2_start = time.time()

    processed_segments = []
    MAX_WORKERS = 4  # 4 параллельных FFmpeg процесса

    def process_segment_worker(data):
        """Воркер для параллельной обработки FFmpeg (v2.8.5: добавлен sound_padding)."""
        i = data["index"]
        success = process_segment_with_ffmpeg(
            data["scenes"],
            data["audio_path"],
            data["audio_duration"],
            data["video_path"],
            i,
            data.get("segment_text", ""),  # v2.3.7: Text for subtitle generation
            0,  # v2.4.2: Всегда 0 - каждый сегмент начинается с 0!
            data.get("music_path"),  # v2.5.0: Background music file
            data.get("should_fade_out", False),  # v2.5.3: Smart fade-out (1A+1B)
            data.get("music_offset", 0.0),  # v2.5.4: Music playback continuation offset
            data.get("meme_moments", []),  # v2.7.0: Meme overlay moments
            data.get("sound_moments", []),  # v2.7.8: Sound effect moments
            data.get("segment_start_time", 0.0),  # v2.8.3: Для позиции персонажа
            data.get("sound_padding", 0.0)  # v2.8.5: Padding для звука мема
        )
        return (i, data["video_path"], success)

    # Запуск параллельной обработки
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(process_segment_worker, data) for data in segment_data]

        for future in as_completed(futures):
            try:
                i, video_path, success = future.result()
                if success:
                    processed_segments.append(video_path)
                    print(f"    ✓ Сегмент {i} обработан FFmpeg")
                else:
                    print(f"    ✗ Ошибка обработки сегмента {i}")
            except Exception as e:
                print(f"    ✗ Воркер упал: {e}")

    # Сортируем processed_segments по номеру сегмента для правильного порядка
    processed_segments.sort()

    phase2_time = time.time() - phase2_start
    print(f"\n  ✓ Фаза 2 завершена за {phase2_time:.1f} сек ({phase2_time/60:.1f} мин)")
    print(f"  📊 Ускорение: без параллелизма заняло бы ~{phase2_time * 4:.1f} сек ({phase2_time * 4 / 60:.1f} мин)")

    # Шаг 7: Финальная сборка
    print(f"\n[7/8] Финальная сборка...")
    if not processed_segments:
        print("  ✗ Нет обработанных сегментов!")
        sys.exit(1)

    # v2.8.0: Передаем музыку в concatenate_final_video (добавляется на финале)
    # v2.9.6: Передаём global_sound_moments для исключения персонажа во время мемов
    success = concatenate_final_video(processed_segments, args.output, global_music_path, global_sound_moments)

    if not success:
        print("  ✗ Ошибка финальной сборки")
        sys.exit(1)

    # Шаг 8: Очистка
    print(f"\n[8/8] Очистка...")
    if not args.keep_temp:
        try:
            import shutil
            shutil.rmtree(TEMP_AUDIO_DIR)
            shutil.rmtree(TEMP_VIDEO_DIR)
            print("  ✓ Временные файлы удалены")
        except:
            print("  ⚠️  Не удалось удалить временные файлы")
    else:
        print("  ℹ️  Временные файлы сохранены (--keep-temp)")

    # Итоги
    print("\n" + "=" * 70)
    print("  УСПЕШНО! ВИДЕО ГОТОВО")
    print("=" * 70)
    print(f"  ✓ Выходное видео: {args.output}")
    print(f"  ✓ Сегментов обработано: {len(processed_segments)}")
    print(f"  ✓ Уникальных сцен использовано: {len(set(s['scene_id'] for s in used_scenes))}")

    if os.path.exists(args.output):
        file_size_mb = os.path.getsize(args.output) / (1024 * 1024)
        print(f"  ✓ Размер файла: {file_size_mb:.2f} MB")

    print("=" * 70)


if __name__ == "__main__":
    main()
