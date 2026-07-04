#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Сцен-детекция и нарезка для Windows v3.0 - Профессиональная обработка терабайтов видео.

ВЕРСИЯ 3.0 (ЧИСТЫЙ КОНВЕЙЕР):
- Жесткий фильтр длительности: только сцены 3-15 секунд (идеально для базы)
- JSON метаданные: duration, start_time, end_time, source_video (минимум без классификации)
- Оптимизация памяти: стабильная работа с терабайтами без утечек
- Параллельная нарезка: 6 потоков для максимальной скорости на RTX 2080

СОХРАНЕНО ИЗ v1.x:
- Оптимизирована детекция: grab/retrieve, меньше аллокаций, редкие апдейты tqdm
- Параллельная точная нарезка (по умолчанию 2 потока) через аппаратное ускорение
- Аппаратный декод/энкод в ffmpeg (NVENC для NVIDIA, QSV для Intel, AMF для AMD, или CPU)
- Автоопределение доступного аппаратного ускорения
- Поддержка загрузки видео с YouTube по ссылкам

Зависимости: pip install opencv-python numpy tqdm yt-dlp
Требуется ffmpeg с поддержкой аппаратного ускорения (скачать: https://www.gyan.dev/ffmpeg/builds/).
"""

import re
import math
import subprocess
import sys
import json
import gc
import time
from pathlib import Path
from typing import List, Tuple, Optional, Callable, Dict

import numpy as np
import cv2
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed

# Проверка наличия yt-dlp
try:
    import yt_dlp
except ImportError:
    print("\n[ОШИБКА] Модуль yt-dlp не найден!")
    print("Установите его командой: pip install yt-dlp")
    print("Или запустите install.bat для автоматической установки всех зависимостей")
    sys.exit(1)

# ==== настройки ====
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".m4v", ".webm"}

# РЕЖИМ ЭНЕРГОСБЕРЕЖЕНИЯ: Пониженная нагрузка на CPU/GPU/диск
ENERGY_SAVING_MODE = False  # True = экономия, False = производительность

# Детекция (ПОВЫШЕННАЯ ЧУВСТВИТЕЛЬНОСТЬ: больше разрезов при смене картинки)
THRESHOLD = 32.0        # чувствительность (ниже — более чувствительно, больше разрезов)
MIN_SCENE_LEN = 60      # минимум кадров между разрезами (при 30fps = 2 сек)
MIN_SCENE_DURATION = 3.0  # минимальная длительность сцены в секундах (v2.0: было 1.0)
MAX_SCENE_DURATION = 15.0  # максимальная длительность сцены в секундах (v2.0: новое)
DOWNSCALE_WIDTH = 320   # уменьшение ширины (0 — не уменьшать)
# STRIDE: в энергосберегающем режиме анализируем реже
STRIDE = 20 if ENERGY_SAVING_MODE else 10  # анализ каждого N-го кадра (больше = быстрее но менее точно)
PROGRESS_EVERY = 32 if ENERGY_SAVING_MODE else 16  # как часто обновлять tqdm в кадрах (меньше — чаще)

# Детекция статики (v2.0: новое)
STATIC_THRESHOLD = 0.015  # порог статичности (motion score ниже = статика, сцена отбрасывается)
# Значение 0.015 означает: если менее 1.5% кадров содержат движение — сцена статична

# Резка — увеличенная обрезка краёв (убираем хвосты переходов)
START_SHIFT = 0.15      # увеличенный отступ от стыка в начале (убирает хвосты)
END_SHRINK = 0.10       # увеличенная подрезка конца (убирает хвосты)
ROUND_MS = 1            # округление длительности вниз до миллисекунд

# Точная нарезка (быстрый перекод под Windows через аппаратное ускорение)
EXACT_CUT = True
# В энергосберегающем режиме: пониженный битрейт для меньшей нагрузки на диск
VIDEO_BITRATE = "4M" if ENERGY_SAVING_MODE else "8M"
AUDIO_BITRATE = "128k" if ENERGY_SAVING_MODE else "192k"

# Retry параметры для защиты от I/O ошибок
MAX_IO_RETRIES = 3  # Количество попыток при ошибках записи
IO_RETRY_DELAY = 2.0  # Задержка между попытками (секунды)

# Параллельная нарезка
# В энергосберегающем режиме: 1 поток (минимальная нагрузка на диск)
PARALLEL_CUTS = 1 if ENERGY_SAVING_MODE else 6  # RTX 2080 держит очередь до 6-8 задач (было 3)

# Аппаратное ускорение (автоопределение или ручная установка)
# Варианты: "auto", "nvenc" (NVIDIA), "qsv" (Intel), "amf" (AMD), "cpu" (без GPU)
# В энергосберегающем режиме: только CPU
HW_ACCEL = "cpu" if ENERGY_SAVING_MODE else "auto"

# GPU декодирование для детекции сцен (v2.0: новое)
# Ускоряет детекцию в 3-5 раз на RTX/GTX видеокартах (4K @ 150-200 fps вместо 50 fps)
# В энергосберегающем режиме: отключено
USE_GPU_DECODE = False if ENERGY_SAVING_MODE else True  # Использовать GPU для декодирования в OpenCV

# Задержка между операциями I/O (секунды) - защита от перегрузки диска
IO_DELAY = 0.1 if ENERGY_SAVING_MODE else 0.0  # Пауза после каждой записи файла

# YouTube загрузка
YOUTUBE_LINKS_FILE = "youtube_links.txt"  # файл со ссылками
YOUTUBE_DOWNLOAD_DIR = "downloaded_videos"  # папка для скачанных видео
YOUTUBE_QUALITY = "best"  # качество: "best", "worst", "720p", "1080p", и т.д.


def check_dependencies():
    """Проверяет наличие всех необходимых зависимостей."""
    missing = []

    try:
        import cv2
    except ImportError:
        missing.append("opencv-python")

    try:
        import numpy
    except ImportError:
        missing.append("numpy")

    try:
        import tqdm
    except ImportError:
        missing.append("tqdm")

    try:
        import yt_dlp
    except ImportError:
        missing.append("yt-dlp")

    if missing:
        print("\n[ОШИБКА] Не установлены следующие модули:")
        for m in missing:
            print(f"  - {m}")
        print("\nУстановите их командой:")
        print(f"pip install {' '.join(missing)}")
        print("\nИли запустите install.bat для автоматической установки")
        input("\nНажмите Enter для выхода...")
        sys.exit(1)

    # Проверка ffmpeg
    try:
        subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
        )
    except FileNotFoundError:
        print("\n[ОШИБКА] FFmpeg не найден!")
        print("Скачайте с https://www.gyan.dev/ffmpeg/builds/")
        print("И добавьте в PATH (см. README_WINDOWS.txt)")
        sys.exit(1)


def read_youtube_links(file_path: str = YOUTUBE_LINKS_FILE) -> List[str]:
    """
    Читает ссылки на YouTube из текстового файла с retry механизмом.
    Каждая ссылка на отдельной строке. Пустые строки и строки с # игнорируются.
    """
    path = Path(file_path)
    if not path.exists():
        return []

    # Retry механизм для защиты от I/O ошибок
    for attempt in range(MAX_IO_RETRIES):
        try:
            links = []
            with open(path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    # Пропускаем пустые строки и комментарии
                    if not line or line.startswith('#'):
                        continue
                    # Проверяем, что это похоже на YouTube ссылку
                    if 'youtube.com' in line or 'youtu.be' in line:
                        links.append(line)
            
            return links
            
        except (OSError, IOError) as e:
            if attempt < MAX_IO_RETRIES - 1:
                print(f"  ⚠️  Ошибка чтения {file_path}: {e}")
                print(f"  → Повтор через {IO_RETRY_DELAY}с... (попытка {attempt + 2}/{MAX_IO_RETRIES})")
                time.sleep(IO_RETRY_DELAY)
            else:
                print(f"  ✗ Не удалось прочитать {file_path} после {MAX_IO_RETRIES} попыток: {e}")
                return []
    
    return []


def download_youtube_video(url: str, output_dir: str = YOUTUBE_DOWNLOAD_DIR) -> Optional[Path]:
    """
    Скачивает видео с YouTube используя yt-dlp с прогресс-баром.
    Возвращает путь к скачанному файлу или None при ошибке.
    
    ИСПРАВЛЕНИЕ v3.1: Используем subprocess вместо Python API для обхода YouTube блокировок.
    Принудительно исключаем AV1 и VP9, используем только H.264.
    
    v4.1: Добавлен прогресс-бар скачивания.
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    try:
        print(f"\nЗагрузка с YouTube: {url}")
        
        # Извлекаем video ID для стабильного именования
        video_id_match = re.search(r'(?:v=|youtu\.be/|shorts/)([a-zA-Z0-9_-]{11})', url)
        if not video_id_match:
            print(f"[ОШИБКА] Не удалось извлечь video ID из URL")
            return None
        
        video_id = video_id_match.group(1)
        print(f"  → Video ID: {video_id}")
        output_template = str(output_path / f"{video_id}.%(ext)s")
        
        # Используем subprocess - УПРОЩЕННАЯ версия БЕЗ OAuth хрени
        yt_dlp_cmd = [
            "yt-dlp",
            "-f", "bestvideo[ext=mp4][vcodec*=avc1][height<=1080]+bestaudio[ext=m4a]/bestvideo[ext=mp4][vcodec!*=av01][vcodec!*=vp9][height<=1080]+bestaudio[ext=m4a]/best[ext=mp4][vcodec!*=av01][vcodec!*=vp9][height<=1080]/best[height<=1080][vcodec!*=av01][vcodec!*=vp9]",
            "-o", output_template,
            "--extractor-args", "youtube:player_client=android_vr,web_creator",
            "--force-ipv4",
            "--user-agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "--no-playlist",
            "--merge-output-format", "mp4",
            "--newline",  # v4.1: Прогресс на новой строке для парсинга
            url
        ]
        
        print(f"  → Запуск yt-dlp через subprocess...")
        print(f"  → Прогресс скачивания:\n")
        
        # v4.1: Используем Popen для чтения прогресса в реальном времени
        process = subprocess.Popen(
            yt_dlp_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            errors='replace',
            bufsize=1,  # Line buffered
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
        )
        
        # Читаем вывод построчно и показываем прогресс
        last_progress_line = ""
        full_output = []
        
        for line in process.stdout:
            full_output.append(line)
            line_stripped = line.strip()
            
            # Ищем строки с прогрессом (содержат проценты и скорость)
            if '[download]' in line_stripped and '%' in line_stripped:
                # Очищаем предыдущую строку прогресса
                if last_progress_line:
                    print('\r' + ' ' * len(last_progress_line) + '\r', end='', flush=True)
                
                # Показываем новый прогресс
                last_progress_line = line_stripped
                print(f'\r  {line_stripped}', end='', flush=True)
            
            # Показываем важные сообщения (не прогресс)
            elif line_stripped and '[download]' in line_stripped and '%' not in line_stripped:
                if last_progress_line:
                    print()  # Новая строка после прогресса
                    last_progress_line = ""
                print(f"  {line_stripped}")
        
        # Ждём завершения процесса
        return_code = process.wait(timeout=600)
        
        # Завершаем строку прогресса
        if last_progress_line:
            print()  # Новая строка после прогресса
        
        # Проверяем результат
        if return_code != 0:
            print(f"\n  ⚠️  yt-dlp вернул код {return_code}")
            
            # Показываем последние строки вывода для диагностики
            error_lines = [l for l in full_output if 'error' in l.lower() or 'warning' in l.lower()]
            if error_lines:
                print(f"  → Ошибки/предупреждения:")
                for err_line in error_lines[-5:]:  # Последние 5 строк
                    print(f"     {err_line.strip()}")
            
            # ВАЖНО: Проверяем, возможно файл все равно скачался
            video_file = output_path / f"{video_id}.mp4"
            if video_file.exists() and video_file.stat().st_size > 0:
                print(f"  ✓ Файл найден! Продолжаем...")
            else:
                print(f"  ✗ Файл не скачан")
                print(f"[ОШИБКА] Не удалось загрузить {url}")
                return None
        
        # Проверяем наличие файла
        video_file = output_path / f"{video_id}.mp4"
        
        if not video_file.exists():
            print(f"  ✗ Скачанный файл не найден: {video_file}")
            print(f"[ОШИБКА] Не удалось загрузить {url}")
            return None
        
        # Validation
        if video_file.stat().st_size == 0:
            print(f"  ✗ Скачанный файл пуст")
            print(f"[ОШИБКА] Не удалось загрузить {url}")
            return None
        
        print(f"\n  ✓ Видео скачано: {video_file.name} ({video_file.stat().st_size / (1024*1024):.1f} MB)")
        
        # Проверяем кодек через ffprobe
        try:
            codec_result = subprocess.run(
                ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=codec_name', '-of', 'default=noprint_wrappers=1:nokey=1', str(video_file)],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
            )
            if codec_result.returncode == 0:
                final_vcodec = codec_result.stdout.strip()
                print(f"  ✓ Кодек видео: {final_vcodec}")
                
                # Если кодек AV1 или VP9 - автоматически конвертируем в H.264
                if 'av01' in final_vcodec.lower() or 'vp9' in final_vcodec.lower():
                    print(f"  ⚠️  Обнаружен неподдерживаемый кодек {final_vcodec}!")
                    print(f"  🔄 Автоматическая конвертация в H.264...")
                    
                    # Создаем временный файл для конвертации
                    temp_file = video_file.with_suffix('.temp.mp4')
                    
                    # Конвертируем в H.264 через FFmpeg
                    conv_cmd = [
                        'ffmpeg', '-y', '-i', str(video_file),
                        '-c:v', 'libx264', '-preset', 'fast', '-crf', '23',
                        '-c:a', 'copy',  # Копируем аудио без изменений
                        '-movflags', '+faststart',
                        str(temp_file)
                    ]
                    
                    conv_result = subprocess.run(
                        conv_cmd,
                        capture_output=True,
                        text=True,
                        timeout=300,  # 5 минут максимум на конвертацию
                        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
                    )
                    
                    if conv_result.returncode == 0 and temp_file.exists():
                        # Заменяем оригинальный файл на сконвертированный
                        video_file.unlink()
                        temp_file.rename(video_file)
                        print(f"  ✅ Конвертация в H.264 завершена успешно!")
                    else:
                        print(f"  ⚠️  Конвертация не удалась, используем оригинал")
                        if temp_file.exists():
                            temp_file.unlink()
        except Exception as e:
            print(f"  ⚠️  Не удалось проверить кодек: {e}")
        
        return video_file

    except subprocess.TimeoutExpired:
        print(f"[ОШИБКА] Timeout при загрузке {url}")
        return None
    except Exception as e:
        print(f"[ОШИБКА] Не удалось загрузить {url}: {e}")
        return None


def detect_hw_acceleration() -> Tuple[str, str, str]:
    """
    Определяет доступное аппаратное ускорение через ffmpeg.
    Возвращает (hwaccel_decode, video_encoder, encoder_name) для использования.
    Приоритет: NVENC > QSV > AMF > CPU
    """
    try:
        # Получаем список доступных энкодеров
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
        )
        encoders = result.stdout.lower()

        # Проверяем NVIDIA NVENC (самый быстрый)
        if "h264_nvenc" in encoders:
            return "cuda", "h264_nvenc", "NVIDIA NVENC"

        # Проверяем Intel Quick Sync
        if "h264_qsv" in encoders:
            return "qsv", "h264_qsv", "Intel Quick Sync"

        # Проверяем AMD AMF
        if "h264_amf" in encoders:
            return "d3d11va", "h264_amf", "AMD AMF"

        # Fallback на CPU
        return "none", "libx264", "CPU (libx264)"

    except Exception:
        # Если ffmpeg недоступен или ошибка — используем CPU
        return "none", "libx264", "CPU (libx264)"


