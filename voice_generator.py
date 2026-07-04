#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Этап 7: Генерация озвучки с помощью Custom ElevenLabs TTS API (Telegram Bot).

ВЕРСИЯ 2.0: Адаптировано под Telegram Bot API (@elevenLabsVoicerBot)

Функциональность:
1. Чтение video_analysis.json с переписанными текстами
2. Генерация аудио для каждого сегмента через асинхронный API
3. Polling статуса задач до готовности
4. Скачивание готовых аудио файлов в temp_audio/
5. Измерение точной длительности каждого аудио
6. Создание audio_plan.json с путями к аудио и их длительностями

Зависимости:
pip install requests python-dotenv mutagen

ВАЖНО: Перед использованием необходимо:
1. Создать файл .env в корне проекта
2. Добавить в него ELEVENLABS_API_KEY=your_api_key_here
   (ключ от @elevenLabsVoicerBot в формате: number:base64)
"""

import os
import sys
import json
import argparse
from pathlib import Path
from typing import Dict, List, Optional
import time

try:
    import requests
except ImportError:
    print("\n[ОШИБКА] Библиотека requests не установлена!")
    print("Установите её командой:")
    print("pip install requests")
    input("\nНажмите Enter для выхода...")
    sys.exit(1)

try:
    from dotenv import load_dotenv
except ImportError:
    print("\n[ОШИБКА] Библиотека python-dotenv не установлена!")
    print("Установите её командой:")
    print("pip install python-dotenv")
    input("\nНажмите Enter для выхода...")
    sys.exit(1)

try:
    from mutagen.mp3 import MP3
except ImportError:
    print("\n[ОШИБКА] Библиотека mutagen не установлена!")
    print("Установите её командой:")
    print("pip install mutagen")
    input("\nНажмите Enter для выхода...")
    sys.exit(1)

# ==== Конфигурация ====
API_BASE_URL = "https://voiceapi.csv666.ru"
TEMP_AUDIO_DIR = "temp_audio"
OUTPUT_JSON = "audio_plan.json"

# API параметры
REQUEST_TIMEOUT = 30  # секунд на запрос
RETRY_ATTEMPTS = 3
RETRY_DELAY = 2  # секунды между попытками
POLLING_INTERVAL = 3  # секунды между проверками статуса
MAX_POLLING_TIME = 300  # максимум 5 минут ожидания на задачу

# Rate limiting для избежания 429 ошибок
REQUEST_DELAY = 2.0  # Секунды между запросами к API
_last_request_time = 0

def rate_limit_delay():
    """Ожидание между запросами для соблюдения rate limit."""
    global _last_request_time
    
    elapsed = time.time() - _last_request_time
    if elapsed < REQUEST_DELAY:
        wait_time = REQUEST_DELAY - elapsed
        print(f"  [RATE LIMIT] Ожидание {wait_time:.1f}с...")
        time.sleep(wait_time)
    
    _last_request_time = time.time()


def load_environment():
    """Загружает переменные окружения из .env файла."""
    load_dotenv()

    api_key = os.getenv("ELEVENLABS_API_KEY")
    if not api_key:
        print("\n[ОШИБКА] ELEVENLABS_API_KEY не найден в .env файле!")
        print("\nСоздайте файл .env в корне проекта с содержимым:")
        print("ELEVENLABS_API_KEY=your_api_key_here")
        sys.exit(1)

    print(f"  [OK] API Key загружен (длина: {len(api_key)} символов)")

    return api_key


def create_temp_directory():
    """Создает директорию для временных аудио файлов."""
    temp_dir = Path(TEMP_AUDIO_DIR)
    if not temp_dir.exists():
        temp_dir.mkdir(parents=True)
        print(f"  [OK] Создана директория: {TEMP_AUDIO_DIR}/")
    else:
        print(f"  [OK] Директория существует: {TEMP_AUDIO_DIR}/")

    return temp_dir


def create_task(text: str, api_key: str, voice_id: str = None, model_id: str = "eleven_multilingual_v2") -> Optional[int]:
    """
    Создает задачу синтеза речи.

    Args:
        text: Текст для озвучки
        api_key: API ключ
        voice_id: ID голоса (опционально)
        model_id: ID модели (по умолчанию: eleven_multilingual_v2)

    Returns:
        task_id если успешно, None иначе
    """
    url = f"{API_BASE_URL}/tasks"
    headers = {
        "X-API-Key": api_key,
        "Content-Type": "application/json"
    }
    data = {"text": text}

    # Если указан voice_id, создаем template с настройками
    if voice_id:
        data["template_settings"] = {
            "model_id": model_id,
            "voice_id": voice_id,
            "voice_settings": {
                "similarity_boost": 0.75,
                "speed": 1.0,
                "stability": 0.85,
                "use_speaker_boost": True
            }
        }
        print(f"  [INFO] Используется голос: {voice_id}")


    for attempt in range(RETRY_ATTEMPTS):
        try:
            # Rate limiting: ждем между запросами
            rate_limit_delay()
            
            response = requests.post(
                url,
                json=data,
                headers=headers,
                timeout=REQUEST_TIMEOUT
            )

            if response.status_code == 200:
                result = response.json()
                task_id = result.get("task_id")
                cost = result.get("message", "")
                print(f"  [OK] Задача создана: ID={task_id}, {cost}")
                return task_id

            elif response.status_code == 401:
                print(f"  [ERROR] Неверный API ключ (401 Unauthorized)")
                return None

            elif response.status_code == 402:
                print(f"  [ERROR] Недостаточно средств на балансе (402 Payment Required)")
                return None

            elif response.status_code == 422:
                error_data = response.json()
                print(f"  [ERROR] Ошибка валидации (422): {error_data.get('detail')}")
                return None
            
            elif response.status_code == 429:
                # Rate limit exceeded - ждем дольше
                wait_time = 60 if attempt == 0 else 120  # 1 мин, потом 2 мин
                print(f"  [WARN] Rate limit (429) - ожидание {wait_time}с...")
                if attempt < RETRY_ATTEMPTS - 1:
                    time.sleep(wait_time)
                    continue
                else:
                    print(f"  [ERROR] Rate limit не снят после {RETRY_ATTEMPTS} попыток")
                    return None

            else:
                print(f"  [ERROR] API вернул код {response.status_code}")
                print(f"  [ERROR] Ответ: {response.text[:200]}")

                if attempt < RETRY_ATTEMPTS - 1:
                    print(f"  [INFO] Попытка {attempt + 2}/{RETRY_ATTEMPTS} через {RETRY_DELAY}с...")
                    time.sleep(RETRY_DELAY)
                    continue

                return None

        except requests.exceptions.Timeout:
            print(f"  [ERROR] Таймаут запроса ({REQUEST_TIMEOUT}с)")
            if attempt < RETRY_ATTEMPTS - 1:
                print(f"  [INFO] Попытка {attempt + 2}/{RETRY_ATTEMPTS}...")
                time.sleep(RETRY_DELAY)
                continue
            return None

        except requests.exceptions.RequestException as e:
            print(f"  [ERROR] Ошибка сети: {e}")
            if attempt < RETRY_ATTEMPTS - 1:
                print(f"  [INFO] Попытка {attempt + 2}/{RETRY_ATTEMPTS}...")
                time.sleep(RETRY_DELAY)
                continue
            return None

    return None


def check_task_status(task_id: int, api_key: str) -> Optional[str]:
    """
    Проверяет статус задачи.

    Args:
        task_id: ID задачи
        api_key: API ключ

    Returns:
        Статус задачи ("waiting", "processing", "ending_processed", "error", etc.)
        или None если ошибка
    """
    url = f"{API_BASE_URL}/tasks/{task_id}/status"
    headers = {"X-API-Key": api_key}

    try:
        response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)

        if response.status_code == 200:
            result = response.json()
            status = result.get("status")
            return status

        elif response.status_code == 404:
            print(f"  [ERROR] Задача {task_id} не найдена (404)")
            return None

        else:
            print(f"  [ERROR] Ошибка проверки статуса: {response.status_code}")
            return None

    except Exception as e:
        print(f"  [ERROR] Ошибка при проверке статуса: {e}")
        return None


def wait_for_task_completion(task_id: int, api_key: str) -> bool:
    """
    Ждет завершения задачи (polling).

    Args:
        task_id: ID задачи
        api_key: API ключ

    Returns:
        True если задача завершена успешно ("ending_processed"),
        False если ошибка или таймаут
    """
    print(f"  -> Ожидание завершения задачи {task_id}...")

    start_time = time.time()
    while True:
        # Проверка таймаута
        elapsed = time.time() - start_time
        if elapsed > MAX_POLLING_TIME:
            print(f"  [ERROR] Таймаут ожидания (>{MAX_POLLING_TIME}с)")
            return False

        # Проверка статуса
        status = check_task_status(task_id, api_key)

        if status is None:
            return False

        if status in ["ending", "ending_processed"]:
            print(f"  [OK] Задача {task_id} завершена успешно (статус: {status})")
            return True

        elif status == "error" or status == "error_handled":
            print(f"  [ERROR] Задача {task_id} завершилась с ошибкой")
            return False

        elif status in ["waiting", "processing"]:
            # Продолжаем ждать
            print(f"  -> Статус: {status}, ожидание {POLLING_INTERVAL}с...")
            time.sleep(POLLING_INTERVAL)

        else:
            print(f"  [WARNING] Неизвестный статус: {status}")
            time.sleep(POLLING_INTERVAL)


def download_audio(task_id: int, api_key: str, output_path: str) -> bool:
    """
    Скачивает готовое аудио.

    Args:
        task_id: ID задачи
        api_key: API ключ
        output_path: Путь для сохранения MP3

    Returns:
        True если успешно, False иначе
    """
    url = f"{API_BASE_URL}/tasks/{task_id}/result"
    headers = {"X-API-Key": api_key}

    try:
        response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)

        if response.status_code == 200:
            # Сохраняем MP3
            with open(output_path, 'wb') as f:
                f.write(response.content)
            print(f"  [OK] Аудио скачано: {output_path}")
            return True

        elif response.status_code == 202:
            print(f"  [ERROR] Аудио еще не готово (202 Accepted)")
            return False

        elif response.status_code == 404:
            print(f"  [ERROR] Аудио не найдено (404)")
            return False

        else:
            print(f"  [ERROR] Ошибка скачивания: {response.status_code}")
            print(f"  [ERROR] Ответ: {response.text[:200]}")
            return False

    except Exception as e:
        print(f"  [ERROR] Ошибка при скачивании: {e}")
        return False


def generate_audio(text: str, api_key: str, output_path: str, voice_id: str = None, model_id: str = "eleven_multilingual_v2") -> bool:
    """
    Полный цикл генерации аудио: создание задачи → ожидание → скачивание.

    Args:
        text: Текст для озвучки
        api_key: API ключ
        output_path: Путь для сохранения MP3
        voice_id: ID голоса (опционально)
        model_id: ID модели (по умолчанию: eleven_multilingual_v2)

    Returns:
        True если успешно, False иначе
    """
    # Шаг 1: Создать задачу
    task_id = create_task(text, api_key, voice_id, model_id)
    if task_id is None:
        return False

    # Шаг 2: Ждать завершения
    success = wait_for_task_completion(task_id, api_key)
    if not success:
        return False

    # Шаг 3: Скачать аудио
    success = download_audio(task_id, api_key, output_path)
    return success


def measure_audio_duration(audio_path: str) -> float:
    """
    Измеряет точную длительность MP3 файла.

    Args:
        audio_path: Путь к MP3 файлу

    Returns:
        Длительность в секундах (float)
    """
    try:
        audio = MP3(audio_path)
        return audio.info.length
    except Exception as e:
        print(f"  [ERROR] Не удалось измерить длительность {audio_path}: {e}")
        return 0.0


def process_segments(
    segments: List[Dict],
    api_key: str,
    temp_dir: Path,
    voice_id: str = None,
    model_id: str = "eleven_multilingual_v2"
) -> List[Dict]:
    """
    Обрабатывает все сегменты: генерирует аудио и измеряет длительность.

    Args:
        segments: Список сегментов из video_analysis.json
        api_key: API ключ
        temp_dir: Директория для аудио файлов
        voice_id: ID голоса (опционально)
        model_id: ID модели (по умолчанию: eleven_multilingual_v2)

    Returns:
        Обновленный список сегментов с аудио данными
    """
    print(f"\n[PROCESS] Обработка {len(segments)} сегментов...")
    
    # Создание временной директории
    os.makedirs(TEMP_AUDIO_DIR, exist_ok=True)
    
    audio_segments = []
    
    for i, segment in enumerate(segments, 1):
        print(f"\n  ─── Сегмент {i}/{len(segments)} ───")
        
        # Получаем переписанный текст
        rewritten_text = segment.get("rewritten_text", "")
        if not rewritten_text:
            print(f"  [WARN] Нет переписанного текста, пропускаем...")
            continue
        
        original_duration = (segment["end_ms"] - segment["start_ms"]) / 1000.0
        print(f"  [INFO] Текст: {rewritten_text[:50]}...")
        print(f"  [INFO] Оригинальная длительность: {original_duration:.2f}с")
        
        # [1] Создание задачи
        print(f"\n  [1/4] Создание задачи...")
        task_id = create_task(rewritten_text, api_key, voice_id, model_id)  # ← ПЕРЕДАЕМ voice_id и model_id
        
        if not task_id:
            print(f"  [ERROR] Не удалось создать задачу, пропускаем сегмент")
            continue

    total = len(segments)
    updated_segments = []

    print(f"\n  [INFO] Всего сегментов для обработки: {total}")
    print(f"  [INFO] API: {API_BASE_URL}")
    print("")

    success_count = 0
    failed_count = 0
    total_duration = 0.0

    for i, segment in enumerate(segments):
        print(f"[{i+1}/{total}] Обработка сегмента {i+1}...")

        # Данные сегмента
        rewritten_text = segment.get("rewritten_text", "")
        
        # v5.1: SAFETY CHECK - не пропускаем сегменты с пустым текстом!
        if not rewritten_text:
            print(f"\n{'='*70}")
            print(f"  ⚠️  КРИТИЧЕСКОЕ ПРЕДУПРЕЖДЕНИЕ: ПУСТОЙ rewritten_text!")
            print(f"  → Сегмент {i+1} НЕ ДОЛЖЕН быть пустым - это потеря контекста!")
            print(f"{'='*70}\n")
            
            # Пробуем использовать оригинальный текст как fallback
            original_text = segment.get("text", "")
            if original_text:
                print(f"  ✓ Fallback: используем оригинальный текст ({len(original_text)} символов)")
                rewritten_text = original_text
            else:
                # Критическая ошибка - даже оригинального текста нет!
                print(f"  ❌ КРИТИЧНО: Оригинальный текст тоже пустой!")
                print(f"  → Сегмент будет пропущен, но это БАГ в коде!")
                segment["audio_file_path"] = None
                segment["actual_audio_duration"] = 0.0
                updated_segments.append(segment)
                failed_count += 1
                continue

        # Показываем превью текста
        preview = rewritten_text[:60] + "..." if len(rewritten_text) > 60 else rewritten_text
        print(f"  -> Текст: {preview}")
        print(f"  -> Символов: {len(rewritten_text)}")

        # Генерируем имя файла
        audio_filename = f"segment_{i:04d}.mp3"
        audio_path = temp_dir / audio_filename

        # Генерируем аудио (async: create → wait → download)
        print(f"  -> Создание задачи синтеза...")
        success = generate_audio(rewritten_text, api_key, str(audio_path), voice_id, model_id)

        if not success:
            print(f"  [ERROR] Не удалось сгенерировать аудио для сегмента {i+1}")
            segment["audio_file_path"] = None
            segment["actual_audio_duration"] = 0.0
            updated_segments.append(segment)
            failed_count += 1
            continue

        # Измеряем длительность
        duration = measure_audio_duration(str(audio_path))
        total_duration += duration

        print(f"  [OK] Длительность: {duration:.2f} сек")

        # Обновляем сегмент
        segment["audio_file_path"] = str(audio_path)
        segment["actual_audio_duration"] = round(duration, 3)
        updated_segments.append(segment)
        success_count += 1

        print("")

    # Статистика
    print("=" * 70)
    print("  СТАТИСТИКА ГЕНЕРАЦИИ")
    print("=" * 70)
    print(f"  Успешно: {success_count}/{total}")
    print(f"  Ошибок: {failed_count}/{total}")
    print(f"  Общая длительность аудио: {total_duration:.2f} сек ({total_duration/60:.1f} мин)")
    print("=" * 70)

    return updated_segments


def save_audio_plan(segments: List[Dict], output_path: str):
    """Сохраняет аудио план в JSON файл."""
    print(f"\n  [SAVE] Сохранение аудио плана...")

    output_data = {
        "segments": segments
    }

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print(f"  [OK] Аудио план сохранен: {output_path}")


def main():
    """Основной процесс."""
    parser = argparse.ArgumentParser(description="Генерация озвучки через Custom TTS API")
    parser.add_argument("input_json", help="Путь к video_analysis.json")
    parser.add_argument("-o", "--output", default=OUTPUT_JSON,
                       help="Путь к выходному audio_plan.json")
    parser.add_argument("--voice-id", default=None,
                       help="ID голоса для озвучки (опционально)")
    parser.add_argument("--model-id", default="eleven_multilingual_v2",
                       help="ID модели (по умолчанию: eleven_multilingual_v2)")

    args = parser.parse_args()

    print("=" * 70)
    print("  ЭТАП 7: ГЕНЕРАЦИЯ ОЗВУЧКИ (CUSTOM ELEVENLABS TTS API v2.0)")
    print("=" * 70)

    # Проверка входного файла
    if not os.path.exists(args.input_json):
        print(f"\n[ОШИБКА] Файл не найден: {args.input_json}")
        print(f"Сначала запустите transcriber_rewriter.py для создания video_analysis.json")
        sys.exit(1)

    print(f"\n  [INPUT] Входной файл: {args.input_json}")
    print(f"  [OUTPUT] Выходной файл: {args.output}")

    try:
        # Загрузка API ключа
        print(f"\n[1/5] Загрузка API ключа...")
        api_key = load_environment()

        # Загрузка входного JSON
        print(f"\n[2/5] Загрузка {args.input_json}...")
        if not os.path.exists(args.input_json):
            print(f"\n[ОШИБКА] Файл не найден: {args.input_json}")
            sys.exit(1)

        with open(args.input_json, 'r', encoding='utf-8') as f:
            data = json.load(f)

        segments = data.get("segments", [])
        print(f"  [OK] Загружено сегментов: {len(segments)}")
        
        if args.voice_id:
            print(f"  [INFO] Используется голос: {args.voice_id}")

        # Создание временной директории
        print(f"\n[3/5] Создание временной директории...")
        temp_dir = create_temp_directory()

        # [4/5] Генерация аудио для каждого сегмента
        print(f"\n[4/5] Генерация аудио файлов (async API)...")
        updated_segments = process_segments(segments, api_key, temp_dir, args.voice_id, args.model_id)

        # [5/5] Сохранение audio_plan.json
        print(f"\n[5/5] Сохранение аудио плана...")
        save_audio_plan(updated_segments, args.output)

        # Итоги
        print("\n" + "=" * 70)
        print("  УСПЕШНО!")
        print("=" * 70)
        print(f"  [OK] Аудио файлы сохранены в: {TEMP_AUDIO_DIR}/")
        print(f"  [OK] Аудио план сохранен: {args.output}")
        print("\nСледующий этап: сборка финального видео")
        print("=" * 70)

    except Exception as e:
        print(f"\n[ОШИБКА] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
