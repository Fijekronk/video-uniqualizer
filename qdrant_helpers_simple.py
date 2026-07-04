#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Helper функции для работы с Qdrant в main_pipeline.py (БЕЗ AI).

Версия без PyTorch - использует visual similarity через perceptual hash.

v4.0: КАТЕГОРИИ ВИДЕО
- Каждая категория = отдельная коллекция в Qdrant
- Полная изоляция эмбеддингов между категориями
- Примеры категорий: "minecraft", "gameplay", "cooking", "tutorial" и т.д.
"""

from typing import List, Dict, Optional
import cv2
import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, Range, MatchValue, MatchAny, Distance, VectorParams

# ==== Конфигурация ====
QDRANT_HOST = "localhost"
QDRANT_PORT = 6333
COLLECTION_PREFIX = "video_scenes"  # Префикс для всех коллекций
DEFAULT_CATEGORY = "default"  # Категория по умолчанию
EMBEDDING_DIMENSION = 384  # dhash (256) + color hist (128)

# Глобальные переменные для кэширования
_qdrant_client = None


def get_collection_name(category: str = DEFAULT_CATEGORY) -> str:
    """
    Формирует имя коллекции для категории.
    
    Args:
        category: Название категории (например "minecraft", "cooking")
        
    Returns:
        Полное имя коллекции (например "video_scenes_minecraft")
    """
    # Нормализуем имя категории (lowercase, только буквы/цифры/подчеркивания)
    normalized = "".join(c if c.isalnum() or c == "_" else "_" for c in category.lower())
    return f"{COLLECTION_PREFIX}_{normalized}"


def init_qdrant_client() -> QdrantClient:
    """Инициализирует или возвращает существующий Qdrant клиент."""
    global _qdrant_client
    
    if _qdrant_client is None:
        _qdrant_client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
    
    return _qdrant_client


_collection_exists_cache = set()

def ensure_collection_exists(category: str = DEFAULT_CATEGORY) -> bool:
    """
    Создает коллекцию для категории если её нет.

    Args:
        category: Название категории

    Returns:
        True если коллекция существует или создана
    """
    # Кэш: не проверяем повторно коллекции, которые уже подтверждены
    if category in _collection_exists_cache:
        return True

    try:
        client = init_qdrant_client()
        collection_name = get_collection_name(category)

        # Проверяем существование
        collections = client.get_collections().collections
        exists = any(c.name == collection_name for c in collections)
        
        if not exists:
            print(f"  [INFO] Создание коллекции для категории '{category}'...")
            client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=EMBEDDING_DIMENSION,
                    distance=Distance.COSINE
                )
            )
            print(f"  ✓ Коллекция '{collection_name}' создана")

        _collection_exists_cache.add(category)
        return True
        
    except Exception as e:
        print(f"  [ERROR] Не удалось создать коллекцию для категории '{category}': {e}")
        return False


def list_categories() -> List[str]:
    """
    Получает список всех доступных категорий.
    
    Returns:
        Список названий категорий
    """
    try:
        client = init_qdrant_client()
        collections = client.get_collections().collections
        
        categories = []
        for collection in collections:
            if collection.name.startswith(COLLECTION_PREFIX + "_"):
                # Извлекаем имя категории из имени коллекции
                category_name = collection.name[len(COLLECTION_PREFIX) + 1:]
                categories.append(category_name)
        
        return sorted(categories)
        
    except Exception as e:
        print(f"  [ERROR] Ошибка получения списка категорий: {e}")
        return [DEFAULT_CATEGORY]


def compute_dhash(image: np.ndarray, hash_size: int = 16) -> List[float]:
    """Вычисляет difference hash для изображения."""
    try:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        resized = cv2.resize(gray, (hash_size + 1, hash_size))
        diff = resized[:, 1:] > resized[:, :-1]
        hash_vector = diff.flatten().astype(float)
        return hash_vector.tolist()
    except Exception as e:
        print(f"  [WARN] Ошибка dhash: {e}")
        return None


def compute_color_histogram(image: np.ndarray, bins: int = 8) -> List[float]:
    """Вычисляет цветовую гистограмму изображения."""
    try:
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        hist_h = cv2.calcHist([hsv], [0], None, [bins * bins], [0, 180])
        hist_s = cv2.calcHist([hsv], [1], None, [bins * bins], [0, 256])
        hist_h = cv2.normalize(hist_h, hist_h).flatten()
        hist_s = cv2.normalize(hist_s, hist_s).flatten()
        color_vector = np.concatenate([hist_h, hist_s])
        return color_vector.tolist()
    except Exception as e:
        print(f"  [WARN] Ошибка color hist: {e}")
        return None


def create_embedding_from_frame(frame: np.ndarray) -> Optional[List[float]]:
    """Создаёт эмбеддинг из кадра видео (без AI)."""
    try:
        dhash = compute_dhash(frame, hash_size=16)
        if dhash is None:
            return None
        
        color_hist = compute_color_histogram(frame, bins=8)
        if color_hist is None:
            return None
        
        embedding = dhash + color_hist
        return embedding
    except Exception as e:
        print(f"  [ERROR] Создание эмбеддинга: {e}")
        return None


def search_scenes_by_duration(min_duration: float = 3.0,
                               max_duration: float = 7.0,
                               top_k: int = 100,
                               exclude_source_videos: Optional[List[str]] = None,
                               category: str = DEFAULT_CATEGORY) -> List[Dict]:
    """
    Поиск сцен по длительности (основной метод для main_pipeline.py).
    
    v4.0: Добавлен параметр category для поиска только в указанной категории.
    
    Args:
        min_duration: Минимальная длительность сцены
        max_duration: Максимальная длительность сцены
        top_k: Количество результатов
        exclude_source_videos: Список source_video для исключения
        category: Категория для поиска (например "minecraft")
    
    Returns:
        Список найденных сцен
    """
    client = init_qdrant_client()
    collection_name = get_collection_name(category)
    
    # Проверяем существование коллекции
    if not ensure_collection_exists(category):
        print(f"  [WARN] Коллекция для категории '{category}' недоступна")
        return []
    
    # Строим фильтр
    filters = [
        FieldCondition(key="duration", range=Range(gte=min_duration, lte=max_duration))
    ]
    
    # v4.2: Отладочный вывод для диагностики
    print(f"  [DEBUG] Поиск в коллекции: {collection_name}")
    print(f"  [DEBUG] Диапазон duration: {min_duration:.2f}s - {max_duration:.2f}s")
    print(f"  [DEBUG] exclude_source_videos: {exclude_source_videos}")
    
    # Исключаем source_videos если указаны
    # v4.2: ИСПРАВЛЕНО - фильтруем пустые значения
    if exclude_source_videos and len(exclude_source_videos) > 0:
        # Убираем пустые строки и None
        exclude_list = [sv for sv in exclude_source_videos if sv and len(str(sv).strip()) > 0]
        
        if len(exclude_list) > 0:
            print(f"  [DEBUG] Исключаем {len(exclude_list)} source_video")
            # Используем MatchAny в must_not для исключения
            filters.append(
                FieldCondition(
                    key="source_video",
                    match=MatchAny(any=exclude_list)
                )
            )
            scroll_filter = Filter(
                must=[filters[0]],  # Только range по duration
                must_not=[filters[1]]  # Исключаем source_videos
            )
        else:
            print(f"  [DEBUG] Список исключений пуст после фильтрации")
            scroll_filter = Filter(must=filters)
    else:
        print(f"  [DEBUG] Без исключений source_video")
        scroll_filter = Filter(must=filters)
    
    # v4.9: Получаем ВСЕ подходящие сцены и рандомизируем
    # scroll() возвращает в порядке вставки — без рандомизации всегда одни и те же сцены
    import random

    try:
        print(f"  [DEBUG] Запрос к Qdrant...")
        # Получаем больше кандидатов для рандомизации (до 1000)
        fetch_limit = min(1000, max(top_k * 5, 500))
        all_results = []
        offset = None

        while len(all_results) < fetch_limit:
            batch_size = min(100, fetch_limit - len(all_results))
            results, next_offset = client.scroll(
                collection_name=collection_name,
                scroll_filter=scroll_filter,
                limit=batch_size,
                offset=offset,
                with_payload=True,
                with_vectors=False
            )
            all_results.extend(results)
            if next_offset is None or len(results) < batch_size:
                break  # Больше результатов нет
            offset = next_offset

        print(f"  [DEBUG] Qdrant вернул {len(all_results)} результатов (всего в базе)")
    except Exception as e:
        print(f"  [ERROR] Qdrant scroll error: {e}")
        import traceback
        traceback.print_exc()
        return []

    # v4.9: Рандомизируем и берём top_k
    random.shuffle(all_results)
    selected_results = all_results[:top_k]

    # Форматируем результаты
    formatted_results = []
    for point in selected_results:
        formatted_results.append({
            "id": point.id,
            "score": 1.0,
            "scene_name": point.payload.get("scene_name", ""),
            "file_path": point.payload.get("file_path", ""),
            "source_video": point.payload.get("source_video", ""),
            "duration": point.payload.get("duration", 0.0),
            "start_time": point.payload.get("start_time", 0.0),
            "end_time": point.payload.get("end_time", 0.0),
            "category": category
        })

    print(f"  [DEBUG] Выбрано {len(formatted_results)} случайных сцен из {len(all_results)}")
    return formatted_results


def search_scenes_by_visual(reference_frame: np.ndarray,
                             top_k: int = 100,
                             min_duration: float = 3.0,
                             max_duration: float = 7.0,
                             category: str = DEFAULT_CATEGORY) -> List[Dict]:
    """
    Поиск визуально похожих сцен (через perceptual hash).
    
    v4.0: Добавлен параметр category.
    
    Не используется в main_pipeline, но может быть полезно.
    """
    client = init_qdrant_client()
    collection_name = get_collection_name(category)
    
    # Проверяем существование коллекции
    if not ensure_collection_exists(category):
        print(f"  [WARN] Коллекция для категории '{category}' недоступна")
        return []
    
    # Создаем эмбеддинг для reference frame
    query_embedding = create_embedding_from_frame(reference_frame)
    if query_embedding is None:
        print(f"  [ERROR] Не удалось создать эмбеддинг для reference frame")
        return []
    
    # Строим фильтр по длительности
    filters = [
        FieldCondition(key="duration", range=Range(gte=min_duration, lte=max_duration))
    ]
    scroll_filter = Filter(must=filters)
    
    # Поиск
    try:
        results = client.search(
            collection_name=collection_name,
            query_vector=query_embedding,
            query_filter=scroll_filter,
            limit=top_k,
            with_payload=True
        )
    except Exception as e:
        print(f"  [ERROR] Qdrant search error: {e}")
        return []
    
    # Форматируем результаты
    formatted_results = []
    for hit in results:
        formatted_results.append({
            "id": hit.id,
            "score": hit.score,
            "scene_name": hit.payload.get("scene_name", ""),
            "file_path": hit.payload.get("file_path", ""),
            "source_video": hit.payload.get("source_video", ""),
            "duration": hit.payload.get("duration", 0.0),
            "start_time": hit.payload.get("start_time", 0.0),
            "end_time": hit.payload.get("end_time", 0.0),
            "category": category  # v4.0: Добавляем категорию
        })
    
    return formatted_results


def check_qdrant_available() -> bool:
    """Проверяет доступность Qdrant сервера."""
    try:
        client = init_qdrant_client()
        collections = client.get_collections()
        return True
    except Exception as e:
        print(f"  [ERROR] Qdrant недоступен: {e}")
        return False


# v4.2: Кеш для категорий с проблемами Pydantic (чтобы не спамить warnings)
_pydantic_error_cache = set()

def get_collection_stats(category: str = DEFAULT_CATEGORY) -> Dict:
    """
    Получает статистику коллекции для категории.
    
    v4.0: Добавлен параметр category.
    v4.2: Улучшена обработка ошибок Pydantic validation + кеш для warnings.
    """
    global _pydantic_error_cache
    
    try:
        client = init_qdrant_client()
        collection_name = get_collection_name(category)
        
        # Проверяем существование коллекции
        collections = client.get_collections().collections
        exists = any(c.name == collection_name for c in collections)
        
        if not exists:
            return {
                "name": collection_name,
                "category": category,
                "points_count": 0,
                "status": "not_exists"
            }
        
        # v4.2: Если у этой категории уже были Pydantic ошибки - сразу используем count
        if category in _pydantic_error_cache:
            try:
                count_result = client.count(collection_name=collection_name)
                points_count = count_result.count if hasattr(count_result, 'count') else 0
                
                return {
                    "name": collection_name,
                    "category": category,
                    "points_count": points_count,
                    "vectors_count": points_count,
                    "indexed_vectors_count": points_count,
                    "status": "green"
                }
            except Exception as count_error:
                # Молча возвращаем 0 если count тоже не работает
                return {
                    "name": collection_name,
                    "category": category,
                    "points_count": 0,
                    "status": "unknown"
                }
        
        try:
            collection_info = client.get_collection(collection_name=collection_name)
            
            # В новой версии Qdrant vectors_count может отсутствовать
            return {
                "name": collection_name,
                "category": category,
                "points_count": collection_info.points_count,
                "vectors_count": getattr(collection_info, 'vectors_count', collection_info.points_count),
                "indexed_vectors_count": getattr(collection_info, 'indexed_vectors_count', 0),
                "status": collection_info.status
            }
        except Exception as pydantic_error:
            # v4.2: Если Pydantic validation ошибка - добавляем в кеш и используем count
            if "validation" in str(pydantic_error).lower():
                # Добавляем в кеш, чтобы больше не выводить warning
                if category not in _pydantic_error_cache:
                    _pydantic_error_cache.add(category)
                    print(f"  [INFO] Категория '{category}' создана в старой версии Qdrant - используем упрощённый метод подсчёта")
                
                # Используем count вместо get_collection
                try:
                    count_result = client.count(collection_name=collection_name)
                    points_count = count_result.count if hasattr(count_result, 'count') else 0
                    
                    return {
                        "name": collection_name,
                        "category": category,
                        "points_count": points_count,
                        "vectors_count": points_count,
                        "indexed_vectors_count": points_count,
                        "status": "green"
                    }
                except Exception as count_error:
                    return {
                        "name": collection_name,
                        "category": category,
                        "points_count": 0,
                        "status": "unknown"
                    }
            else:
                raise
                
    except Exception as e:
        # Только выводим ошибку если это что-то серьёзное
        if "validation" not in str(e).lower():
            print(f"  [ERROR] Ошибка получения статистики для категории '{category}': {e}")
        return {
            "name": get_collection_name(category),
            "category": category,
            "points_count": 0,
            "error": str(e)
        }


def get_all_categories_stats() -> Dict[str, Dict]:
    """
    Получает статистику для всех категорий.
    
    Returns:
        Словарь {category_name: stats_dict}
    """
    categories = list_categories()
    
    if not categories:
        return {DEFAULT_CATEGORY: get_collection_stats(DEFAULT_CATEGORY)}
    
    stats = {}
    for category in categories:
        stats[category] = get_collection_stats(category)
    
    return stats


def delete_collection(category: str = DEFAULT_CATEGORY) -> bool:
    """
    Удаляет коллекцию для категории (для очистки).
    
    v4.0: Добавлен параметр category.
    """
    try:
        client = init_qdrant_client()
        collection_name = get_collection_name(category)
        client.delete_collection(collection_name=collection_name)
        print(f"  ✓ Коллекция {collection_name} (категория '{category}') удалена")
        return True
    except Exception as e:
        print(f"  [ERROR] Ошибка удаления коллекции для категории '{category}': {e}")
        return False


if __name__ == "__main__":
    # Тестирование
    print("=== ТЕСТ QDRANT HELPERS v4.0 (с категориями) ===")
    
    # 1. Проверка доступности
    print("\n[1/4] Проверка доступности Qdrant...")
    if check_qdrant_available():
        print("  ✓ Qdrant доступен")
    else:
        print("  ✗ Qdrant недоступен")
        exit(1)
    
    # 2. Список категорий
    print("\n[2/4] Получение списка категорий...")
    categories = list_categories()
    print(f"  Найдено категорий: {len(categories)}")
    for cat in categories:
        print(f"    - {cat}")
    
    if not categories:
        print("  [INFO] Категорий нет, используется 'default'")
        categories = [DEFAULT_CATEGORY]
    
    # 3. Статистика по категориям
    print("\n[3/4] Статистика по категориям...")
    all_stats = get_all_categories_stats()
    for category, stats in all_stats.items():
        print(f"  Категория: {category}")
        print(f"    Коллекция: {stats['name']}")
        print(f"    Точек: {stats['points_count']}")
        print(f"    Статус: {stats.get('status', 'unknown')}")
    
    # 4. Тестовый поиск в первой категории
    print("\n[4/4] Тестовый поиск...")
    test_category = categories[0] if categories else DEFAULT_CATEGORY
    print(f"  Поиск в категории: {test_category}")
    scenes = search_scenes_by_duration(
        min_duration=3.0,
        max_duration=7.0,
        top_k=5,
        category=test_category
    )
    print(f"  Найдено сцен: {len(scenes)}")
    
    if len(scenes) > 0:
        print(f"\n  Примеры:")
        for i, scene in enumerate(scenes[:3], 1):
            print(f"    {i}. {scene['scene_name']} ({scene['duration']:.1f}s)")
    
    print("\n=== ТЕСТ ЗАВЕРШЕН ===")