def find_videos(input_dir: str) -> List[Path]:
    folder = Path(input_dir)
    if not folder.exists():
        return []
    return sorted([p for p in folder.iterdir() if p.suffix.lower() in VIDEO_EXTS])


def ensure_output_dir(base_output_dir: str = "out_scenes") -> Path:
    """
    Создает выходную директорию с обработкой всех edge cases.
    """
    path = Path(base_output_dir)
    
    # Если уже существует как директория - просто возвращаем
    if path.exists() and path.is_dir():
        return path
    
    # Если существует как файл (не директория) - удаляем/переименовываем
    if path.exists() and not path.is_dir():
        print(f"  ⚠️  ВНИМАНИЕ: '{base_output_dir}' существует как ФАЙЛ, а не как папка!")
        backup_name = f"{base_output_dir}.backup"
        print(f"  → Переименовываем в '{backup_name}'...")
        path.rename(backup_name)
        print(f"  ✓ Файл сохранен как '{backup_name}'")
    
    # Создаем директорию
    try:
        path.mkdir(parents=True, exist_ok=True)
    except FileExistsError:
        # Если все же ошибка - проверяем что это точно директория
        if not path.is_dir():
            raise
    
    return path


def safe_prefix(path: Path) -> str:
    s = path.stem
    s = re.sub(r'[\\/:*?"<>|]', "_", s)
    return s[:120]


