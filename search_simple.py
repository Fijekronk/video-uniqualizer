#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Поиск видео сцен БЕЗ PyTorch (NO BUS ERROR).

ВЕРСИЯ 3.2 (SIMPLE):
- Поиск по метаданным (source_video, duration)
- БЕЗ AI моделей
- 100% стабильная работа

Для поиска по изображению - загрузите изображение и используйте его hash
"""

import sys
import argparse
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue, MatchText, Range

QDRANT_HOST = "localhost"
QDRANT_PORT = 6333
COLLECTION_NAME = "video_scenes"


def init_qdrant() -> QdrantClient:
    """Инициализирует Qdrant."""
    try:
        client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
        
        collections = client.get_collections().collections
        if not any(c.name == COLLECTION_NAME for c in collections):
            print(f"\n[ОШИБКА] Коллекция '{COLLECTION_NAME}' не найдена!")
            sys.exit(1)
        
        return client
        
    except Exception as e:
        print(f"\n[ОШИБКА] Qdrant недоступен: {e}")
        sys.exit(1)


def search_by_metadata(client: QdrantClient,
                       source_video: str = None,
                       min_duration: float = None,
                       max_duration: float = None,
                       limit: int = 20) -> List:
    """Поиск по метаданным."""
    
    filters = []
    
    if source_video:
        filters.append(
            FieldCondition(
                key="source_video",
                match=MatchText(text=source_video)
            )
        )
    
    if min_duration is not None:
        filters.append(
            FieldCondition(
                key="duration",
                range=Range(gte=min_duration)
            )
        )
    
    if max_duration is not None:
        filters.append(
            FieldCondition(
                key="duration",
                range=Range(lte=max_duration)
            )
        )
    
    scroll_filter = Filter(must=filters) if filters else None
    
    results, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=scroll_filter,
        limit=limit,
        with_payload=True,
        with_vectors=False
    )
    
    return results


def list_all_sources(client: QdrantClient):
    """Показывает все доступные source_video."""
    print("\n  Доступные source_video:")
    print("  " + "=" * 60)
    
    sources = set()
    offset = None
    
    while True:
        results, offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=100,
            offset=offset,
            with_payload=True,
            with_vectors=False
        )
        
        for point in results:
            source = point.payload.get("source_video", "unknown")
            sources.add(source)
        
        if offset is None:
            break
    
    for source in sorted(sources):
        print(f"  - {source}")
    
    print("  " + "=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="Поиск видео сцен БЕЗ AI (по метаданным)"
    )
    parser.add_argument("--source", help="Фильтр по source_video")
    parser.add_argument("--min-duration", type=float, help="Минимальная длительность")
    parser.add_argument("--max-duration", type=float, help="Максимальная длительность")
    parser.add_argument("--limit", type=int, default=20, help="Количество результатов")
    parser.add_argument("--list-sources", action="store_true", help="Показать все source_video")
    
    args = parser.parse_args()
    
    print("=" * 70)
    print("  ПОИСК ВИДЕО СЦЕН (SIMPLE - NO AI)")
    print("=" * 70)
    
    client = init_qdrant()
    
    # Подсчет точек
    try:
        offset = None
        total = 0
        while True:
            result, offset = client.scroll(
                collection_name=COLLECTION_NAME,
                limit=100,
                offset=offset,
                with_payload=False,
                with_vectors=False
            )
            total += len(result)
            if offset is None:
                break
        print(f"\n  📊 Всего сцен в базе: {total}")
    except:
        pass
    
    if args.list_sources:
        list_all_sources(client)
        return
    
    # Поиск
    print(f"\n  Поиск с фильтрами:")
    if args.source:
        print(f"    Source: {args.source}")
    if args.min_duration:
        print(f"    Min duration: {args.min_duration}s")
    if args.max_duration:
        print(f"    Max duration: {args.max_duration}s")
    
    results = search_by_metadata(
        client,
        source_video=args.source,
        min_duration=args.min_duration,
        max_duration=args.max_duration,
        limit=args.limit
    )
    
    # Вывод
    print(f"\n  Найдено: {len(results)} сцен")
    print("\n" + "=" * 70)
    
    for i, point in enumerate(results, 1):
        p = point.payload
        print(f"\n[{i}]")
        print(f"  Scene: {p.get('scene_name')}")
        print(f"  Source: {p.get('source_video')}")
        print(f"  Duration: {p.get('duration')}s")
        print(f"  Path: {p.get('file_path')}")
    
    print("\n" + "=" * 70)
    print("\n  💡 Для поиска по тексту установите: pip install sentence-transformers")
    print("     Затем используйте: search_stable.py")


if __name__ == "__main__":
    main()
