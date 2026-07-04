#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Этап 6: Транскрибация, анализ и рерайт видео с помощью Gemini 1.5 Flash.

Функциональность:
1. Загрузка видео в GCS
2. Отправка в Gemini для анализа
3. Получение транскрипции + визуального контекста + рерайта
4. Сохранение результата в JSON

Зависимости: pip install google-cloud-storage google-cloud-aiplatform

ВАЖНО: Перед использованием необходимо включить Gemini API в GCP Console:
1. Перейти в GCP Console → Vertex AI → Model Garden
2. Найти Gemini 1.5 Flash
3. Нажать "Enable API" или "Get Started"
4. Дождаться активации (несколько минут)
"""

import os
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List

try:
    from google.cloud import storage
    from google.cloud import aiplatform
    import vertexai
    from vertexai.generative_models import GenerativeModel, Part
except ImportError:
    print("\n[ОШИБКА] Библиотеки GCP не установлены!")
    print("Установите их командой:")
    print("pip install google-cloud-storage google-cloud-aiplatform")
    input("\nНажмите Enter для выхода...")
    sys.exit(1)

LANGUAGE_NAMES = {
    "ru": "Russian",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "pt": "Portuguese",
    "pl": "Polish",
    "tr": "Turkish",
    "nl": "Dutch",
    "sv": "Swedish",
    "cs": "Czech",
    "ar": "Arabic",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "hi": "Hindi",
    "uk": "Ukrainian"
}

def get_analysis_prompt(language: str = "en") -> str:
    """
    Генерирует промпт для Gemini с учетом целевого языка.
    
    Args:
        language: Код языка (ru, en, es, etc.)
    
    Returns:
        Промпт для Gemini
    """
    lang_name = LANGUAGE_NAMES.get(language, "English")
    
    # Специальные инструкции для разных языков
    if language == "ru":
        style_instruction = "The rewrite must be in Russian, in a 'catchy YouTube' style - engaging, dynamic, and attention-grabbing for Russian-speaking audience."
    elif language == "es":
        style_instruction = "The rewrite must be in Spanish, in a 'catchy YouTube' style - engaging, dynamic, and attention-grabbing for Spanish-speaking audience."
    elif language == "fr":
        style_instruction = "The rewrite must be in French, in a 'catchy YouTube' style - engaging, dynamic, and attention-grabbing for French-speaking audience."
    elif language == "de":
        style_instruction = "The rewrite must be in German, in a 'catchy YouTube' style - engaging, dynamic, and attention-grabbing for German-speaking audience."
    elif language == "zh":
        style_instruction = "The rewrite must be in Chinese, in a 'catchy YouTube' style - engaging, dynamic, and attention-grabbing for Chinese-speaking audience."
    elif language == "ja":
        style_instruction = "The rewrite must be in Japanese, in a 'catchy YouTube' style - engaging, dynamic, and attention-grabbing for Japanese-speaking audience."
    elif language == "ar":
        style_instruction = "The rewrite must be in Arabic, in a 'catchy YouTube' style - engaging, dynamic, and attention-grabbing for Arabic-speaking audience."
    else:
        # Для остальных языков общая инструкция
        style_instruction = f"The rewrite must be in {lang_name}, in a 'catchy YouTube' style - engaging, dynamic, and attention-grabbing for {lang_name}-speaking audience."
    
    prompt = f"""Analyze this video carefully. Perform three tasks:

1. Transcription: Provide a word-for-word transcript with start/end timestamps for each logical phrase or sentence. Timestamps should be in milliseconds. Transcribe in the ORIGINAL language spoken in the video.

2. Visual Context: Briefly describe what is happening visually during each phrase (colors, objects, actions, camera movements). Write this in English.

3. Rewrite: Create a new, unique version of the text. {style_instruction} The estimated reading time of the rewritten text should match the duration of the original phrase. IMPORTANT: The rewritten text MUST be in {lang_name} language!

Return the result ONLY as a valid JSON object with NO additional text or markdown formatting. Use this exact structure:

{{
  "segments": [
    {{
      "start_ms": 0,
      "end_ms": 5000,
      "original_text": "original phrase here",
      "visual_context": "description of visual elements",
      "rewritten_text": "catchy rewritten version in {lang_name} here"
    }}
  ]
}}

CRITICAL: 
- Return ONLY the JSON object, no markdown code blocks, no explanations.
- The "rewritten_text" field MUST be in {lang_name} language!
- If the video has no speech, create engaging narration in {lang_name} based on the visual content."""

    return prompt

# ==== Конфигурация ====
GCP_PROJECT_ID = "uniquevideo-482119"
GCP_REGION = "us-central1"
GCS_BUCKET_NAME = "unique-video-assets"
GCS_TEMP_FOLDER = "temp_videos"  # Временная папка для анализируемых видео

CREDENTIALS_PATH = "credentials.json"
GEMINI_MODEL = "gemini-2.5-flash"  # Обновлено: конец 2025 года

# Multimodal prompt для Gemini
ANALYSIS_PROMPT = """Analyze this video carefully. Perform three tasks:

1. Transcription: Provide a word-for-word transcript with start/end timestamps for each logical phrase or sentence. Timestamps should be in milliseconds.

2. Visual Context: Briefly describe what is happening visually during each phrase (colors, objects, actions, camera movements).

3. Rewrite: Create a new, unique version of the text. The rewrite must be in a 'catchy YouTube' style - engaging, dynamic, and attention-grabbing. The estimated reading time of the rewritten text should match the duration of the original phrase.

Return the result ONLY as a valid JSON object with NO additional text or markdown formatting. Use this exact structure:

{
  "segments": [
    {
      "start_ms": 0,
      "end_ms": 5000,
      "original_text": "original phrase here",
      "visual_context": "description of visual elements",
      "rewritten_text": "catchy rewritten version here"
    }
  ]
}

CRITICAL: Return ONLY the JSON object, no markdown code blocks, no explanations."""


def get_project_id_from_credentials() -> str:
    """Извлекает project_id из credentials.json."""
    try:
        with open(CREDENTIALS_PATH, 'r') as f:
            creds = json.load(f)
            return creds.get('project_id', GCP_PROJECT_ID)
    except Exception as e:
        print(f"[ПРЕДУПРЕЖДЕНИЕ] Не удалось прочитать project_id: {e}")
        return GCP_PROJECT_ID


def init_gcp_clients():
    """Инициализирует GCP клиенты."""
    os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = CREDENTIALS_PATH
    project_id = get_project_id_from_credentials()

    print(f"  -> Инициализация GCP: project={project_id}, region={GCP_REGION}")

    # Storage client
    storage_client = storage.Client(project=project_id)

    # Vertex AI initialization
    vertexai.init(project=project_id, location=GCP_REGION)

    print(f"  [OK] GCP инициализирован")

    return storage_client, project_id


def upload_video_to_gcs(storage_client: storage.Client, local_path: str) -> str:
    """
    Загружает видео в GCS и возвращает GCS URI.

    Args:
        storage_client: GCS client
        local_path: Путь к локальному видео файлу

    Returns:
        GCS URI (gs://bucket/path/to/file.mp4)
    """
    print(f"\n  [UPLOAD] Загрузка видео в GCS...")

    # Генерируем уникальное имя файла
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = Path(local_path).name
    gcs_path = f"{GCS_TEMP_FOLDER}/{timestamp}_{filename}"

    # Загружаем
    bucket = storage_client.bucket(GCS_BUCKET_NAME)
    blob = bucket.blob(gcs_path)

    print(f"  -> Загрузка: {local_path}")
    print(f"  -> Назначение: gs://{GCS_BUCKET_NAME}/{gcs_path}")

    blob.upload_from_filename(local_path)

    gcs_uri = f"gs://{GCS_BUCKET_NAME}/{gcs_path}"
    print(f"  [OK] Видео загружено: {gcs_uri}")

    return gcs_uri


def analyze_video_with_gemini(gcs_uri: str, language: str = "en") -> Dict:
    """
    Отправляет видео в Gemini для анализа.

    Args:
        gcs_uri: GCS URI видео
        language: Целевой язык для рерайта (ru, en, es, etc.)

    Returns:
        Parsed JSON response от Gemini
    """
    lang_name = LANGUAGE_NAMES.get(language, "English")
    
    print(f"\n  [GEMINI] Анализ видео с помощью {GEMINI_MODEL}...")
    print(f"  [INFO] Регион: {GCP_REGION}")
    print(f"  [INFO] Целевой язык: {lang_name} ({language})")
    print(f"  [INFO] Это может занять несколько минут...")

    try:
        # Создаем модель
        model = GenerativeModel(GEMINI_MODEL)

        # Создаем Part с видео
        video_part = Part.from_uri(gcs_uri, mime_type="video/mp4")

        # ВАЖНО: Генерируем промпт с учетом языка!
        analysis_prompt = get_analysis_prompt(language)

        # Отправляем запрос
        print(f"  -> Отправка запроса в Gemini...")
        response = model.generate_content([video_part, analysis_prompt])  # ← ИСПОЛЬЗУЕМ НОВЫЙ ПРОМПТ

        print(f"  [OK] Получен ответ от Gemini")

        # Парсим JSON из ответа
        response_text = response.text.strip()

        # Убираем markdown code blocks если есть
        if response_text.startswith("```json"):
            response_text = response_text[7:]  # Убираем ```json
        if response_text.startswith("```"):
            response_text = response_text[3:]  # Убираем ```
        if response_text.endswith("```"):
            response_text = response_text[:-3]  # Убираем ```

        response_text = response_text.strip()

        # Парсим JSON
        try:
            result = json.loads(response_text)
            print(f"  [OK] JSON успешно распознан")
            print(f"  [OK] Найдено сегментов: {len(result.get('segments', []))}")
            return result
        except json.JSONDecodeError as e:
            print(f"  [ERROR] Ошибка парсинга JSON: {e}")
            print(f"\n  Ответ Gemini:")
            print(f"  {response_text[:500]}...")
            raise

    except Exception as e:
        print(f"  [ERROR] Ошибка анализа: {e}")
        import traceback
        traceback.print_exc()
        raise


def validate_result(result: Dict) -> bool:
    """Валидация структуры результата."""
    print(f"\n  [VALIDATE] Валидация результата...")

    if not isinstance(result, dict):
        print(f"  [ERROR] Результат не является словарем")
        return False

    if "segments" not in result:
        print(f"  [ERROR] Отсутствует поле 'segments'")
        return False

    segments = result["segments"]
    if not isinstance(segments, list):
        print(f"  [ERROR] 'segments' не является списком")
        return False

    required_fields = ["start_ms", "end_ms", "original_text", "visual_context", "rewritten_text"]

    for i, segment in enumerate(segments):
        for field in required_fields:
            if field not in segment:
                print(f"  [ERROR] Сегмент {i}: отсутствует поле '{field}'")
                return False

    print(f"  [OK] Валидация успешна")
    return True


def save_result(result: Dict, output_path: str):
    """Сохраняет результат в JSON файл."""
    print(f"\n  [SAVE] Сохранение результата...")

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"  [OK] Результат сохранен: {output_path}")

    # Статистика
    segments = result.get("segments", [])
    total_duration = 0
    total_original_chars = 0
    total_rewritten_chars = 0

    for seg in segments:
        duration = seg["end_ms"] - seg["start_ms"]
        total_duration += duration
        total_original_chars += len(seg["original_text"])
        total_rewritten_chars += len(seg["rewritten_text"])

    print(f"\n  [STATS] Статистика:")
    print(f"     Сегментов: {len(segments)}")
    print(f"     Общая длительность: {total_duration / 1000:.1f} сек")
    print(f"     Символов (оригинал): {total_original_chars}")
    print(f"     Символов (рерайт): {total_rewritten_chars}")


def main():
    """Основной процесс."""
    parser = argparse.ArgumentParser(description="Анализ видео с Gemini 1.5 Flash")
    parser.add_argument("video_path", help="Путь к локальному MP4 файлу")
    parser.add_argument("-o", "--output", default="video_analysis.json",
                       help="Путь к выходному JSON файлу (по умолчанию: video_analysis.json)")
    parser.add_argument("-l", "--language", default="en",
                       help="Целевой язык для рерайта (ru, en, es, fr, de, it, pt, pl, tr, nl, sv, cs, ar, zh, ja, ko, hi, uk)")

    args = parser.parse_args()

    print("=" * 70)
    print("  ЭТАП 6: ТРАНСКРИБАЦИЯ И РЕРАЙТ ВИДЕО (GEMINI 1.5 FLASH)")
    print("=" * 70)

    # Проверка входного файла
    if not os.path.exists(args.video_path):
        print(f"\n[ОШИБКА] Файл не найден: {args.video_path}")
        sys.exit(1)

    # Проверка credentials
    if not os.path.exists(CREDENTIALS_PATH):
        print(f"\n[ОШИБКА] Файл {CREDENTIALS_PATH} не найден!")
        sys.exit(1)

    print(f"\n  [INPUT] Входное видео: {args.video_path}")
    print(f"  [OUTPUT] Выходной файл: {args.output}")

    try:
        # [1/4] Инициализация GCP
        print(f"\n[1/4] Инициализация GCP клиентов...")
        storage_client, project_id = init_gcp_clients()

        # [2/4] Загрузка видео в GCS
        print(f"\n[2/4] Загрузка видео в Cloud Storage...")
        gcs_uri = upload_video_to_gcs(storage_client, args.video_path)

        # [3/4] Анализ с Gemini
        print(f"\n[3/4] Анализ видео с Gemini...")
        result = analyze_video_with_gemini(gcs_uri, args.language)

        # Валидация
        if not validate_result(result):
            print(f"\n[ОШИБКА] Результат не прошел валидацию")
            sys.exit(1)

        # [4/4] Сохранение результата
        print(f"\n[4/4] Сохранение результата...")
        save_result(result, args.output)

        # Итоги
        print("\n" + "=" * 70)
        print("  УСПЕШНО!")
        print("=" * 70)
        print(f"  [OK] Видео проанализировано")
        print(f"  [OK] Результат сохранен: {args.output}")
        print(f"  [OK] GCS URI: {gcs_uri}")
        print("\nСледующий этап: генерация озвучки и сборка видео")
        print("=" * 70)

    except Exception as e:
        print(f"\n[ОШИБКА] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