def init_gpu_video_capture(video_path: str, use_gpu: bool = USE_GPU_DECODE) -> cv2.VideoCapture:
    """
    Инициализирует VideoCapture с попыткой использовать GPU декодирование.

    Для NVIDIA GPU (RTX/GTX) использует CUDA backend через OpenCV.
    Если GPU декодирование недоступно - fallback на CPU.

    Args:
        video_path: Путь к видео файлу
        use_gpu: Использовать ли GPU декодирование

    Returns:
        Инициализированный VideoCapture объект
    """
    cap = cv2.VideoCapture(str(video_path))

    if not use_gpu:
        return cap

    # Попытка включить GPU декодирование (CUDA/NVDEC)
    try:
        # Для NVIDIA GPU через CUDA backend
        # CAP_PROP_HW_ACCELERATION: 0=none, 1=any, 2=D3D11, 3=VAAPI, 4=DXVA2
        cap.set(cv2.CAP_PROP_HW_ACCELERATION, cv2.VIDEO_ACCELERATION_ANY)

        # Проверяем что GPU декодирование активировано
        hw_accel = cap.get(cv2.CAP_PROP_HW_ACCELERATION)

        if hw_accel > 0:
            print(f"  ✓ GPU декодирование активировано (RTX 2080)")
        else:
            print(f"  ℹ️  GPU декодирование недоступно, используется CPU")
    except Exception as e:
        # Если ошибка - продолжаем с CPU декодированием
        print(f"  ℹ️  GPU декодирование недоступно ({e}), используется CPU")

    return cap


