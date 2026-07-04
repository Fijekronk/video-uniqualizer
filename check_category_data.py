#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для проверки данных в категориях Qdrant
"""

from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, Range
from pathlib import Path

COLLECTION_PREFIX = "video_scenes"
DEFAULT_CATEGORY = "default"

def get_collection_name(category: str = DEFAULT_CATEGORY) -> str:
    """Формирует имя коллекции для категории."""
    normalized = "".join(c if c.isalnum() or c == "_" else "_" for c in category.lower())
    return f"{COLLECTION_PREFIX}_{normalized}"


def get_all_categories_stats():
    """Получает статистику по всем категориям."""
    try:
        client = QdrantClient(host="localhost", port=6333)
        collections = client.get_collections().collections
        
        stats = {}
        for collection in collections:
            if collection.name.startswith(COLLECTION_PREFIX + "_"):
                category_name = collection.name[len(COLLECTION_PREFIX) + 1:]
                try:
                    info = client.get_collection(collection.name)
                    stats[category_name] = {
                        "points_count": info.points_count,
                        "collection_name": collection.name
                    }
                except:
                    # Если ошибка - используем count
                    try:
                        count_result = client.count(collection_name=collection.name)
                        points_count = count_result.count if hasattr(count_result, 'count') else 0
                        stats[category_name] = {
                            "points_count": points_count,
                            "collection_name": collection.name
                        }
                    except:
                        stats[category_name] = {"points_count": 0, "collection_name": collection.name}
        
        return stats
    except Exception as e:
        print(f"Ошибка получения статистики: {e}")
        return {}

def check_category(category: str):
    """Проверяет данные для конкретной категории."""
    print(f"\n{'='*60}")
    print(f"Проверка категории: {category}")
    print('='*60)
    
    # 1. Проверяем коллекцию Qdrant
    try:
        client = QdrantClient(host="localhost", port=6333)
        collection_name = get_collection_name(category)
        
        print(f"\n1. Qdrant коллекция: {collection_name}")
        
        # Проверяем существование
        collections = client.get_collections().collections
        exists = any(c.name == collection_name for c in collections)
        
        if not exists:
            print(f"   [ERROR] Коллекция НЕ СУЩЕСТВУЕТ!")
            return
        
        print(f"   [OK] Коллекция существует")
        
        # Получаем статистику
        collection_info = client.get_collection(collection_name=collection_name)
        points_count = collection_info.points_count
        
        print(f"   Количество точек: {points_count}")
        
        if points_count == 0:
            print(f"   [ERROR] КОЛЛЕКЦИЯ ПУСТАЯ!")
        
        # Получаем несколько примеров
        if points_count > 0:
            print(f"\n2. Примеры данных (первые 5):")
            results, _ = client.scroll(
                collection_name=collection_name,
                limit=5,
                with_payload=True,
                with_vectors=False
            )
            
            for i, point in enumerate(results, 1):
                payload = point.payload
                print(f"\n   Точка {i}:")
                print(f"      ID: {point.id}")
                print(f"      Scene: {payload.get('scene_name', 'N/A')}")
                print(f"      Duration: {payload.get('duration', 0):.2f}s")
                print(f"      File: {payload.get('file_path', 'N/A')}")
                
            # Проверяем диапазон длительностей
            print(f"\n3. Тестовый поиск (duration 5-15s):")
            from qdrant_client.models import Filter, FieldCondition, Range
            
            results, _ = client.scroll(
                collection_name=collection_name,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(key="duration", range=Range(gte=5.0, lte=15.0))
                    ]
                ),
                limit=10,
                with_payload=True,
                with_vectors=False
            )
            
            print(f"   Найдено сцен: {len(results)}")
            if len(results) > 0:
                durations = [r.payload.get('duration', 0) for r in results]
                print(f"   Длительности: {[f'{d:.1f}s' for d in durations[:5]]}")
        
    except Exception as e:
        print(f"   [ERROR] Ошибка Qdrant: {e}")
        import traceback
        traceback.print_exc()
    
    # 2. Проверяем файлы на диске
    print(f"\n4. Файлы на диске:")
    scenes_dir = Path("out_scenes") / category
    
    if not scenes_dir.exists():
        print(f"   [ERROR] Директория НЕ СУЩЕСТВУЕТ: {scenes_dir}")
        return
    
    print(f"   [OK] Директория: {scenes_dir}")
    
    # Считаем файлы
    video_files = list(scenes_dir.glob("*.mp4"))
    json_files = list(scenes_dir.glob("*.json"))
    
    print(f"   Видео файлы: {len(video_files)}")
    print(f"   JSON файлы: {len(json_files)}")
    
    if len(video_files) == 0:
        print(f"   [ERROR] НЕТ ВИДЕО ФАЙЛОВ!")
    
    # Показываем примеры
    if len(video_files) > 0:
        print(f"\n   Примеры файлов (первые 3):")
        for f in video_files[:3]:
            size_mb = f.stat().st_size / (1024 * 1024)
            print(f"      - {f.name} ({size_mb:.1f} MB)")


def main():
    print("\n" + "="*60)
    print("ПРОВЕРКА ДАННЫХ КАТЕГОРИЙ")
    print("="*60)
    
    # Получаем все категории
    try:
        stats = get_all_categories_stats()
        
        print(f"\nВсего категорий: {len(stats)}")
        
        for category, cat_stats in stats.items():
            points = cat_stats.get('points_count', 0)
            status = "OK" if points > 0 else "EMPTY"
            print(f"  [{status}] {category}: {points} точек")
        
        # Детальная проверка каждой категории
        for category in stats.keys():
            check_category(category)
        
        # Проверяем csgo отдельно если не в списке
        if 'csgo' not in stats:
            print(f"\n[WARNING] Категория 'csgo' не найдена в статистике!")
            check_category('csgo')
    
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
