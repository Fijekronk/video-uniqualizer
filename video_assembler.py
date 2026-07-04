#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Этап 8: Сборка финального видео из подобранных сцен и сгенерированной озвучки.

Функциональность:
1. Чтение audio_plan.json с аудио файлами и визуальным контекстом
2. Поиск подходящих видео сцен через Vector Search (по visual_context)
3. Дедупликация сцен для обеспечения разнообразия
4. Получение путей к файлам из Firestore
5. Обработка каждого сегмента FFmpeg (подгонка длительности + наложение аудио)
6. Конкатенация всех сегментов в финальное видео

Зависимости:
pip install google-cloud-firestore google-cloud-aiplatform

ВАЖНО: Требуется FFmpeg в системе PATH
"""

import os
import sys
import json
import argparse
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Set
import shutil

try:
    from google.cloud import firestore
except ImportError:
    print("\n[ОШИБКА] Библиотека google-cloud-firestore не установлена!")
    print("Установите её командой:")
    print("pip install google-cloud-firestore")
    input("\nНажмите Enter для выхода...")
    sys.exit(1)

try:
    from google.cloud import aiplatform
    import vertexai
    from vertexai.vision_models import MultiModalEmbeddingModel
except ImportError:
    print("\n[ОШИБКА] Библиотека google-cloud-aiplatform не установлена!")
    print("Установите её командой:")
    print("pip install google-cloud-aiplatform")
    input("\nНажмите Enter для выхода...")
    sys.exit(1)

# ==== Конфигурация ====
GCP_PROJECT_ID = "uniquevideo-482119"
GCP_REGION = "us-central1"
CREDENTIALS_PATH = "credentials.json"

# Vector Search конфигурация
VECTOR_CONFIG_FILE = "vector_search_config.json"
TEXT_EMBEDDING_MODEL = "multimodalembedding@001"
EMBEDDING_DIMENSION = 1408

# Firestore коллекции
SEGMENTS_COLLECTION = "segments"

# FFmpeg параметры
TEMP_PROCESSED_DIR = "temp_processed"
FINAL_OUTPUT = "final_unique_video.mp4"
CONCAT_LIST_FILE = "concat_list.txt"

# Видео настройки
TARGET_RESOLUTION = "1920x1080"
TARGET_FPS = 30
VIDEO_CODEC = "libx264"
AUDIO_CODEC = "aac"

# Diversity настройки
MIN_INDEX_DISTANCE = 15  # Минимальная разница между индексами сцен (scene_0001 vs scene_0016)
MAX_SOURCE_VIDEO_MEMORY = 5  # Помнить последние N source_videos для разнообразия

# Global переменные для отслеживания использованных сцен
used_scene_ids: Set[str] = set()
last_used_scene_id: Optional[str] = None
recent_source_videos: List[str] = []  # Список последних использованных source_videos


def load_vector_config() -> Dict:
    """Загружает конфигурацию Vector Search."""
    if not os.path.exists(VECTOR_CONFIG_FILE):
        print(f"\n[ОШИБКА] Файл {VECTOR_CONFIG_FILE} не найден!")
        print(f"Сначала запустите vector_search_setup.py")
        sys.exit(1)

    with open(VECTOR_CONFIG_FILE, 'r') as f:
        config = json.load(f)

    print(f"  [OK] Vector Search конфигурация загружена")
    print(f"  -> Index: {config['index_id']}")
    print(f"  -> Endpoint: {config['endpoint_id']}")

    return config


def init_gcp_clients():
    """Инициализирует GCP клиенты."""
    os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = CREDENTIALS_PATH

    # Firestore
    db = firestore.Client(project=GCP_PROJECT_ID)

    # Vertex AI
    vertexai.init(project=GCP_PROJECT_ID, location=GCP_REGION)

    print(f"  [OK] GCP клиенты инициализированы")

    return db


def check_ffmpeg():
    """Проверяет наличие FFmpeg в системе."""
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=5
        )
        if result.returncode == 0:
            print(f"  [OK] FFmpeg найден")
            return True
    except Exception as e:
        print(f"  [ERROR] FFmpeg не найден в системе PATH")
        print(f"  [ERROR] Установите FFmpeg: https://ffmpeg.org/download.html")
        return False

    return False


def create_text_embedding(text: str) -> List[float]:
    """
    Создает эмбеддинг для текста через Vertex AI MultiModalEmbeddingModel.

    Args:
        text: Текст для эмбеддинга

    Returns:
        Вектор эмбеддинга (1408 dimensions)
    """
    try:
        model = MultiModalEmbeddingModel.from_pretrained(TEXT_EMBEDDING_MODEL)
        embeddings = model.get_embeddings(
            contextual_text=text,
            dimension=EMBEDDING_DIMENSION
        )
        return embeddings.text_embedding
    except Exception as e:
        print(f"  [ERROR] Ошибка создания эмбеддинга: {e}")
        import traceback
        traceback.print_exc()
        raise


def search_matching_scene(
    visual_context: str,
    rewritten_text: str,
    vector_config: Dict,
    used_ids: Set[str],
    db: firestore.Client
) -> Optional[str]:
    """
    Ищет наиболее подходящую видео сцену по комбинированному запросу с diversity check.

    Args:
        visual_context: Описание визуального контекста
        rewritten_text: Переписанный текст сегмента (для комбинированного поиска)
        vector_config: Конфигурация Vector Search
        used_ids: Множество уже использованных scene IDs
        db: Firestore client для получения метаданных

    Returns:
        ID наиболее подходящей сцены или None
    """
    global last_used_scene_id, recent_source_videos

    try:
        # КОМБИНИРОВАННЫЙ ПОИСК: visual_context + первые 200 символов rewritten_text
        combined_query = f"{visual_context}. {rewritten_text[:200]}"
        print(f"    -> Combined search query: {combined_query[:100]}...")

        # Создаем эмбеддинг для комбинированного запроса
        embedding = create_text_embedding(combined_query)

        # Инициализируем endpoint
        endpoint = aiplatform.MatchingEngineIndexEndpoint(
            index_endpoint_name=vector_config["endpoint_resource_name"]
        )

        # Выполняем поиск top-20 для обеспечения максимального разнообразия
        response = endpoint.find_neighbors(
            deployed_index_id=vector_config["deployed_index_id"],
            queries=[embedding],
            num_neighbors=20  # Запрашиваем 20 кандидатов для лучшей фильтрации
        )

        if not response or len(response) == 0 or len(response[0]) == 0:
            print(f"    [WARNING] Совпадений не найдено")
            return None

        candidates = response[0]
        print(f"    -> Найдено кандидатов: {len(candidates)}")

        # Вспомогательная функция: извлечь индекс из scene_id (scene_0123 -> 123)
        def extract_index(scene_id: str) -> Optional[int]:
            try:
                # scene_0123 -> 0123 -> 123
                return int(scene_id.split('_')[-1])
            except (ValueError, IndexError):
                return None

        # Получаем индекс последней использованной сцены
        last_index = extract_index(last_used_scene_id) if last_used_scene_id else None

        # Фильтруем кандидаты по diversity rules
        filtered_candidates = []
        for candidate in candidates:
            scene_id = candidate.id
            distance = candidate.distance
            current_index = extract_index(scene_id)

            # Проверка 1: Не использована ранее
            if scene_id in used_ids:
                continue

            # Проверка 2: Не та же самая сцена что и предыдущая (consecutive check)
            if scene_id == last_used_scene_id:
                print(f"      ⏭️  Пропуск {scene_id}: consecutive repeat")
                continue

            # Проверка 3: Минимальная дистанция по индексам
            if last_index is not None and current_index is not None:
                index_distance = abs(current_index - last_index)
                if index_distance < MIN_INDEX_DISTANCE:
                    print(f"      ⏭️  Пропуск {scene_id}: index distance {index_distance} < {MIN_INDEX_DISTANCE}")
                    continue

            # Получаем source_video из Firestore для diversity check
            try:
                doc_ref = db.collection(SEGMENTS_COLLECTION).document(scene_id)
                doc = doc_ref.get()
                source_video = None
                if doc.exists:
                    data = doc.to_dict()
                    source_video = data.get("source_video", "")
            except Exception as e:
                print(f"      ⚠️  Не удалось получить source_video для {scene_id}: {e}")
                source_video = None

            # Добавляем в отфильтрованные с метаданными
            filtered_candidates.append({
                "candidate": candidate,
                "scene_id": scene_id,
                "distance": distance,
                "source_video": source_video,
                "index": current_index
            })

        print(f"    -> После diversity фильтрации: {len(filtered_candidates)} кандидатов")

        if len(filtered_candidates) == 0:
            # FALLBACK: Нет подходящих сцен после фильтрации - берем лучшую из всех
            print(f"    ⚠️  FALLBACK: все кандидаты отфильтрованы, берем лучший из всех")
            best = candidates[0]
            scene_id = best.id
            used_ids.add(scene_id)
            last_used_scene_id = scene_id

            # Обновляем source_videos
            try:
                doc_ref = db.collection(SEGMENTS_COLLECTION).document(scene_id)
                doc = doc_ref.get()
                if doc.exists:
                    source_video = doc.to_dict().get("source_video", "")
                    if source_video:
                        recent_source_videos.append(source_video)
                        if len(recent_source_videos) > MAX_SOURCE_VIDEO_MEMORY:
                            recent_source_videos.pop(0)
            except:
                pass

            print(f"    -> Выбрана сцена: {scene_id} (distance: {best.distance:.4f}, FALLBACK)")
            return scene_id

        # Приоритизация: сначала сцены из НОВЫХ source_videos
        priority_candidates = []
        other_candidates = []

        for item in filtered_candidates:
            source_video = item["source_video"]
            if source_video and source_video not in recent_source_videos:
                # Новый source_video - приоритет!
                priority_candidates.append(item)
            else:
                other_candidates.append(item)

        # Выбираем лучшую из priority, либо из other
        if priority_candidates:
            chosen = priority_candidates[0]
            print(f"    -> Приоритет: новый source_video ({chosen['source_video'][:30]}...)")
        else:
            chosen = other_candidates[0] if other_candidates else filtered_candidates[0]
            print(f"    -> Выбор: source_video уже использовался")

        scene_id = chosen["scene_id"]
        distance = chosen["distance"]
        source_video = chosen["source_video"]

        # Обновляем глобальные переменные
        used_ids.add(scene_id)
        last_used_scene_id = scene_id

        if source_video:
            recent_source_videos.append(source_video)
            if len(recent_source_videos) > MAX_SOURCE_VIDEO_MEMORY:
                recent_source_videos.pop(0)

        print(f"    -> Выбрана сцена: {scene_id} (distance: {distance:.4f}, index: {chosen['index']})")
        return scene_id

    except Exception as e:
        print(f"    [ERROR] Ошибка поиска: {e}")
        import traceback
        traceback.print_exc()
        return None


def get_scene_path_from_firestore(db: firestore.Client, scene_id: str) -> Optional[str]:
    """
    Получает локальный путь к видео файлу из Firestore.

    Args:
        db: Firestore client
        scene_id: ID сцены

    Returns:
        Локальный путь к файлу или None
    """
    try:
        doc_ref = db.collection(SEGMENTS_COLLECTION).document(scene_id)
        doc = doc_ref.get()

        if doc.exists:
            data = doc.to_dict()
            local_path_raw = data.get("local_path")

            if local_path_raw:
                # FIX: Нормализация пути для Linux (замена Windows разделителей \ на /)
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
                
                abs_path = os.path.abspath(local_path)
                
                if os.path.exists(abs_path):
                    print(f"    -> Файл: {abs_path}")
                    return abs_path
                else:
                    print(f"    [WARNING] Файл не найден: {abs_path} (исходный: {local_path_raw})")
                    return None
            else:
                print(f"    [WARNING] local_path отсутствует для {scene_id}")
                return None
        else:
            print(f"    [WARNING] Документ {scene_id} не найден в Firestore")
            return None

    except Exception as e:
        print(f"    [ERROR] Ошибка чтения Firestore: {e}")
        return None


def process_segment_with_ffmpeg(
    video_path: str,
    audio_path: str,
    audio_duration: float,
    output_path: str
) -> bool:
    """
    Обрабатывает видео сегмент: подгоняет длительность под аудио и накладывает звук.

    КРИТИЧНО: Использует ЯВНОЕ МАППИРОВАНИЕ ПОТОКОВ:
    -map 0:v:0 - видео из Input 0 (scene file)
    -map 1:a:0 - аудио из Input 1 (MP3 file)

    Args:
        video_path: Путь к исходному видео
        audio_path: Путь к аудио файлу
        audio_duration: Целевая длительность в секундах
        output_path: Путь для сохранения результата

    Returns:
        True если успешно, False иначе
    """
    try:
        # [1] Конвертируем все пути в абсолютные (критично для Windows + FFmpeg)
        abs_video_path = os.path.abspath(video_path)
        abs_audio_path = os.path.abspath(audio_path)
        abs_output_path = os.path.abspath(output_path)

        print(f"    -> Исходное видео: {abs_video_path}")
        print(f"    -> Аудио файл: {abs_audio_path}")
        print(f"    -> Выходной файл: {abs_output_path}")

        # [2] Проверяем существование входных файлов
        if not os.path.exists(abs_video_path):
            print(f"    [ERROR] Видео файл не найден: {abs_video_path}")
            return False

        if not os.path.exists(abs_audio_path):
            print(f"    [ERROR] Аудио файл не найден: {abs_audio_path}")
            return False

        # [3] Получаем длительность исходного видео
        probe_cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            abs_video_path
        ]

        print(f"    -> Проверка длительности видео...")
        result = subprocess.run(
            probe_cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=10
        )

        if result.returncode != 0:
            print(f"    [ERROR] ffprobe не смог прочитать видео файл")
            print(f"    [ERROR] ffprobe stderr: {result.stderr}")
            return False

        video_duration = float(result.stdout.strip())

        print(f"    -> Длительность видео: {video_duration:.2f}с, аудио: {audio_duration:.2f}с")

        # [4] Стратегия обработки
        if video_duration < audio_duration:
            # Видео короче - зацикливаем
            print(f"    -> Стратегия: зацикливание видео")
            loop_count = int(audio_duration / video_duration) + 1

            ffmpeg_cmd = [
                "ffmpeg", "-y",
                "-stream_loop", str(loop_count),
                "-i", abs_video_path,
                "-i", abs_audio_path,
                "-t", str(audio_duration),
                "-map", "0:v:0",  # КРИТИЧНО: видео из Input 0
                "-map", "1:a:0",  # КРИТИЧНО: аудио из Input 1 (MP3)
                "-c:v", VIDEO_CODEC,
                "-preset", "fast",
                "-crf", "23",
                "-c:a", AUDIO_CODEC,
                "-b:a", "192k",
                "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30",
                "-shortest",
                abs_output_path
            ]

        elif video_duration > audio_duration * 1.3:
            # Видео длиннее >30% - обрезаем (было 1.5 / 50%, теперь 1.3 / 30%)
            print(f"    -> Стратегия: обрезка видео")

            ffmpeg_cmd = [
                "ffmpeg", "-y",
                "-i", abs_video_path,
                "-i", abs_audio_path,
                "-t", str(audio_duration),
                "-map", "0:v:0",  # КРИТИЧНО: видео из Input 0
                "-map", "1:a:0",  # КРИТИЧНО: аудио из Input 1 (MP3)
                "-c:v", VIDEO_CODEC,
                "-preset", "fast",
                "-crf", "23",
                "-c:a", AUDIO_CODEC,
                "-b:a", "192k",
                "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30",
                abs_output_path
            ]

        else:
            # Длительности близки - небольшое замедление/ускорение
            speed_factor = video_duration / audio_duration
            print(f"    -> Стратегия: speed adjustment (factor: {speed_factor:.3f})")

            ffmpeg_cmd = [
                "ffmpeg", "-y",
                "-i", abs_video_path,
                "-i", abs_audio_path,
                "-filter_complex",
                f"[0:v]setpts={speed_factor}*PTS,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30[v]",
                "-map", "[v]",    # Видео из filter_complex
                "-map", "1:a:0",  # КРИТИЧНО: аудио из Input 1 (MP3)
                "-c:v", VIDEO_CODEC,
                "-preset", "fast",
                "-crf", "23",
                "-c:a", AUDIO_CODEC,
                "-b:a", "192k",
                "-shortest",
                abs_output_path
            ]

        # [5] DEBUG: Выводим точную команду FFmpeg
        print(f"    -> [DEBUG] Команда FFmpeg:")
        print(f"       {' '.join(ffmpeg_cmd)}")

        # [6] Выполняем FFmpeg команду
        print(f"    -> Обработка FFmpeg...")
        result = subprocess.run(
            ffmpeg_cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=120
        )

        if result.returncode == 0:
            print(f"    [OK] Сегмент обработан: {abs_output_path}")
            return True
        else:
            print(f"    [ERROR] FFmpeg вернул код ошибки: {result.returncode}")
            print(f"    [ERROR] ПОЛНЫЙ ВЫВОД STDERR:")
            print(f"    {'=' * 60}")
            print(result.stderr)
            print(f"    {'=' * 60}")
            return False

    except subprocess.TimeoutExpired:
        print(f"    [ERROR] FFmpeg timeout (120 сек)")
        return False
    except Exception as e:
        print(f"    [ERROR] Ошибка обработки: {e}")
        return False


def concatenate_videos(video_list: List[str], output_path: str) -> bool:
    """
    Объединяет видео файлы в один.

    Args:
        video_list: Список путей к видео файлам
        output_path: Путь к финальному файлу

    Returns:
        True если успешно
    """
    try:
        # Конвертируем выходной путь в абсолютный
        abs_output_path = os.path.abspath(output_path)
        abs_concat_list = os.path.abspath(CONCAT_LIST_FILE)

        # Создаем список для конкатенации с абсолютными путями
        with open(abs_concat_list, 'w', encoding='utf-8') as f:
            for video_path in video_list:
                # Используем абсолютный путь
                abs_video = os.path.abspath(video_path)
                # FFmpeg concat требует forward slashes даже на Windows
                normalized_path = abs_video.replace('\\', '/')
                f.write(f"file '{normalized_path}'\n")

        print(f"\n  [CONCAT] Объединение {len(video_list)} сегментов...")
        print(f"  -> Concat list: {abs_concat_list}")
        print(f"  -> Выходной файл: {abs_output_path}")

        # Конкатенация
        ffmpeg_cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", abs_concat_list,
            "-c", "copy",
            abs_output_path
        ]

        print(f"  -> [DEBUG] Команда FFmpeg:")
        print(f"     {' '.join(ffmpeg_cmd)}")

        result = subprocess.run(
            ffmpeg_cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=300
        )

        if result.returncode == 0:
            print(f"  [OK] Финальное видео создано: {abs_output_path}")
            return True
        else:
            print(f"  [ERROR] FFmpeg вернул код ошибки: {result.returncode}")
            print(f"  [ERROR] ПОЛНЫЙ ВЫВОД STDERR:")
            print(f"  {'=' * 60}")
            print(result.stderr)
            print(f"  {'=' * 60}")
            return False

    except Exception as e:
        print(f"  [ERROR] Ошибка: {e}")
        return False
    finally:
        # Удаляем временный файл
        abs_concat_list = os.path.abspath(CONCAT_LIST_FILE)
        if os.path.exists(abs_concat_list):
            os.remove(abs_concat_list)


def deploy_index_if_needed(vector_config: Dict) -> bool:
    """
    Разворачивает индекс если он не развернут.

    Returns:
        True если индекс развернут
    """
    if vector_config.get("is_deployed", False):
        print(f"  [OK] Индекс уже развернут")
        return True

    print(f"\n  [DEPLOY] Индекс не развернут, разворачиваем...")
    print(f"  [INFO] Это займет 10-15 минут...")

    try:
        index = aiplatform.MatchingEngineIndex(
            index_name=vector_config["index_resource_name"]
        )

        endpoint = aiplatform.MatchingEngineIndexEndpoint(
            index_endpoint_name=vector_config["endpoint_resource_name"]
        )

        deployed_indexes = endpoint.deployed_indexes
        already_deployed = any(
            di.id == vector_config["deployed_index_id"]
            for di in deployed_indexes
        )

        if already_deployed:
            print(f"  [OK] Индекс уже развернут (проверка endpoint)")
            vector_config["is_deployed"] = True
            with open(VECTOR_CONFIG_FILE, 'w') as f:
                json.dump(vector_config, f, indent=2)
            return True

        # Разворачиваем
        endpoint.deploy_index(
            index=index,
            deployed_index_id=vector_config["deployed_index_id"],
            machine_type="e2-standard-2",
            min_replica_count=1,
            max_replica_count=1
        )

        print(f"  [OK] Индекс развернут")
        vector_config["is_deployed"] = True

        with open(VECTOR_CONFIG_FILE, 'w') as f:
            json.dump(vector_config, f, indent=2)

        return True

    except Exception as e:
        print(f"  [ERROR] Ошибка развертывания: {e}")
        return False


def main():
    """Основной процесс сборки видео."""
    parser = argparse.ArgumentParser(description="Сборка финального видео")
    parser.add_argument("audio_plan", nargs='?', default="audio_plan.json",
                       help="Путь к audio_plan.json (по умолчанию: audio_plan.json)")
    parser.add_argument("-o", "--output", default=FINAL_OUTPUT,
                       help=f"Путь к финальному видео (по умолчанию: {FINAL_OUTPUT})")
    parser.add_argument("--keep-temp", action="store_true",
                       help="Не удалять временные файлы после сборки")

    args = parser.parse_args()

    print("=" * 70)
    print("  ЭТАП 8: СБОРКА ФИНАЛЬНОГО ВИДЕО")
    print("=" * 70)

    # Проверка входного файла
    if not os.path.exists(args.audio_plan):
        print(f"\n[ОШИБКА] Файл не найден: {args.audio_plan}")
        print(f"Сначала запустите voice_generator.py")
        sys.exit(1)

    # Проверка credentials
    if not os.path.exists(CREDENTIALS_PATH):
        print(f"\n[ОШИБКА] Файл {CREDENTIALS_PATH} не найден!")
        sys.exit(1)

    print(f"\n  [INPUT] Audio plan: {args.audio_plan}")
    print(f"  [OUTPUT] Финальное видео: {args.output}")

    try:
        # [1/7] Проверка FFmpeg
        print(f"\n[1/7] Проверка FFmpeg...")
        if not check_ffmpeg():
            sys.exit(1)

        # [2/7] Загрузка Vector Search конфигурации
        print(f"\n[2/7] Загрузка Vector Search конфигурации...")
        vector_config = load_vector_config()

        # [3/7] Инициализация GCP
        print(f"\n[3/7] Инициализация GCP клиентов...")
        db = init_gcp_clients()

        # [4/7] Развертывание индекса если нужно
        print(f"\n[4/7] Проверка статуса Vector Search индекса...")
        if not deploy_index_if_needed(vector_config):
            print(f"\n[ОШИБКА] Не удалось развернуть индекс")
            sys.exit(1)

        # [5/7] Загрузка audio_plan.json
        print(f"\n[5/7] Загрузка audio plan...")
        with open(args.audio_plan, 'r', encoding='utf-8') as f:
            audio_plan = json.load(f)

        segments = audio_plan.get("segments", [])
        if not segments:
            print(f"\n[ОШИБКА] В audio_plan нет сегментов!")
            sys.exit(1)

        print(f"  [OK] Загружено сегментов: {len(segments)}")

        # Создаем директорию для обработанных файлов
        temp_dir = Path(TEMP_PROCESSED_DIR)
        if temp_dir.exists():
            shutil.rmtree(temp_dir)
        temp_dir.mkdir(parents=True)

        # Сброс глобальных переменных для отслеживания diversity
        global used_scene_ids, last_used_scene_id, recent_source_videos
        used_scene_ids.clear()
        last_used_scene_id = None
        recent_source_videos.clear()

        # [6/7] Обработка каждого сегмента
        print(f"\n[6/7] Обработка сегментов (с дедупликацией сцен)...")
        processed_videos = []
        success_count = 0
        failed_count = 0

        for i, segment in enumerate(segments):
            print(f"\n[{i+1}/{len(segments)}] Сегмент {i+1}")

            # Проверяем наличие аудио файла
            audio_path = segment.get("audio_file_path")
            if not audio_path or not os.path.exists(audio_path):
                print(f"  [WARNING] Аудио файл не найден, пропускаем")
                failed_count += 1
                continue

            audio_duration = segment.get("actual_audio_duration", 0.0)
            visual_context = segment.get("visual_context", "")
            rewritten_text = segment.get("rewritten_text", "")

            if not visual_context:
                print(f"  [WARNING] Отсутствует visual_context, пропускаем")
                failed_count += 1
                continue

            if not rewritten_text:
                print(f"  [WARNING] Отсутствует rewritten_text, пропускаем")
                failed_count += 1
                continue

            # Поиск подходящей сцены (комбинированный поиск + diversity)
            print(f"  -> Visual context: {visual_context[:60]}...")
            print(f"  -> Rewritten text: {rewritten_text[:60]}...")
            scene_id = search_matching_scene(visual_context, rewritten_text, vector_config, used_scene_ids, db)

            if not scene_id:
                print(f"  [WARNING] Не удалось найти подходящую сцену")
                failed_count += 1
                continue

            # Получаем путь к видео файлу
            video_path = get_scene_path_from_firestore(db, scene_id)

            if not video_path:
                print(f"  [WARNING] Не удалось получить путь к видео")
                failed_count += 1
                continue

            # Обрабатываем сегмент
            output_filename = f"segment_{i:04d}.mp4"
            output_path = str(temp_dir / output_filename)

            success = process_segment_with_ffmpeg(
                video_path,
                audio_path,
                audio_duration,
                output_path
            )

            if success:
                processed_videos.append(output_path)
                success_count += 1
            else:
                failed_count += 1

        # Проверяем результаты
        if not processed_videos:
            print(f"\n[ОШИБКА] Не удалось обработать ни одного сегмента!")
            sys.exit(1)

        print(f"\n  Обработано успешно: {success_count}/{len(segments)}")
        print(f"  Ошибок: {failed_count}/{len(segments)}")
        print(f"  Уникальных сцен использовано: {len(used_scene_ids)}")

        # [7/7] Конкатенация всех сегментов
        print(f"\n[7/7] Финальная сборка...")
        success = concatenate_videos(processed_videos, args.output)

        if not success:
            print(f"\n[ОШИБКА] Не удалось создать финальное видео")
            sys.exit(1)

        # Получаем размер файла
        file_size_mb = os.path.getsize(args.output) / (1024 * 1024)

        # Итоги
        print("\n" + "=" * 70)
        print("  УСПЕШНО!")
        print("=" * 70)
        print(f"  [OK] Финальное видео: {args.output}")
        print(f"  [OK] Размер файла: {file_size_mb:.2f} MB")
        print(f"  [OK] Сегментов использовано: {len(processed_videos)}")
        print(f"  [OK] Уникальных сцен: {len(used_scene_ids)}")
        print("=" * 70)

        # Очистка
        if not args.keep_temp:
            print(f"\n  [CLEANUP] Удаление временных файлов...")
            shutil.rmtree(temp_dir)
            print(f"  [OK] Очистка завершена")
        else:
            print(f"\n  [INFO] Временные файлы сохранены в: {TEMP_PROCESSED_DIR}/")

    except Exception as e:
        print(f"\n[ОШИБКА] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