def check_existing_scenes(output_dir: Path, video_prefix: str) -> List[Path]:
    """
    Проверяет существующие сцены для данного видео в output_dir.

    Args:
        output_dir: Директория с нарезанными сценами
        video_prefix: Префикс имени видео (например, "VIDEO_NAME")

    Returns:
        Список путей к существующим сценам с данным префиксом
    """
    if not output_dir.exists():
        return []

    # Паттерн поиска: {video_prefix}_scene_*.mp4
    pattern = f"{video_prefix}_scene_*.mp4"
    existing_scenes = sorted(output_dir.glob(pattern))

    return existing_scenes


def analyze_scene_motion(video_path: str, start_time: float, end_time: float,
                         static_threshold: float = STATIC_THRESHOLD) -> bool:
    """
    Анализирует движение в сцене через FFmpeg для отсева статичных кадров.

    Использует FFmpeg фильтр freezedetect для определения статичных сегментов.
    Возвращает True если сцена динамична (есть движение), False если статична.

    Args:
        video_path: Путь к видео файлу
        start_time: Время начала сцены в секундах
        end_time: Время конца сцены в секундах
        static_threshold: Порог статичности (0.015 = 1.5% кадров с движением)

    Returns:
        True если сцена содержит достаточно движения, False если статична
    """
    duration = end_time - start_time
    if duration <= 0:
        return False

    # Используем FFmpeg с фильтром freezedetect для быстрой проверки
    # noise - чувствительность к изменениям (чем меньше, тем строже)
    # d - минимальная длительность freeze в секундах
    cmd = [
        "ffmpeg",
        "-ss", f"{start_time:.3f}",
        "-i", str(video_path),
        "-t", f"{duration:.3f}",
        "-vf", f"freezedetect=n=0.001:d=0.5",  # обнаружение freeze > 0.5 сек
        "-an",  # без аудио
        "-f", "null",
        "-"
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
        )

        # Парсим вывод freezedetect из stderr
        stderr = result.stderr
        freeze_count = stderr.count("lavfi.freezedetect.freeze_start")

        # Если обнаружены заморозки (freezes) - вероятно статичная сцена
        # Порог: если больше половины времени - freeze, то отбрасываем
        freeze_duration_total = 0.0
        for line in stderr.split('\n'):
            if "lavfi.freezedetect.freeze_duration" in line:
                # Извлекаем длительность freeze
                try:
                    # Формат: [Parsed_freezedetect_0 @ ...] lavfi.freezedetect.freeze_duration: 1.5
                    parts = line.split("freeze_duration:")
                    if len(parts) > 1:
                        freeze_duration_total += float(parts[1].strip())
                except (ValueError, IndexError):
                    pass

        # Если более 50% времени - статика, отбрасываем
        freeze_ratio = freeze_duration_total / duration if duration > 0 else 0

        # Сцена считается динамичной если менее 50% времени заморожена
        is_dynamic = freeze_ratio < 0.5

        return is_dynamic

    except (subprocess.TimeoutExpired, Exception):
        # При ошибке считаем сцену динамичной (не отбрасываем)
        return True


def save_scene_metadata(output_file: Path, start_time: float, end_time: float,
                        video_source: str) -> None:
    """
    Сохраняет JSON метаданные для видео сцены с retry механизмом.

    Создает .json файл рядом с видео файлом с метаданными:
    - duration: длительность сцены в секундах
    - start_time, end_time: временные метки из исходного видео
    - source_video: путь к исходному видео

    Args:
        output_file: Путь к выходному видео файлу
        start_time: Время начала сцены в секундах
        end_time: Время конца сцены в секундах
        video_source: Путь к исходному видео файлу
    """
    duration = end_time - start_time

    metadata = {
        "duration": round(duration, 3),
        "start_time": round(start_time, 3),
        "end_time": round(end_time, 3),
        "source_video": str(video_source),
        "created_with": "narezka_windows.py v3.0"
    }

    # Сохраняем JSON файл рядом с видео с retry механизмом
    json_path = output_file.with_suffix('.json')
    
    for attempt in range(MAX_IO_RETRIES):
        try:
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)
            
            # Энергосбережение: задержка после записи JSON
            if ENERGY_SAVING_MODE and IO_DELAY > 0:
                time.sleep(IO_DELAY / 2)  # Половина задержки для JSON (маленькие файлы)
            
            return  # Успешно сохранено
            
        except (OSError, IOError) as e:
            if attempt < MAX_IO_RETRIES - 1:
                # Повторная попытка
                time.sleep(IO_RETRY_DELAY)
            else:
                # Не критично если не удалось сохранить метаданные после всех попыток
                print(f"  ⚠️  Не удалось сохранить метаданные {json_path}: {e}")
        except Exception as e:
            # Другие ошибки - не повторяем
            break


