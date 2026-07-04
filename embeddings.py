#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Этап 2: Создание видео-эмбеддингов БЕЗ PyTorch (NO BUS ERROR).

ВЕРСИЯ 4.0 (КАТЕГОРИИ):
- Поддержка категорий видео (minecraft, cooking, gaming и т.д.)
- Каждая категория = отдельная коллекция в Qdrant
- Полная изоляция эмбеддингов между категориями
- Структура: out_scenes/<category>/<scene_files>

ВЕРСИЯ 3.2 (ULTRA-STABLE):
- БЕЗ torch, transformers, sentence-transformers
- Использует perceptual hash (dhash) для создания векторов
- Легкий и быстрый
- 100% работает на любой системе
- Qdrant для хранения

ВАЖНО: Эта версия НЕ использует AI модели, но отлично работает
для поиска похожих видео сцен по визуальному сходству!

Зависимости: 
pip install qdrant-client opencv-python pillow numpy tqdm
"""

import os
import sys
import time
import argparse
from pathlib import Path
from typing import List, Dict, Optional
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import uuid
import hashlib

try:
    import cv2
    import numpy as np
    from PIL import Image
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, VectorParams, PointStruct
    from tqdm import tqdm
except ImportError as e:
    print("\n[ОШИБКА] Необходимые библиотеки не установлены!")
    print("Установите их командой:")
    print("pip install qdrant-client opencv-python pillow numpy tqdm")
    print(f"\nДетали ошибки: {e}")
    input("\nНажмите Enter для выхода...")
    sys.exit(1)

# ==== Конфигурация ====
QDRANT_HOST = "localhost"
QDRANT_PORT = 6333
COLLECTION_PREFIX = "video_scenes"  # v4.0: Префикс для категорий
DEFAULT_CATEGORY = "default"  # v4.0: Категория по умолчанию

SCENES_DIR = "out_scenes"
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".m4v", ".webm"}

# Perceptual Hash + Color Histogram (256 + 128 = 384 измерения)
EMBEDDING_DIMENSION = 384

# Параллелизм
MAX_WORKERS = 8

# Thread-safe счетчики
stats_lock = threading.Lock()
stats = {
    "total_files": 0,
    "embeddings_created": 0,
    "skipped": 0,
    "errors": 0,
}


def get_collection_name(category: str = DEFAULT_CATEGORY) -> str:
    """
    Формирует имя коллекции для категории (v4.0).
    
    Args:
        category: Название категории (например "minecraft", "cooking")
        
    Returns:
        Полное имя коллекции (например "video_scenes_minecraft")
    """
    normalized = "".join(c if c.isalnum() or c == "_" else "_" for c in category.lower())
    return f"{COLLECTION_PREFIX}_{normalized}"


def init_qdrant(category: str = DEFAULT_CATEGORY) -> QdrantClient:
    """
    Инициализирует Qdrant и создает коллекцию для категории.
    
    v4.0: Добавлен параметр category.
    """
    try:
        client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
        collection_name = get_collection_name(category)
        
        collections = client.get_collections().collections
        collection_exists = any(c.name == collection_name for c in collections)
        
        if not collection_exists:
            client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=EMBEDDING_DIMENSION, distance=Distance.COSINE)
            )
            print(f"  ✓ Коллекция '{collection_name}' создана для категории '{category}'")
        else:
            try:
                offset = None
                count = 0
                while True:
                    result, offset = client.scroll(
                        collection_name=collection_name,
                        limit=100,
                        offset=offset,
                        with_payload=False,
                        with_vectors=False
                    )
                    count += len(result)
                    if offset is None:
                        break
                print(f"  ✓ Коллекция '{collection_name}' существует ({count} точек)")
            except:
                print(f"  ✓ Коллекция '{collection_name}' существует")
        
        return client
        
    except Exception as e:
        print(f"  ✗ Ошибка подключения к Qdrant: {e}")
        print(f"\n  Запустите Qdrant:")
        print(f"  docker run -p 6333:6333 qdrant/qdrant")
        raise


def extract_middle_frame(video_path: Path) -> Optional[np.ndarray]:
    """Извлекает средний кадр из видео как numpy array."""
    try:
        cap = cv2.VideoCapture(str(video_path))
        
        if not cap.isOpened():
            return None
        
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        if total_frames == 0:
            cap.release()
            return None
        
        middle_frame_idx = total_frames // 2
        cap.set(cv2.CAP_PROP_POS_FRAMES, middle_frame_idx)
        
        ret, frame = cap.read()
        cap.release()
        
        if not ret or frame is None:
            return None
        
        return frame
        
    except Exception as e:
        return None


def compute_dhash(image: np.ndarray, hash_size: int = 16) -> List[float]:
    """
    Вычисляет difference hash (dhash) для изображения.
    Возвращает 256-мерный вектор (16x16 hash).
    """
    try:
        # Конвертируем в grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Resize для hash
        resized = cv2.resize(gray, (hash_size + 1, hash_size))
        
        # Вычисляем разницу между соседними пикселями
        diff = resized[:, 1:] > resized[:, :-1]
        
        # Flatten в одномерный массив и конвертируем в float
        hash_vector = diff.flatten().astype(float)
        
        return hash_vector.tolist()
        
    except Exception as e:
        return None


def compute_color_histogram(image: np.ndarray, bins: int = 8) -> List[float]:
    """
    Вычисляет цветовую гистограмму изображения.
    Возвращает 128-мерный вектор (8x8x2 для H и S каналов HSV).
    """
    try:
        # Конвертируем в HSV
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        
        # Гистограммы для H и S каналов
        hist_h = cv2.calcHist([hsv], [0], None, [bins * bins], [0, 180])
        hist_s = cv2.calcHist([hsv], [1], None, [bins * bins], [0, 256])
        
        # Нормализуем
        hist_h = cv2.normalize(hist_h, hist_h).flatten()
        hist_s = cv2.normalize(hist_s, hist_s).flatten()
        
        # Объединяем
        color_vector = np.concatenate([hist_h, hist_s])
        
        return color_vector.tolist()
        
    except Exception as e:
        return None


def create_embedding(image: np.ndarray) -> Optional[List[float]]:
    """
    Создаёт комбинированный эмбеддинг из dhash + color histogram.
    256 (dhash) + 128 (color) = 384 измерения.
    """
    try:
        # dhash для структуры изображения
        dhash = compute_dhash(image, hash_size=16)  # 256 dimensions
        if dhash is None:
            return None
        
        # Color histogram для цветов
        color_hist = compute_color_histogram(image, bins=8)  # 128 dimensions
        if color_hist is None:
            return None
        
        # Объединяем
        embedding = dhash + color_hist
        
        return embedding
        
    except Exception as e:
        return None


def get_video_duration(video_path: Path) -> float:
    """Получает длительность видео в секундах."""
    try:
        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()
        
        if fps > 0:
            duration = frame_count / fps
            return round(duration, 2)
        else:
            return 0.0
            
    except Exception:
        return 0.0


def extract_metadata_from_filename(filename: str) -> Dict:
    """Извлекает метаданные из имени файла."""
    metadata = {
        "source_video": "unknown",
        "start_time": 0.0,
        "end_time": 0.0
    }
    
    try:
        parts = filename.replace(".mp4", "").split("_")
        
        if "start" in parts:
            start_idx = parts.index("start")
            if start_idx + 1 < len(parts):
                metadata["start_time"] = float(parts[start_idx + 1])
        
        if "end" in parts:
            end_idx = parts.index("end")
            if end_idx + 1 < len(parts):
                metadata["end_time"] = float(parts[end_idx + 1])
        
        scene_idx = -1
        for i, part in enumerate(parts):
            if part == "scene":
                scene_idx = i
                break
        
        if scene_idx > 0:
            metadata["source_video"] = "_".join(parts[:scene_idx])
            
    except Exception:
        pass
    
    return metadata


def check_scene_in_qdrant(client: QdrantClient, scene_name: str, category: str = DEFAULT_CATEGORY) -> bool:
    """
    Проверяет существует ли сцена в Qdrant.
    
    v4.0: Добавлен параметр category.
    """
    try:
        from qdrant_client.models import Filter, FieldCondition, MatchValue
        
        collection_name = get_collection_name(category)
        
        results = client.scroll(
            collection_name=collection_name,
            scroll_filter=Filter(
                must=[
                    FieldCondition(
                        key="scene_name",
                        match=MatchValue(value=scene_name)
                    )
                ]
            ),
            limit=1,
            with_payload=True,
            with_vectors=False
        )
        
        points, _ = results
        return len(points) > 0
        
    except Exception:
        return False


def process_scene_worker(scene_path: Path,
                         qdrant_client: QdrantClient,
                         category: str,
                         pbar: tqdm) -> bool:
    """
    Воркер для обработки одной сцены.
    
    v4.0: Добавлен параметр category.
    """
    scene_name = scene_path.name
    collection_name = get_collection_name(category)
    
    try:
        # 1. Проверка существования
        if check_scene_in_qdrant(qdrant_client, scene_name, category):
            with stats_lock:
                stats["skipped"] += 1
            pbar.set_postfix({
                "Создано": stats["embeddings_created"],
                "Пропущено": stats["skipped"],
                "Ошибок": stats["errors"]
            })
            pbar.update(1)
            return True
        
        # 2. Извлечение кадра
        frame = extract_middle_frame(scene_path)
        if frame is None:
            with stats_lock:
                stats["errors"] += 1
            pbar.update(1)
            return False
        
        # 3. Создание эмбеддинга
        embedding = create_embedding(frame)
        if embedding is None:
            with stats_lock:
                stats["errors"] += 1
            pbar.update(1)
            return False
        
        # 4. Метаданные
        duration = get_video_duration(scene_path)
        file_metadata = extract_metadata_from_filename(scene_name)
        
        payload = {
            "scene_name": scene_name,
            "file_path": str(scene_path.absolute()),
            "source_video": file_metadata["source_video"],
            "duration": duration,
            "start_time": file_metadata["start_time"],
            "end_time": file_metadata["end_time"],
            "category": category,  # v4.0: Добавляем категорию
            "created_at": time.time()
        }
        
        # 5. Загрузка в Qdrant
        point_id = str(uuid.uuid4())
        qdrant_client.upsert(
            collection_name=collection_name,
            points=[
                PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload
                )
            ]
        )
        
        with stats_lock:
            stats["embeddings_created"] += 1
        
        pbar.set_postfix({
            "Создано": stats["embeddings_created"],
            "Пропущено": stats["skipped"],
            "Ошибок": stats["errors"]
        })
        pbar.update(1)
        
        return True
        
    except Exception as e:
        tqdm.write(f"  [ОШИБКА] {scene_name}: {e}")
        with stats_lock:
            stats["errors"] += 1
        pbar.update(1)
        return False


def get_scenes(scenes_dir: str = SCENES_DIR, category: Optional[str] = None) -> List[Path]:
    """
    Находит все видеофайлы.
    
    v4.0: Добавлен параметр category для поиска в категории.
    
    Args:
        scenes_dir: Базовая директория сцен
        category: Категория (если None, ищет везде)
        
    Returns:
        Список путей к видеофайлам
    """
    scenes_path = Path(scenes_dir)
    
    if not scenes_path.exists():
        print(f"[ОШИБКА] Директория {scenes_dir} не найдена!")
        return []
    
    # Если указана категория, ищем только в ней
    if category:
        category_path = scenes_path / category
        if not category_path.exists():
            print(f"[ОШИБКА] Категория {category} не найдена в {scenes_dir}!")
            return []
        search_path = category_path
    else:
        search_path = scenes_path
    
    scenes = []
    for file_path in search_path.rglob("*"):
        if file_path.is_file() and file_path.suffix.lower() in VIDEO_EXTS:
            scenes.append(file_path)
    
    return sorted(scenes)


def main():
    """
    Основной процесс.
    
    v4.0: Добавлена поддержка категорий через аргументы командной строки.
    """
    parser = argparse.ArgumentParser(
        description="Создание эмбеддингов для видео сцен (v4.0 - с категориями)"
    )
    parser.add_argument(
        "--category",
        default=DEFAULT_CATEGORY,
        help=f"Категория для обработки (по умолчанию: {DEFAULT_CATEGORY})"
    )
    parser.add_argument(
        "--scenes-dir",
        default=SCENES_DIR,
        help=f"Директория со сценами (по умолчанию: {SCENES_DIR})"
    )
    
    args = parser.parse_args()
    category = args.category
    scenes_dir = args.scenes_dir
    
    print("=" * 70)
    print("  ЭТАП 2: СОЗДАНИЕ ВИДЕО-ЭМБЕДДИНГОВ v4.0 (КАТЕГОРИИ)")
    print("  (Perceptual Hash + Color Histogram)")
    print("=" * 70)
    
    print(f"\n  💡 Эта версия БЕЗ AI моделей - использует computer vision")
    print(f"  ✅ 100% стабильная работа на любой системе")
    print(f"  ✅ Быстрая обработка")
    print(f"  ✅ Отличный поиск похожих видео")
    print(f"  📁 Категория: {category}")
    
    # Инициализация Qdrant
    print(f"\n[1/3] Инициализация Qdrant...")
    try:
        qdrant_client = init_qdrant(category)
        print(f"  ✓ Qdrant: {QDRANT_HOST}:{QDRANT_PORT}")
        print(f"  ✓ Коллекция: {get_collection_name(category)}")
    except Exception as e:
        print(f"  ✗ Ошибка: {e}")
        input("\nНажмите Enter для выхода...")
        sys.exit(1)
    
    # Поиск сцен
    print(f"\n[2/3] Поиск сцен в {scenes_dir}/{category}/...")
    all_scenes = get_scenes(scenes_dir, category)
    
    if not all_scenes:
        print(f"  ✗ Видеофайлы не найдены в {scenes_dir}/{category}/")
        print(f"  Сначала запустите narezka_windows.py с категорией '{category}'")
        input("\nНажмите Enter для выхода...")
        sys.exit(1)
    
    print(f"  ✓ Найдено сцен: {len(all_scenes)}")
    
    # Обработка
    print(f"\n[3/3] Параллельная обработка ({MAX_WORKERS} потоков)...")
    print()
    
    stats["total_files"] = len(all_scenes)
    
    with tqdm(total=len(all_scenes), desc=f"Эмбеддинги [{category}]", unit="файл") as pbar:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = [
                executor.submit(process_scene_worker, scene_path, qdrant_client, category, pbar)
                for scene_path in all_scenes
            ]
            
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    tqdm.write(f"  [ОШИБКА] Воркер: {e}")
                    with stats_lock:
                        stats["errors"] += 1
    
    # Итоги
    print("\n" + "=" * 70)
    print("  РЕЗУЛЬТАТЫ")
    print("=" * 70)
    print(f"  ✓ Создано: {stats['embeddings_created']}")
    print(f"  ⏭️  Пропущено: {stats['skipped']}")
    print(f"  ✗ Ошибок: {stats['errors']}")
    
    collection_name = get_collection_name(category)
    try:
        offset = None
        total = 0
        while True:
            result, offset = qdrant_client.scroll(
                collection_name=collection_name,
                limit=100,
                offset=offset,
                with_payload=False,
                with_vectors=False
            )
            total += len(result)
            if offset is None:
                break
        print(f"\n  📊 Всего в '{category}': {total} сцен")
    except:
        pass
    
    print(f"\nСледующий этап: python search_simple.py --category {category}")
    print("=" * 70)


if __name__ == "__main__":
    main()
