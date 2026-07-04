#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Этап 3: Создание или обновление Vertex AI Vector Search индекса.

Функциональность:
1. Загружает vector_search_data.json в Cloud Storage
2. Проверяет существование индекса (через vector_search_config.json)
3. ОБНОВЛЕНИЕ: Если индекс существует - обновляет данные (update_embeddings)
4. СОЗДАНИЕ: Если индекса нет - создает новый индекс и endpoint

ВАЖНО:
- Создание индекса: 30-60 минут
- Обновление индекса: 20-40 минут
- Deployment НЕ трогается (если был развернут - остается развернутым)

Зависимости: pip install google-cloud-storage google-cloud-aiplatform
"""

import sys
import io
# Fix Windows console encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import os
import json
from pathlib import Path
from typing import Optional

try:
    from google.cloud import storage
    from google.cloud import aiplatform
except ImportError:
    print("\n[ОШИБКА] Необходимые библиотеки GCP не установлены!")
    print("Установите их командой:")
    print("pip install google-cloud-storage google-cloud-aiplatform")
    input("\nНажмите Enter для выхода...")
    sys.exit(1)

# ==== Конфигурация ====
GCP_PROJECT_ID = "video-rewriter-mvp"  # TODO: уточнить project ID из credentials.json
GCP_REGION = "us-central1"
GCS_BUCKET_NAME = "unique-video-assets"
GCS_INDEX_FILE = "vector_index/embeddings.json"  # JSONL format, .json extension for Vector Search
GCS_INDEX_DIR = "vector_index/"  # ВАЖНО: Директория для Vector Search (с trailing slash!)

CREDENTIALS_PATH = "credentials.json"
VECTOR_DATA_FILE = "vector_search_data.json"  # JSONL format, .json extension

# Vector Search конфигурация
INDEX_DISPLAY_NAME = "video-scenes-index"
INDEX_DESCRIPTION = "Video scenes multimodal embeddings index"
EMBEDDING_DIMENSION = 1408
INDEX_DISTANCE_MEASURE = "DOT_PRODUCT_DISTANCE"  # Для Vertex AI embeddings

# Endpoint конфигурация
ENDPOINT_DISPLAY_NAME = "video-scenes-endpoint"
DEPLOYED_INDEX_ID = "video_scenes_deployed"


def get_project_id_from_credentials() -> str:
    """Извлекает project_id из credentials.json."""
    try:
        with open(CREDENTIALS_PATH, 'r') as f:
            creds = json.load(f)
            return creds.get('project_id', GCP_PROJECT_ID)
    except Exception as e:
        print(f"[ПРЕДУПРЕЖДЕНИЕ] Не удалось прочитать project_id из credentials: {e}")
        return GCP_PROJECT_ID


def init_gcp_clients():
    """Инициализирует GCP клиенты."""
    os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = CREDENTIALS_PATH

    project_id = get_project_id_from_credentials()

    # Инициализация
    print(f"  → Инициализация GCP: project={project_id}, region={GCP_REGION}")
    aiplatform.init(project=project_id, location=GCP_REGION)
    storage_client = storage.Client(project=project_id)

    return storage_client, project_id


def upload_index_data_to_gcs(storage_client: storage.Client, local_file: str, gcs_file_path: str, gcs_dir_path: str) -> str:
    """
    Загружает JSONL файл в Cloud Storage.

    Args:
        local_file: Локальный JSONL файл
        gcs_file_path: Путь к файлу в GCS (например, "vector_index/embeddings.jsonl")
        gcs_dir_path: Путь к директории для Vector Search (например, "vector_index/")

    Returns:
        GCS URI директории (с trailing slash) для использования в Vector Search
    """
    bucket = storage_client.bucket(GCS_BUCKET_NAME)
    blob = bucket.blob(gcs_file_path)

    print(f"  ↑ Загрузка {local_file} → gs://{GCS_BUCKET_NAME}/{gcs_file_path}")
    blob.upload_from_filename(local_file)

    file_uri = f"gs://{GCS_BUCKET_NAME}/{gcs_file_path}"
    dir_uri = f"gs://{GCS_BUCKET_NAME}/{gcs_dir_path}"

    print(f"  ✓ Файл загружен: {file_uri}")
    print(f"  ✓ Директория для Vector Search: {dir_uri}")
    print(f"  ⚠️  ВАЖНО: Vector Search использует директорию (с /), не файл!")

    return dir_uri


def create_vector_search_index(gcs_dir_uri: str) -> aiplatform.MatchingEngineIndex:
    """
    Создает Vector Search индекс.

    Args:
        gcs_dir_uri: GCS URI директории (должен заканчиваться на /)

    ВАЖНО: Это занимает 30-60 минут!
    """
    print(f"\n  🔨 Создание Vector Search индекса...")
    print(f"  📍 Contents URI: {gcs_dir_uri}")

    # Проверка что URI заканчивается на /
    if not gcs_dir_uri.endswith('/'):
        raise ValueError(f"GCS URI должен заканчиваться на /: {gcs_dir_uri}")

    print(f"  ✓ URI корректен (заканчивается на /)")
    print(f"  ⚠️  ВНИМАНИЕ: Создание займет 30-60 минут!")

    # Создание индекса с SHARD_SIZE_SMALL для совместимости с e2-standard-2
    index = aiplatform.MatchingEngineIndex.create_tree_ah_index(
        display_name=INDEX_DISPLAY_NAME,
        contents_delta_uri=gcs_dir_uri,
        dimensions=EMBEDDING_DIMENSION,
        approximate_neighbors_count=10,
        distance_measure_type=INDEX_DISTANCE_MEASURE,
        leaf_node_embedding_count=500,
        leaf_nodes_to_search_percent=7,
        description=INDEX_DESCRIPTION,
        shard_size="SHARD_SIZE_SMALL",  # Для e2-standard-2 требуется SMALL shard
    )

    print(f"  ✓ Индекс создан: {index.resource_name}")
    return index


def create_index_endpoint() -> aiplatform.MatchingEngineIndexEndpoint:
    """Создает endpoint для индекса."""
    print(f"\n  🔨 Создание Index Endpoint...")

    endpoint = aiplatform.MatchingEngineIndexEndpoint.create(
        display_name=ENDPOINT_DISPLAY_NAME,
        description="Endpoint for video scenes search",
        public_endpoint_enabled=True,
    )

    print(f"  ✓ Endpoint создан: {endpoint.resource_name}")
    return endpoint


def deploy_index_to_endpoint(
    index: aiplatform.MatchingEngineIndex,
    endpoint: aiplatform.MatchingEngineIndexEndpoint
) -> None:
    """
    Разворачивает индекс на endpoint.

    ВАЖНО: Это занимает 20-30 минут!
    """
    print(f"\n  🚀 Развертывание индекса на endpoint...")
    print(f"  ⚠️  ВНИМАНИЕ: Это займет 20-30 минут!")

    endpoint.deploy_index(
        index=index,
        deployed_index_id=DEPLOYED_INDEX_ID,
        display_name=DEPLOYED_INDEX_ID,
        machine_type="e2-standard-2",
        min_replica_count=1,
        max_replica_count=1,
    )

    print(f"  ✓ Индекс развернут на endpoint")


def load_existing_config(config_file: str = "vector_search_config.json") -> Optional[dict]:
    """
    Загружает существующий конфиг Vector Search.

    Returns:
        Словарь с конфигурацией или None если файл не найден/битый
    """
    if not os.path.exists(config_file):
        print(f"  ℹ️  Файл {config_file} не найден - будет создан новый индекс")
        return None

    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            config = json.load(f)

        # Валидация критических полей
        required_fields = ["index_resource_name", "endpoint_resource_name"]
        missing = [field for field in required_fields if field not in config]

        if missing:
            print(f"  ⚠️  Конфиг неполный (отсутствуют: {missing}) - будет создан новый индекс")
            return None

        print(f"  ✓ Загружен существующий конфиг:")
        print(f"     Index: {config.get('index_id', 'N/A')}")
        print(f"     Endpoint: {config.get('endpoint_id', 'N/A')}")
        print(f"     Deployed: {config.get('is_deployed', 'unknown')}")

        return config

    except Exception as e:
        print(f"  ⚠️  Ошибка чтения конфига: {e}")
        print(f"  ℹ️  Будет создан новый индекс")
        return None


def update_existing_index(
    index_resource_name: str,
    gcs_dir_uri: str
) -> aiplatform.MatchingEngineIndex:
    """
    Обновляет существующий Vector Search индекс новыми данными.

    Args:
        index_resource_name: Полный resource name существующего индекса
        gcs_dir_uri: GCS URI директории с новыми данными

    Returns:
        Обновленный индекс

    ВАЖНО: Обновление занимает 20-40 минут!
    """
    print(f"\n  🔄 Обновление существующего индекса...")
    print(f"  📍 Index: {index_resource_name}")
    print(f"  📍 New data URI: {gcs_dir_uri}")

    # Проверка что URI заканчивается на /
    if not gcs_dir_uri.endswith('/'):
        raise ValueError(f"GCS URI должен заканчиваться на /: {gcs_dir_uri}")

    print(f"  ✓ URI корректен (заканчивается на /)")
    print(f"  ⚠️  ВНИМАНИЕ: Обновление займет 20-40 минут!")

    # Получаем существующий индекс
    index = aiplatform.MatchingEngineIndex(index_name=index_resource_name)

    # Обновляем embeddings
    print(f"  → Вызов update_embeddings()...")
    index = index.update_embeddings(
        contents_delta_uri=gcs_dir_uri
    )

    print(f"  ✓ Индекс обновлен успешно")
    return index


def save_index_config(index: aiplatform.MatchingEngineIndex, endpoint: aiplatform.MatchingEngineIndexEndpoint, deployed: bool = False):
    """Сохраняет конфигурацию индекса для использования в search.py."""
    config = {
        "index_resource_name": index.resource_name,
        "index_id": index.name,
        "endpoint_resource_name": endpoint.resource_name,
        "endpoint_id": endpoint.name,
        "deployed_index_id": DEPLOYED_INDEX_ID,
        "project_id": get_project_id_from_credentials(),
        "region": GCP_REGION,
        "is_deployed": deployed,  # Флаг статуса deployment
    }

    config_file = "vector_search_config.json"
    with open(config_file, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2)

    print(f"\n  📄 Конфигурация сохранена: {config_file}")


def main():
    """Основной процесс создания или обновления Vector Search индекса."""
    print("=" * 70)
    print("  ЭТАП 3: СОЗДАНИЕ/ОБНОВЛЕНИЕ VERTEX AI VECTOR SEARCH ИНДЕКСА")
    print("=" * 70)

    # Проверка файлов
    if not os.path.exists(CREDENTIALS_PATH):
        print(f"\n[ОШИБКА] Файл {CREDENTIALS_PATH} не найден!")
        input("\nНажмите Enter для выхода...")
        sys.exit(1)

    if not os.path.exists(VECTOR_DATA_FILE):
        print(f"\n[ОШИБКА] Файл {VECTOR_DATA_FILE} не найден!")
        print(f"Сначала запустите firestore_upload.py")
        input("\nНажмите Enter для выхода...")
        sys.exit(1)

    # Инициализация
    print(f"\n[1/5] Инициализация GCP клиентов...")
    try:
        storage_client, project_id = init_gcp_clients()
        print(f"  ✓ Project ID: {project_id}")
    except Exception as e:
        print(f"  ✗ Ошибка инициализации: {e}")
        input("\nНажмите Enter для выхода...")
        sys.exit(1)

    # Проверка существования индекса
    print(f"\n[2/5] Проверка существующей конфигурации...")
    existing_config = load_existing_config()

    # Загрузка данных в GCS
    print(f"\n[3/5] Загрузка vector data в Cloud Storage...")
    try:
        gcs_dir_uri = upload_index_data_to_gcs(
            storage_client,
            VECTOR_DATA_FILE,
            GCS_INDEX_FILE,  # Путь к файлу для загрузки
            GCS_INDEX_DIR    # Путь к директории для Vector Search
        )
    except Exception as e:
        print(f"  ✗ Ошибка загрузки: {e}")
        input("\nНажмите Enter для выхода...")
        sys.exit(1)

    # Ветка: Обновление или Создание
    if existing_config:
        # ПУТЬ ОБНОВЛЕНИЯ
        print(f"\n[4/5] Обновление существующего индекса...")
        print(f"  ⏱️  Ожидаемое время: 20-40 минут")
        print(f"  💡 Можете закрыть терминал - процесс продолжится в облаке")

        try:
            index = update_existing_index(
                existing_config["index_resource_name"],
                gcs_dir_uri
            )
        except Exception as e:
            print(f"  ✗ Ошибка обновления индекса: {e}")
            import traceback
            traceback.print_exc()
            input("\nНажмите Enter для выхода...")
            sys.exit(1)

        # Получаем существующий endpoint
        print(f"\n[5/5] Проверка endpoint...")
        try:
            endpoint = aiplatform.MatchingEngineIndexEndpoint(
                index_endpoint_name=existing_config["endpoint_resource_name"]
            )
            print(f"  ✓ Endpoint найден: {endpoint.name}")
        except Exception as e:
            print(f"  ⚠️  Endpoint не найден, создаем новый: {e}")
            endpoint = create_index_endpoint()

        # Сохранение конфигурации (сохраняем текущий is_deployed статус)
        current_deployed_status = existing_config.get("is_deployed", False)
        save_index_config(index, endpoint, deployed=current_deployed_status)

        # Итоги
        print("\n" + "=" * 70)
        print("  УСПЕШНО! ИНДЕКС ОБНОВЛЕН")
        print("=" * 70)
        print(f"  ✓ Vector Search индекс обновлен новыми данными")
        print(f"  ✓ Index ID: {index.name}")
        print(f"  ✓ Endpoint ID: {endpoint.name}")
        print(f"  ℹ️  Deployment статус: {'развернут' if current_deployed_status else 'не развернут'}")
        print(f"\n  📄 Конфигурация: vector_search_config.json")
        print(f"\n  Следующий шаг:")
        print(f"  - Запустите search.py для поиска с обновленными данными")
        print("=" * 70)

    else:
        # ПУТЬ СОЗДАНИЯ (оригинальная логика)
        print(f"\n[4/5] Создание нового Vector Search индекса...")
        print(f"  ⏱️  Ожидаемое время: 30-60 минут")
        print(f"  💡 Можете закрыть терминал - процесс продолжится в облаке")

        try:
            index = create_vector_search_index(gcs_dir_uri)
        except Exception as e:
            print(f"  ✗ Ошибка создания индекса: {e}")
            import traceback
            traceback.print_exc()
            input("\nНажмите Enter для выхода...")
            sys.exit(1)

        # Создание endpoint
        print(f"\n[5/5] Создание Index Endpoint...")
        print(f"  💡 Endpoint будет пустым (без deployment) для экономии средств")
        print(f"  💡 Deployment произойдет автоматически при первом поиске")

        try:
            endpoint = create_index_endpoint()
        except Exception as e:
            print(f"  ✗ Ошибка создания endpoint: {e}")
            import traceback
            traceback.print_exc()
            input("\nНажмите Enter для выхода...")
            sys.exit(1)

        # Сохранение конфигурации (БЕЗ deployment)
        save_index_config(index, endpoint, deployed=False)

        # Итоги
        print("\n" + "=" * 70)
        print("  УСПЕШНО! ИНДЕКС СОЗДАН")
        print("=" * 70)
        print(f"  ✓ Vector Search индекс создан (хранится бесплатно)")
        print(f"  ✓ Index ID: {index.name}")
        print(f"  ✓ Endpoint ID: {endpoint.name}")
        print(f"  ⚠️  Индекс НЕ развернут на endpoint (экономия средств)")
        print(f"\n  📄 Конфигурация: vector_search_config.json")
        print(f"\n  Следующий шаг:")
        print(f"  - Запустите search.py для поиска (автоматически deploy/undeploy)")
        print(f"  - Используйте stop_search.py для принудительного undeploy")
        print("=" * 70)


if __name__ == "__main__":
    main()