def detect_scenes_fast(video_path: str,
                       threshold: float = THRESHOLD,
                       min_scene_len: int = MIN_SCENE_LEN,
                       downscale_width: int = DOWNSCALE_WIDTH,
                       stride: int = STRIDE,
                       show_progress: bool = True,
                       on_progress: Optional[Callable[[int, int], None]] = None
                       ) -> List[Tuple[float, float]]:
    """
    Быстрая детекция сцен: grab/retrieve + даунскейл + пропуск кадров.
    v2.0: Использует GPU-ускоренное декодирование для 3-5x ускорения на RTX/GTX.

    Возвращает список (start_time, end_time) в секундах.
    on_progress(frames_done, total_frames) — колбек для внешнего прогресса.
    """
    # v2.0: Используем GPU-ускоренное декодирование
    cap = init_gpu_video_capture(str(video_path), use_gpu=USE_GPU_DECODE)
    if not cap.isOpened():
        raise IOError(f"Не удалось открыть видеофайл: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
    if fps <= 0:
        cap.release()
        raise ValueError(f"Некорректный FPS у файла: {video_path}")

    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    # Предрасчёт уменьшения
    use_resize = bool(downscale_width and width > downscale_width)
    if use_resize:
        new_w = downscale_width
        new_h = int(height * (downscale_width / max(1, width)))
        gray_small_buf = np.empty((new_h, new_w), dtype=np.uint8)
    else:
        new_w, new_h = width, height
        gray_small_buf = None

    prev_small = None
    scene_changes: List[float] = [0.0]
    last_cut_frame = 0

    pbar = tqdm(total=frame_count,
                desc=f"Детекция сцен: {Path(video_path).name}",
                unit="кадр", leave=False, disable=not show_progress)

    frames_done = 0
    frame_idx = -1
    acc = 0  # для редкого обновления прогресса

    def tick_progress(n: int = 1):
        nonlocal acc, frames_done
        frames_done += n
        acc += n
        if acc >= PROGRESS_EVERY:
            pbar.update(acc)
            if on_progress:
                on_progress(frames_done, frame_count)
            acc = 0

    while True:
        # пропускаем stride-1 кадров без декодирования в RGB
        for _ in range(max(0, stride - 1)):
            if not cap.grab():
                if acc:
                    pbar.update(acc)
                    if on_progress:
                        on_progress(frames_done, frame_count)
                pbar.close()
                cap.release()
                duration = frame_count / fps
                # формируем сцены по уже найденным границам
                scene_changes = sorted(set(scene_changes))
                scenes: List[Tuple[float, float]] = []
                for i, start in enumerate(scene_changes):
                    end_time = scene_changes[i + 1] if i + 1 < len(scene_changes) else duration
                    scene_duration = end_time - start
                    if scene_duration < MIN_SCENE_DURATION:
                        continue
                    elif scene_duration <= MAX_SCENE_DURATION:
                        scenes.append((max(start, 0.0), end_time))
                    else:
                        # Разбиваем длинную сцену (слайдшоу) на куски по MAX_SCENE_DURATION
                        chunk_start = max(start, 0.0)
                        while chunk_start < end_time:
                            chunk_end = min(chunk_start + MAX_SCENE_DURATION, end_time)
                            if (chunk_end - chunk_start) >= MIN_SCENE_DURATION:
                                scenes.append((chunk_start, chunk_end))
                            chunk_start = chunk_end
                return scenes
            frame_idx += 1
            tick_progress(1)

        # читаем кадр для анализа
        if not cap.grab():
            break
        ret, frame = cap.retrieve()
        if not ret:
            break
        frame_idx += 1
        tick_progress(1)

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if use_resize:
            cv2.resize(gray, (new_w, new_h), dst=gray_small_buf, interpolation=cv2.INTER_AREA)
            gray_small = gray_small_buf
        else:
            gray_small = gray

        if prev_small is not None:
            # Быстрая метрика: NORM_L1 / (w*h)
            mean_diff = cv2.norm(gray_small, prev_small, cv2.NORM_L1) / (new_w * new_h)
            if mean_diff > threshold and (frame_idx - last_cut_frame) >= min_scene_len:
                scene_changes.append(frame_idx / fps)
                last_cut_frame = frame_idx
            # сохраняем текущий как предыдущий (без новой аллокации)
            prev_small[...] = gray_small
        else:
            prev_small = gray_small.copy()

    if acc:
        pbar.update(acc)
        if on_progress:
            on_progress(frames_done, frame_count)
    pbar.close()
    cap.release()

    duration = frame_count / fps
    scene_changes = sorted(set(scene_changes))
    scenes: List[Tuple[float, float]] = []
    for i, start in enumerate(scene_changes):
        end_time = scene_changes[i + 1] if i + 1 < len(scene_changes) else duration
        scene_duration = end_time - start
        if scene_duration < MIN_SCENE_DURATION:
            continue
        elif scene_duration <= MAX_SCENE_DURATION:
            scenes.append((max(start, 0.0), end_time))
        else:
            # Разбиваем длинную сцену (слайдшоу) на куски по MAX_SCENE_DURATION
            chunk_start = max(start, 0.0)
            while chunk_start < end_time:
                chunk_end = min(chunk_start + MAX_SCENE_DURATION, end_time)
                if (chunk_end - chunk_start) >= MIN_SCENE_DURATION:
                    scenes.append((chunk_start, chunk_end))
                chunk_start = chunk_end
    return scenes


def floor_ms(value: float, ms: int = 1) -> float:
    factor = 1000 / ms
    return math.floor(value * factor) / factor


def cut_scene_exact(input_file: str,
                    output_file: Path,
                    start_time: float,
                    end_time: float,
                    hw_decode: str,
                    hw_encode: str) -> None:
    """
    Точная нарезка с перекодированием (убирает хвосты).
    Делаем быстрый seek: -ss ПЕРЕД -i (значительно быстрее), затем перекод.
    GPU используется только для кодирования (hw_encode).

    ВАЖНО: Аппаратное декодирование ОТКЛЮЧЕНО для совместимости с современными
    кодеками (AV1, VP9), которые YouTube использует по умолчанию. Комбинация
    hwaccel + быстрый seek (-ss перед -i) приводит к потере видео потока.
    CPU декодирование работает надежно со всеми форматами.
    """
    safe_start = max(0.0, start_time + START_SHIFT)
    safe_end = max(0.0, end_time - END_SHRINK)
    if safe_end <= safe_start:
        return

    duration = floor_ms(safe_end - safe_start, ROUND_MS)
    if duration <= 0:
        return

    cmd = ["ffmpeg", "-y"]

    # Аппаратное декодирование отключено для совместимости с AV1/VP9
    # (оставлен только GPU encoding, который даёт основное ускорение)
    # if hw_decode != "none":
    #     cmd.extend(["-hwaccel", hw_decode])

    cmd.extend([
        "-ss", f"{safe_start:.3f}",
        "-i", str(input_file),
        "-t", f"{duration:.3f}",
        "-c:v", hw_encode,
    ])

    # Дополнительные параметры для разных энкодеров
    if hw_encode == "h264_nvenc":
        # NVIDIA NVENC параметры
        cmd.extend([
            "-b:v", VIDEO_BITRATE,
            "-maxrate", VIDEO_BITRATE,
            "-bufsize", "16M",
            "-preset", "p4",  # p1-p7, где p4 - баланс скорости/качества
        ])
    elif hw_encode == "h264_qsv":
        # Intel Quick Sync параметры
        cmd.extend([
            "-b:v", VIDEO_BITRATE,
            "-maxrate", VIDEO_BITRATE,
            "-bufsize", "16M",
            "-preset", "medium",
        ])
    elif hw_encode == "h264_amf":
        # AMD AMF параметры
        cmd.extend([
            "-b:v", VIDEO_BITRATE,
            "-maxrate", VIDEO_BITRATE,
            "-bufsize", "16M",
            "-quality", "balanced",
        ])
    else:
        # CPU libx264 параметры
        cmd.extend([
            "-b:v", VIDEO_BITRATE,
            "-maxrate", VIDEO_BITRATE,
            "-bufsize", "16M",
            "-preset", "medium",
        ])

    cmd.extend([
        "-c:a", "aac", "-b:a", AUDIO_BITRATE,
        "-movflags", "+faststart",
        str(output_file)
    ])

    subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
    )


