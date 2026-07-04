from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, Range

COLLECTION_NAME = "video_scenes"

def check_connection():
    """Проверка подключения к Qdrant"""
    print("=" * 70)
    print("  ПРОВЕРКА QDRANT")
    print("=" * 70)
    
    try:
        client = QdrantClient(host="localhost", port=6333)
        print("\n[1/4] Подключение к Qdrant...")
        print("  ✅ Подключено успешно!")
        return client
    except Exception as e:
        print(f"\n  ❌ Ошибка подключения: {e}")
        print(f"\n  Запустите Qdrant:")
        print(f"  docker run -p 6333:6333 qdrant/qdrant")
        return None


def check_collection(client):
    """Проверка существования коллекции"""
    print("\n[2/4] Проверка коллекции...")
    
    try:
        collections = client.get_collections().collections
        collection_exists = any(c.name == COLLECTION_NAME for c in collections)
        
        if collection_exists:
            print(f"  ✅ Коллекция '{COLLECTION_NAME}' найдена")
            return True
        else:
            print(f"  ❌ Коллекция '{COLLECTION_NAME}' не найдена!")
            print(f"\n  Доступные коллекции:")
            for c in collections:
                print(f"    - {c.name}")
            return False
            
    except Exception as e:
        print(f"  ❌ Ошибка: {e}")
        return False


def count_points(client):
    """Подсчет количества точек через scroll"""
    print("\n[3/4] Подсчет точек...")
    
    try:
        offset = None
        total_count = 0
        batch_size = 100
        
        while True:
            result, offset = client.scroll(
                collection_name=COLLECTION_NAME,
                limit=batch_size,
                offset=offset,
                with_payload=False,
                with_vectors=False
            )
            total_count += len(result)
            
            if offset is None:
                break
        
        print(f"  ✅ Всего точек: {total_count}")
        
        if total_count == 0:
            print(f"  ⚠️  Коллекция пустая! Запустите embeddings.py для заполнения")
            return 0
        
        return total_count
        
    except Exception as e:
        print(f"  ❌ Ошибка подсчета: {e}")
        return 0


def test_search(client):
    """Тестовый поиск"""
    print("\n[4/4] Тестовый поиск...")
    
    try:
        # Получаем первую точку для использования её вектора
        result, _ = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=1,
            with_payload=True,
            with_vectors=True
        )
        
        if not result:
            print("  ⚠️  Нет точек для тестового поиска")
            return
        
        # Используем вектор первой точки для поиска похожих
        test_vector = result[0].vector
        
        search_results = client.search(
            collection_name=COLLECTION_NAME,
            query_vector=test_vector,
            limit=5,
            with_payload=True
        )
        
        print(f"  ✅ Поиск работает! Найдено: {len(search_results)} результатов")
        
        # Показываем первый результат
        if search_results:
            top_result = search_results[0]
            print(f"\n  Пример результата:")
            print(f"    Score: {top_result.score:.4f}")
            print(f"    Scene: {top_result.payload.get('scene_name', 'unknown')}")
            print(f"    Source: {top_result.payload.get('source_video', 'unknown')}")
            print(f"    Duration: {top_result.payload.get('duration', 0):.2f}s")
        
    except Exception as e:
        print(f"  ❌ Ошибка поиска: {e}")


def show_sample_data(client):
    """Показывает примеры данных"""
    print("\n" + "=" * 70)
    print("  ПРИМЕРЫ ДАННЫХ")
    print("=" * 70)
    
    try:
        result, _ = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=3,
            with_payload=True,
            with_vectors=False
        )
        
        for i, point in enumerate(result, 1):
            print(f"\n[Пример {i}]")
            print(f"  ID: {point.id}")
            for key, value in point.payload.items():
                if key != "created_at":
                    print(f"  {key}: {value}")
        
    except Exception as e:
        print(f"  ❌ Ошибка: {e}")


def main():
    # 1. Подключение
    client = check_connection()
    if not client:
        return
    
    # 2. Проверка коллекции
    if not check_collection(client):
        return
    
    # 3. Подсчет точек
    count = count_points(client)
    
    # 4. Тестовый поиск
    if count > 0:
        test_search(client)
        show_sample_data(client)
    
    # Итоги
    print("\n" + "=" * 70)
    print("  ИТОГИ")
    print("=" * 70)
    
    if count > 0:
        print("  ✅ Qdrant работает корректно!")
        print(f"  ✅ База содержит {count} видео сцен")
        print("\n  Следующие шаги:")
        print("  1. Запустите: python search.py \"ваш запрос\"")
        print("  2. Или запустите: python main_pipeline.py --youtube-url \"...\"")
    else:
        print("  ⚠️  База пустая")
        print("\n  Следующие шаги:")
        print("  1. Запустите: python narezka_windows.py")
        print("  2. Затем: python embeddings.py")
    
    print("\n  📊 Dashboard: http://localhost:6333/dashboard")
    print("=" * 70)


if __name__ == "__main__":
    main()
