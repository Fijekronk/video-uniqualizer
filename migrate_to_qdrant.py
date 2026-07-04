#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Миграция существующих эмбеддингов из embeddings_output.json в Qdrant.

Используйте этот скрипт если у вас УЖЕ ЕСТЬ embeddings_output.json
созданный старым embeddings.py (Vertex AI).

ВАЖНО: Этот скрипт НЕ нужен если вы начинаете с нуля!
       В таком случае просто запустите новый embeddings.py

Функциональность:
1. Читает embeddings_output.json
2. Преобразует GCS пути в локальные пути
3. Загружает векторы в Qdrant
4. Показывает прогресс

Использование:
    python migrate_to_qdrant.py
    python migrate_to_qdrant.py --input embeddings_output.json
"""

import sys
import json
import argparse
from pathlib import Path
from typing import Dict, List
import uuid
from tqdm import tqdm
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

# ==== Конфигурация ====
QDRANT_HOST = "localhost"
QDRANT_PORT = 6333
COLLECTION_NAME = "video_scenes"
EMBEDDING_DIMENSION = 1408  # Vertex AI Multimodal размерность


def init_qdrant() -> QdrantClient:
    """Инициализирует Qdrant и создает коллекцию."""
    try:
        client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
        
        # Проверяем существование коллекции
        collections = client.get_collections().collections
        collection_exists = any(c.name == COLLECTION_NAME for c in collections)
        
        if collection_exists:
            print(f"  ⚠️  Коллекция '{COLLECTION_NAME}' уже существует!")
            response = input("  Удалить существующую коллекцию? (yes/no): ")
            if response.lower() == 'yes':
                client.delete_collection(COLLECTION_NAME)
                print(f"  ✓ Коллекция удалена")
            else:
                print(f"  ℹ️  Будем добавлять к существующим данным")
                return client
        
        # Создаем новую коллекцию
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=EMBEDDING_DIMENSION, distance=Distance.COSINE)
        )
        print(f"  ✓ Коллекция '{COLLECTION_NAME}' создана")
        
        return client
        
    except Exception as e:
        print(f"\n[ОШИБКА] Не удалось подключиться к Qdrant: {e}")
        print(f"\nЗапустите Qdrant:")
        print(f"  docker run -p 6333:6333 qdrant/qdrant")
        sys.exit(1)


def convert_gcs_path_to_local(gcs_uri: str, local_path: str) -> str:
    """
    Преобразует GCS URI в локальный путь.
    
    Args:
        gcs_uri: gs://bucket/scenes/scene_001.mp4
        local_path: Локальный путь из JSON
        
    Returns:
        Абсолютный локальный путь
    """
    # Если local_path уже указан и существует - используем его
    if Path(local_path).exists():
        return str(Path(local_path).absolute())
    
    # Иначе пробуем найти в стандартных местах
    scene_name = Path(gcs_uri).name
    
    possible_dirs = [
        "segments",
        "out_scenes", 
        "scenes",
        Path("downloaded_videos") / "segments"
    ]
    
    for dir_path in possible_dirs:
        full_path = Path(dir_path) / scene_name
        if full_path.exists():
            return str(full_path.absolute())
    
    # Fallback - возвращаем как есть
    return local_path


def extract_metadata(item: Dict) -> Dict:
    """
    Извлекает метаданные из записи embeddings_output.json
    
    Args:
        item: Запись из JSON
        
    Returns:
        Словарь с метаданными для Qdrant
    """
    scene_name = item.get("scene_name", "")
    gcs_uri = item.get("gcs_uri", "")
    local_path = item.get("local_path", "")
    
    # Преобразуем путь
    file_path = convert_gcs_path_to_local(gcs_uri, local_path)
    
    # Пробуем извлечь метаданные из имени файла
    # Формат: source_videoname_scene_0001_start_12.34_end_18.56.mp4
    metadata = {
        "scene_name": scene_name,
        "file_path": file_path,
        "source_video": "unknown",
        "duration": 0.0,
        "start_time": 0.0,
        "end_time": 0.0
    }
    
    try:
        parts = scene_name.replace(".mp4", "").split("_")
        
        # Ищем start и end
        if "start" in parts:
            start_idx = parts.index("start")
            if start_idx + 1 < len(parts):
                metadata["start_time"] = float(parts[start_idx + 1])
        
        if "end" in parts:
            end_idx = parts.index("end")
            if end_idx + 1 < len(parts):
                metadata["end_time"] = float(parts[end_idx + 1])
        
        # Длительность
        if metadata["end_time"] > metadata["start_time"]:
            metadata["duration"] = metadata["end_time"] - metadata["start_time"]
        
        # Source video
        scene_idx = -1
        for i, part in enumerate(parts):
            if part == "scene":
                scene_idx = i
                break
        
        if scene_idx > 0:
            metadata["source_video"] = "_".join(parts[:scene_idx])
            
    except Exception as e:
        print(f"  [WARN] Не удалось извлечь метаданные из {scene_name}: {e}")
    
    return metadata


def migrate_data(input_file: str) -> None:
    """
    Основная функция миграции.
    
    Args:
        input_file: Путь к embeddings_output.json
    """
    print("=" * 70)
    print("  МИГРАЦИЯ EMBEDDINGS → QDRANT")
    print("=" * 70)
    
    # Проверка входного файла
    if not Path(input_file).exists():
        print(f"\n[ОШИБКА] Файл {input_file} не найден!")
        print(f"Убедитесь что у вас есть embeddings_output.json")
        sys.exit(1)
    
    # Загрузка данных
    print(f"\n[1/3] Загрузка {input_file}...")
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        print(f"  ✓ Загружено записей: {len(data)}")
    except Exception as e:
        print(f"  ✗ Ошибка чтения файла: {e}")
        sys.exit(1)
    
    # Инициализация Qdrant
    print(f"\n[2/3] Инициализация Qdrant...")
    client = init_qdrant()
    print(f"  ✓ Подключено к {QDRANT_HOST}:{QDRANT_PORT}")
    
    # Миграция данных
    print(f"\n[3/3] Миграция данных в Qdrant...")
    
    success_count = 0
    error_count = 0
    
    with tqdm(total=len(data), desc="Миграция", unit="эмбеддинг") as pbar:
        for item in data:
            try:
                # Получаем эмбеддинг
                embedding = item.get("embedding", [])
                
                if not embedding or len(embedding) != EMBEDDING_DIMENSION:
                    print(f"\n  [WARN] Пропуск {item.get('scene_name')}: неверная размерность")
                    error_count += 1
                    pbar.update(1)
                    continue
                
                # Получаем метаданные
                metadata = extract_metadata(item)
                
                # Создаем точку
                point_id = str(uuid.uuid4())
                client.upsert(
                    collection_name=COLLECTION_NAME,
                    points=[
                        PointStruct(
                            id=point_id,
                            vector=embedding,
                            payload=metadata
                        )
                    ]
                )
                
                success_count += 1
                pbar.set_postfix({"Успешно": success_count, "Ошибок": error_count})
                pbar.update(1)
                
            except Exception as e:
                error_count += 1
                print(f"\n  [ERROR] Ошибка миграции {item.get('scene_name')}: {e}")
                pbar.update(1)
    
    # Итоги
    print("\n" + "=" * 70)
    print("  РЕЗУЛЬТАТЫ МИГРАЦИИ")
    print("=" * 70)
    print(f"  ✓ Успешно мигрировано: {success_count}")
    print(f"  ✗ Ошибок: {error_count}")
    
    # Проверка финального состояния
    collection_info = client.get_collection(COLLECTION_NAME)
    print(f"\n  📊 Всего точек в Qdrant: {collection_info.points_count}")
    
    print("\nМиграция завершена!")
    print("Теперь можно использовать search_qdrant.py для поиска")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description="Миграция embeddings_output.json в Qdrant"
    )
    parser.add_argument(
        "--input", 
        default="embeddings_output.json",
        help="Путь к JSON файлу с эмбеддингами (по умолчанию: embeddings_output.json)"
    )
    
    args = parser.parse_args()
    
    migrate_data(args.input)


if __name__ == "__main__":
    main()