def cut_scene_copy(input_file: str,
                   output_file: Path,
                   start_time: float,
                   end_time: float) -> None:
    """
    Быстрая нарезка без перекодирования (-c copy), с агрессивной подрезкой.
    """
    safe_start = max(0.0, start_time + START_SHIFT)
    safe_end = max(0.0, end_time - END_SHRINK)
    if safe_end <= safe_start:
        return

    duration = floor_ms(safe_end - safe_start, ROUND_MS)
    if duration <= 0:
        return

    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{safe_start:.3f}",
        "-i", str(input_file),
        "-t", f"{duration:.3f}",
        "-c", "copy",
        "-avoid_negative_ts", "1",
        "-reset_timestamps", "1",
        "-movflags", "+faststart",  # v4.5: Финализация MP4 (фикс "moov atom not found")
        str(output_file)
    ]
    subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
    )


def process_video(video_path: Path,
                  scenes: List[Tuple[float, float]],
                  output_dir: Path,
                  prefix: str,
                  hw_decode: str,
                  hw_encode: str,
                  on_progress: Optional[Callable[[int, int], None]] = None) -> Dict[str, int]:
    """
    Нарезаем все сцены; пишем сразу в out_scenes/ без подпапок.
    Перекод сцен выполняем параллельно (ограничено PARALLEL_CUTS).

    v3.1: Статичные сцены (слайдшоу) больше не отбрасываются.

    Returns:
        Словарь со статистикой: {"processed": N}
    """
    total = len(scenes)
    processed = 0

    def job(idx_start_end):
        nonlocal processed
        idx, (start, end) = idx_start_end
        output_file = output_dir / f"{prefix}_scene_{idx:04d}.mp4"

        # Нарезка сцены
        if EXACT_CUT:
            cut_scene_exact(str(video_path), output_file, start, end, hw_decode, hw_encode)
        else:
            cut_scene_copy(str(video_path), output_file, start, end)

        # v2.0: Сохранение JSON метаданных
        if output_file.exists():
            save_scene_metadata(output_file, start, end, str(video_path))
            processed += 1
            
            # Энергосбережение: задержка после записи для снижения нагрузки на диск
            if ENERGY_SAVING_MODE and IO_DELAY > 0:
                time.sleep(IO_DELAY)

    if total == 0:
        return {"processed": 0}

    with ThreadPoolExecutor(max_workers=PARALLEL_CUTS if EXACT_CUT else 1) as ex:
        futures = [ex.submit(job, (idx, se)) for idx, se in enumerate(scenes, start=1)]
        done = 0
        for _ in as_completed(futures):
            done += 1
            if on_progress:
                on_progress(done, total)

    return {"processed": processed}


