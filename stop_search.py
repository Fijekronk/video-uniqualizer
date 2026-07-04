#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Утилита для принудительной остановки Vector Search deployment.

Использование:
  python stop_search.py

Функциональность:
- Читает конфигурацию из vector_search_config.json
- Проверяет статус deployment
- Выполняет undeploy если индекс развернут
- Останавливает биллинг за Vector Search endpoint

Зависимости: pip install google-cloud-aiplatform
"""

import os
import sys
import json

try:
    from google.cloud import aiplatform
except ImportError:
    print("\n[ОШИБКА] Библиотека aiplatform не установлена!")
    print("Установите её командой:")
    print("pip install google-cloud-aiplatform")
    input("\nНажмите Enter для выхода...")
    sys.exit(1)

# ==== Конфигурация ====
CREDENTIALS_PATH = "credentials.json"
VECTOR_CONFIG_FILE = "vector_search_config.json"


def load_config():
    """Загружает конфигурацию Vector Search."""
    if not os.path.exists(VECTOR_CONFIG_FILE):
        print(f"\n[ОШИБКА] Файл {VECTOR_CONFIG_FILE} не найден!")
        print("Сначала запустите vector_search_setup.py")
        sys.exit(1)

    with open(VECTOR_CONFIG_FILE, 'r') as f:
        config = json.load(f)

    return config


def init_aiplatform(config):
    """Инициализирует AI Platform клиент."""
    os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = CREDENTIALS_PATH

    aiplatform.init(
        project=config["project_id"],
        location=config["region"]
    )


def check_deployment_status(config):
    """Проверяет статус deployment."""
    try:
        endpoint = aiplatform.MatchingEngineIndexEndpoint(
            index_endpoint_name=config["endpoint_resource_name"]
        )

        deployed_indexes = endpoint.deployed_indexes

        for deployed_index in deployed_indexes:
            if deployed_index.id == config["deployed_index_id"]:
                return True, deployed_index

        return False, None

    except Exception as e:
        print(f"  ✗ Ошибка проверки статуса: {e}")
        return False, None


def undeploy_index(config):
    """Выполняет undeploy индекса."""
    try:
        print(f"\n  🔨 Выполнение undeploy...")

        endpoint = aiplatform.MatchingEngineIndexEndpoint(
            index_endpoint_name=config["endpoint_resource_name"]
        )

        endpoint.undeploy_index(
            deployed_index_id=config["deployed_index_id"]
        )

        print(f"  ✓ Undeploy выполнен успешно")

        # Обновляем конфигурацию
        config["is_deployed"] = False
        with open(VECTOR_CONFIG_FILE, 'w') as f:
            json.dump(config, f, indent=2)

        return True

    except Exception as e:
        print(f"  ✗ Ошибка undeploy: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Основной процесс остановки."""
    print("=" * 70)
    print("  ОСТАНОВКА VECTOR SEARCH DEPLOYMENT")
    print("=" * 70)

    # Проверка credentials
    if not os.path.exists(CREDENTIALS_PATH):
        print(f"\n[ОШИБКА] Файл {CREDENTIALS_PATH} не найден!")
        sys.exit(1)

    # Загрузка конфигурации
    print(f"\n[1/3] Загрузка конфигурации...")
    config = load_config()
    print(f"  ✓ Index ID: {config['index_id']}")
    print(f"  ✓ Endpoint ID: {config['endpoint_id']}")

    # Инициализация
    print(f"\n[2/3] Инициализация AI Platform...")
    try:
        init_aiplatform(config)
        print(f"  ✓ Project ID: {config['project_id']}")
        print(f"  ✓ Region: {config['region']}")
    except Exception as e:
        print(f"  ✗ Ошибка инициализации: {e}")
        sys.exit(1)

    # Проверка статуса
    print(f"\n[3/3] Проверка статуса deployment...")
    is_deployed, deployed_info = check_deployment_status(config)

    if not is_deployed:
        print(f"  ℹ️  Индекс уже НЕ развернут")
        print(f"  💰 Биллинг не активен")
        print("\n✓ Ничего не требуется делать")
        return

    print(f"  ⚠️  Индекс РАЗВЕРНУТ")
    print(f"  💸 Биллинг активен!")

    # Подтверждение
    print(f"\n  Выполнить undeploy для остановки биллинга?")
    confirm = input("  Введите 'yes' для подтверждения: ")

    if confirm.lower() != 'yes':
        print("\n  Отменено пользователем")
        return

    # Undeploy
    if undeploy_index(config):
        print("\n" + "=" * 70)
        print("  УСПЕШНО!")
        print("=" * 70)
        print(f"  ✓ Индекс undeploy выполнен")
        print(f"  💰 Биллинг остановлен")
        print("=" * 70)
    else:
        print("\n" + "=" * 70)
        print("  ОШИБКА")
        print("=" * 70)
        print(f"  ✗ Не удалось выполнить undeploy")
        print(f"  💡 Проверьте вручную через GCP Console")
        print("=" * 70)


if __name__ == "__main__":
    main()