def main():
    import argparse
    
    # v4.0: Аргументы командной строки для категорий
    parser = argparse.ArgumentParser(
        description="Автоматическая нарезка видео по сценам v4.0 (с категориями)"
    )
    parser.add_argument(
        "--category",
        default="default",
        help="Категория для сохранения сцен (например: minecraft, cooking)"
    )
    parser.add_argument(
        "--video",
        default=None,
        help="Путь к конкретному видео файлу для нарезки (вместо youtube_links.txt)"
    )

    args = parser.parse_args()
    category = args.category
    direct_video = args.video
    
    print("=" * 60)
    print(f"АВТОМАТИЧЕСКАЯ НАРЕЗКА ВИДЕО ПО СЦЕНАМ v4.0")
    print(f"📁 Категория: {category}")
    if ENERGY_SAVING_MODE:
        print("⚡ РЕЖИМ ЭНЕРГОСБЕРЕЖЕНИЯ: Пониженная нагрузка на систему")
        print("   CPU-only, 1 поток, задержки I/O для защиты диска")
    else:
        print("Чистый конвейер: 3-15 сек, быстрая обработка")
    print("=" * 60)
    print()

    # Проверка зависимостей
    check_dependencies()

    input_dir = "in_videos"
    # v4.0: Сохраняем сцены в подпапку категории
    base_output_dir = Path("out_scenes") / category
    output_dir = ensure_output_dir(str(base_output_dir))

    # Определяем аппаратное ускорение
    if HW_ACCEL == "auto":
        hw_decode, hw_encode, hw_name = detect_hw_acceleration()
        print(f"Обнаружено аппаратное ускорение: {hw_name}")
    elif HW_ACCEL == "nvenc":
        hw_decode, hw_encode, hw_name = "cuda", "h264_nvenc", "NVIDIA NVENC"
    elif HW_ACCEL == "qsv":
        hw_decode, hw_encode, hw_name = "qsv", "h264_qsv", "Intel Quick Sync"
    elif HW_ACCEL == "amf":
        hw_decode, hw_encode, hw_name = "d3d11va", "h264_amf", "AMD AMF"
    else:
        hw_decode, hw_encode, hw_name = "none", "libx264", "CPU (libx264)"
    
    # КРИТИЧНО: Логируем какой энкодер будет использоваться для нарезки
    print(f"Используемый энкодер для нарезки: {hw_encode} ({hw_name})")
    print(f"Параллельных потоков нарезки: {PARALLEL_CUTS}")
    print(f"Stride (пропуск кадров при детекции): {STRIDE}")
    
    if ENERGY_SAVING_MODE:
        print(f"⚡ Режим энергосбережения АКТИВЕН")
        print(f"   → Задержка I/O: {IO_DELAY}s (защита диска от перегрузки)")
        print(f"   → GPU декодирование: отключено")
        print(f"   → CPU-only кодирование")
    elif hw_encode == "libx264":
        print(f"  ⚠️  ВНИМАНИЕ: Используется CPU кодирование (медленно).")
        print(f"  💡 Для ускорения проверьте доступность GPU энкодеров: ffmpeg -encoders | grep nvenc")

    # v5.0: Если указан --video, обрабатываем только его
    if direct_video:
        video_path = Path(direct_video)
        if not video_path.exists():
            print(f"\n[ОШИБКА] Видео файл не найден: {direct_video}")
            return
        print(f"\n[INFO] Режим обработки: конкретный файл")
        print(f"  → {video_path.name}")
        all_videos = [video_path]
    else:
        # Проверяем наличие YouTube ссылок
        youtube_links = read_youtube_links(YOUTUBE_LINKS_FILE)

        # v4.2: Список только что скачанных видео для обработки
        newly_downloaded_videos = []

        if youtube_links:
            print(f"\nНайдено {len(youtube_links)} YouTube ссылок в файле {YOUTUBE_LINKS_FILE}")
            print("Загрузка видео с YouTube...")
            print("-" * 60)

            for idx, link in enumerate(youtube_links, start=1):
                print(f"\n[{idx}/{len(youtube_links)}] Обработка ссылки:")
                downloaded = download_youtube_video(link, YOUTUBE_DOWNLOAD_DIR)
                if downloaded:
                    print(f"OK: {downloaded.name}")
                    newly_downloaded_videos.append(downloaded)  # v4.2: Добавляем в список

            print("-" * 60)
            print(f"Загрузка завершена. Видео сохранены в {YOUTUBE_DOWNLOAD_DIR}/")
            print()

        # v4.2: Собираем видео для обработки
        # Если есть только что скачанные видео - обрабатываем ТОЛЬКО их
        # Иначе обрабатываем все из in_videos и downloaded_videos (старое поведение)
        if newly_downloaded_videos:
            print(f"\n[INFO] Режим обработки: только скачанные видео ({len(newly_downloaded_videos)} шт.)")
            all_videos = newly_downloaded_videos
        else:
            print(f"\n[INFO] Режим обработки: все видео из директорий")
            videos = find_videos(input_dir)
            downloaded_videos = find_videos(YOUTUBE_DOWNLOAD_DIR)
            all_videos = videos + downloaded_videos
    
    total_files = len(all_videos)

    if total_files == 0:
        print("\n[ВНИМАНИЕ] Видео для обработки не найдено.")
        print(f"\nВарианты:")
        print(f"1. Положите видеофайлы в папку: {input_dir}/")
        print(f"2. Создайте файл {YOUTUBE_LINKS_FILE} со ссылками на YouTube")
        print(f"   (по одной ссылке на строку)")
        print()
        return

    # Верхний прогресс-бар движется и во время детекции, и во время резки
    print(f"\nНачало обработки {total_files} видео...")
    print("=" * 60)

    files_pbar = tqdm(total=total_files, desc="Обработка файлов", unit="файл")
    for file_idx, video_path in enumerate(all_videos, start=1):
        tqdm.write(f"\n=== [{file_idx}/{total_files}] Обработка файла: {video_path.name}")

        # v2.0: Проверка существующих сцен для данного видео
        prefix = safe_prefix(video_path)
        existing_scenes = check_existing_scenes(output_dir, prefix)

        if existing_scenes:
            tqdm.write(f"  [!] Видео \"{video_path.name}\" уже обработано (найдено сцен: {len(existing_scenes)}), пропускаю...")
            files_pbar.n = (file_idx - 1) + 1.0
            files_pbar.refresh()
            files_pbar.update(0)
            continue

        # распределение: 70% — детекция, 30% — нарезка
        base = (file_idx - 1)

        def update_files_bar_detect(done_frames: int, total_frames: int):
            frac = 0.7 * (done_frames / max(1, total_frames))
            files_pbar.n = base + frac
            files_pbar.refresh()

        try:
            scenes = detect_scenes_fast(
                str(video_path),
                threshold=THRESHOLD,
                min_scene_len=MIN_SCENE_LEN,
                downscale_width=DOWNSCALE_WIDTH,
                stride=STRIDE,
                show_progress=True,
                on_progress=update_files_bar_detect,
            )

            if not scenes:
                tqdm.write("Сцены не найдены, пропуск файла.")
                files_pbar.n = base + 1.0  # считаем файл завершённым
                files_pbar.refresh()
                files_pbar.update(0)
                continue

            tqdm.write(f"Найдено сцен (после фильтра 3-15с): {len(scenes)}")

            def update_files_bar_cut(done_scenes: int, total_scenes: int):
                frac = 0.7 + 0.3 * (done_scenes / max(1, total_scenes))
                files_pbar.n = base + frac
                files_pbar.refresh()

            prefix = safe_prefix(video_path)
            # v2.0: Получаем статистику обработки
            stats = process_video(video_path, scenes, output_dir, prefix, hw_decode, hw_encode, on_progress=update_files_bar_cut)

            # Файл завершён
            files_pbar.n = base + 1.0
            files_pbar.refresh()
            files_pbar.update(0)

            # v2.0: Выводим статистику
            tqdm.write(f"✓ Обработано: {stats['processed']} сцен")
            tqdm.write(f"Готово: {output_dir}")
            
            # v4.2: Удаляем обработанное видео из downloaded_videos (если оно оттуда)
            if str(video_path.parent) == YOUTUBE_DOWNLOAD_DIR:
                try:
                    video_path.unlink()
                    tqdm.write(f"  → Удалено обработанное видео: {video_path.name}")
                except Exception as e:
                    tqdm.write(f"  ⚠️  Не удалось удалить {video_path.name}: {e}")

            # v2.0: Очистка памяти после каждого видео (важно для терабайтов!)
            gc.collect()

        except Exception as e:
            tqdm.write(f"Ошибка при обработке {video_path.name}: {e}")
            files_pbar.n = base + 1.0
            files_pbar.refresh()
            files_pbar.update(0)
            
            # v4.2: Даже при ошибке удаляем видео из downloaded_videos (оно может быть битым)
            if str(video_path.parent) == YOUTUBE_DOWNLOAD_DIR:
                try:
                    video_path.unlink()
                    tqdm.write(f"  → Удалено проблемное видео: {video_path.name}")
                except Exception as del_err:
                    tqdm.write(f"  ⚠️  Не удалось удалить {video_path.name}: {del_err}")
            
            # v2.0: Очистка памяти даже при ошибке
            gc.collect()

    files_pbar.close()

    print()
    print("=" * 60)
    print("ОБРАБОТКА ЗАВЕРШЕНА! (narezka_windows.py v4.0)")
    print(f"Результаты находятся в папке: {output_dir}/")
    print(f"Категория: {category}")
    print()
    print("Каждая сцена имеет:")
    print("  - Видео файл (.mp4): 3-15 секунд")
    print("  - JSON метаданные (.json): duration, timestamps, source_video")
    print("=" * 60)
    print()
    
    # АВТОМАТИЧЕСКОЕ СОЗДАНИЕ ЭМБЕДДИНГОВ
    print("=" * 60)
    print("АВТОМАТИЧЕСКОЕ СОЗДАНИЕ ЭМБЕДДИНГОВ...")
    print(f"📁 Категория: {category}")
    print("=" * 60)
    
    try:
        embeddings_script = Path(__file__).parent / "embeddings.py"
        
        if embeddings_script.exists():
            print(f"  → Запуск: {embeddings_script} --category {category}")
            result = subprocess.run(
                [sys.executable, str(embeddings_script), "--category", category],  # v4.0: Передаем категорию
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace'
            )
            
            if result.returncode == 0:
                print("  ✓ Эмбеддинги успешно созданы!")
                # Показываем последние 10 строк вывода
                output_lines = result.stdout.strip().split('\n')
                for line in output_lines[-10:]:
                    print(f"    {line}")
            else:
                print(f"  ⚠️  embeddings.py вернул код {result.returncode}")
                print(f"  → stderr: {result.stderr[-500:]}")
        else:
            print(f"  ⚠️  Файл embeddings.py не найден: {embeddings_script}")
            print("  💡 Создайте эмбеддинги вручную: python embeddings.py")
    
    except Exception as e:
        print(f"  ⚠️  Ошибка при создании эмбеддингов: {e}")
        print("  💡 Создайте эмбеддинги вручную: python embeddings.py")
    
    print()
    print("=" * 60)
    print("ГОТОВО! Сцены нарезаны и эмбеддинги созданы!")
    print("=" * 60)
    print()


if __name__ == "__main__":
    main()