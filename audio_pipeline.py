#!/usr/bin/env python3
"""
Audio Pipeline для генерации ТОЛЬКО аудио (без видео).

v2.0: Упрощенная версия main_pipeline.py для audio-only генерации.

Процесс:
1. Download YouTube video
2. Transcribe with Whisper
3. Rewrite script with Gemini
4. Generate audio with ElevenLabs
5. Save as MP3
"""

import argparse
import json
import os
import sys
from pathlib import Path

# КРИТИЧНО! Устанавливаем UTF-8 кодировку для Windows консоли
# Это позволяет выводить эмодзи и русские символы
if sys.platform == 'win32':
    try:
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    except Exception:
        pass

# v2.0.3: КРИТИЧНО! Загружаем .env файл для Google Cloud credentials
from dotenv import load_dotenv
load_dotenv()  # Загружаем GOOGLE_CLOUD_PROJECT и другие переменные

# Импортируем необходимые функции из main_pipeline
from main_pipeline import (
    download_youtube_video,
    transcribe_video_with_whisper,
    rewrite_full_text_with_gemini,
    extract_video_summary,
    load_config_from_file,
    get_video_duration
)

# Импортируем TTS функции
from voice_generator import generate_audio, measure_audio_duration


def concatenate_audio_segments(segment_files: list, output_path: str) -> bool:
    """
    Объединяет несколько MP3 файлов в один.
    
    Args:
        segment_files: Список путей к MP3 файлам
        output_path: Путь к выходному MP3 файлу
    
    Returns:
        True если успешно, False если ошибка
    """
    import subprocess
    
    if len(segment_files) == 0:
        log_print("  ✗ Нет аудио сегментов для объединения!")
        return False
    
    if len(segment_files) == 1:
        # Один файл - просто копируем
        import shutil
        shutil.copy(segment_files[0], output_path)
        log_print(f"  ✓ Один сегмент - копирование")
        return True
    
    # Множество файлов - используем FFmpeg concat
    log_print(f"  → Объединение {len(segment_files)} аудио сегментов...")
    log_print(f"  → Using FFmpeg stream copy (fast, no re-encoding)")
    
    # Создаём concat file
    concat_file = Path("audio_concat_list.txt")
    with open(concat_file, 'w', encoding='utf-8') as f:
        for segment_path in segment_files:
            abs_path = os.path.normpath(os.path.abspath(segment_path))
            f.write(f"file '{abs_path}'\n")
    
    # Команда FFmpeg для concat
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_file),
        "-c", "copy",  # Stream copy - без перекодирования
        output_path
    ]
    
    try:
        log_print(f"  → Running FFmpeg...")
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=300  # 5 минут макс
        )
        
        # Удаляем concat file
        try:
            concat_file.unlink(missing_ok=True)
        except:
            pass
        
        if result.returncode != 0:
            log_print(f"  ✗ FFmpeg error (return code: {result.returncode}):")
            log_print(f"  {result.stderr[:500]}")
            return False
        
        log_print(f"  ✓ Audio concatenated successfully")
        return True
        
    except subprocess.TimeoutExpired:
        log_print(f"  ✗ Timeout при объединении аудио (>5 минут)")
        return False
    except Exception as e:
        log_print(f"  ✗ Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


def split_text_into_chunks(text: str, max_words: int = 300) -> list:
    """
    Разбивает текст на chunks по границам предложений.
    
    Args:
        text: Исходный текст
        max_words: Максимум слов в одном chunk
    
    Returns:
        Список chunks (строк)
    """
    import re
    
    # Разбиваем на предложения
    sentences = re.split(r'(?<=[.!?])\s+', text)
    
    chunks = []
    current_chunk = []
    current_word_count = 0
    
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        
        sentence_words = len(sentence.split())
        
        if current_word_count + sentence_words > max_words and current_chunk:
            # Сохраняем текущий chunk
            chunks.append(' '.join(current_chunk))
            current_chunk = [sentence]
            current_word_count = sentence_words
        else:
            current_chunk.append(sentence)
            current_word_count += sentence_words
    
    # Добавляем последний chunk
    if current_chunk:
        chunks.append(' '.join(current_chunk))
    
    return chunks


def log_print(message: str, flush: bool = True):
    """
    Печатает сообщение в stdout с автоматическим flush.
    Это обеспечивает запись в лог файл в реальном времени.
    """
    try:
        print(message)
    except (UnicodeEncodeError, UnicodeDecodeError):
        # Windows консоль не поддерживает эмодзи - убираем их
        import re
        # Убираем эмодзи и другие unicode символы
        safe_message = message.encode('ascii', 'replace').decode('ascii')
        print(safe_message)
    if flush:
        sys.stdout.flush()


def main():
    """Основной пайплайн для audio-only генерации."""
    try:
        parser = argparse.ArgumentParser(
            description="Audio-only pipeline - transcribe, rewrite, generate audio"
        )
        parser.add_argument("--youtube-url", type=str, required=True, help="YouTube URL")
        parser.add_argument("--output", type=str, required=True, help="Output MP3 file")
        parser.add_argument("--config", type=str, required=True, help="Config JSON file")
        
        args = parser.parse_args()
        
        log_print("\n" + "="*70)
        log_print("🎵 AUDIO-ONLY PIPELINE v2.0")
        log_print("="*70 + "\n")
        log_print(f"[START] Output file: {args.output}")
        log_print(f"[START] Config file: {args.config}")
        log_print(f"[START] YouTube URL: {args.youtube_url}")
    except Exception as e:
        try:
            print(f"\n✗ ОШИБКА ПАРСИНГА АРГУМЕНТОВ: {e}", flush=True)
        except UnicodeEncodeError:
            print(f"\nERROR PARSING ARGUMENTS: {e}", flush=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    # Обёртка для всего кода - ловим любые ошибки
    try:
        # v2.0.4: КРИТИЧНО! Устанавливаем Google Cloud credentials ДО любых вызовов Gemini
        CREDENTIALS_PATH = "credentials.json"
        if os.path.exists(CREDENTIALS_PATH):
            # Используем АБСОЛЮТНЫЙ путь для GOOGLE_APPLICATION_CREDENTIALS
            abs_credentials_path = os.path.abspath(CREDENTIALS_PATH)
            log_print(f"[Google Cloud] Загрузка credentials из {abs_credentials_path}...")
            os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = abs_credentials_path
            
            # Читаем project_id из credentials.json
            try:
                with open(CREDENTIALS_PATH, 'r') as f:
                    creds = json.load(f)
                    project_id = creds.get('project_id')
                    if project_id:
                        os.environ['GOOGLE_CLOUD_PROJECT'] = project_id
                        log_print(f"  ✓ Project ID: {project_id}")
                        
                        # Инициализируем Vertex AI
                        import vertexai
                        vertexai.init(project=project_id, location="us-central1")
                        log_print(f"  ✓ Vertex AI initialized")
            except Exception as e:
                log_print(f"  ⚠️  Не удалось прочитать credentials: {e}")
        else:
            log_print(f"[Google Cloud] ⚠️  {CREDENTIALS_PATH} не найден - Gemini может не работать!")
        
        # Загружаем конфигурацию
        log_print("\n[1/5] Загрузка конфигурации...")
        
        try:
            # КРИТИЧНО: load_config_from_file УЖЕ устанавливает TARGET_LANGUAGE!
            # Она читает voice_language из конфига и устанавливает main_pipeline.TARGET_LANGUAGE
            load_config_from_file(args.config)
            log_print("  ✓ Config loaded")
        except Exception as config_err:
            log_print(f"  ✗ Ошибка загрузки конфига: {config_err}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
        
        # Импортируем модуль чтобы получить доступ к установленным переменным
        try:
            import main_pipeline
            log_print("  ✓ main_pipeline imported")
        except Exception as import_err:
            log_print(f"  ✗ Ошибка импорта main_pipeline: {import_err}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
        
        # Читаем конфиг еще раз для получения дополнительных параметров
        with open(args.config, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # Получаем настройки (TARGET_LANGUAGE уже установлен через load_config_from_file!)
        target_language = main_pipeline.TARGET_LANGUAGE  # ← Берём из уже установленной глобальной переменной!
        voice_id = config.get("voice_id", None)
        style = config.get("style", "High-energy Gaming YouTuber")
        elevenlabs_api_key = config.get("elevenlabs_api_key", "")
        
        if not elevenlabs_api_key:
            elevenlabs_api_key = os.getenv("ELEVENLABS_API_KEY", "")
        
        if not elevenlabs_api_key:
            log_print("  ✗ ELEVENLABS_API_KEY not found!")
            sys.exit(1)
        
        # Проверяем что язык установлен правильно
        log_print(f"  ✓ Target Language: {target_language.upper()}")
        log_print(f"  ✓ Voice ID: {voice_id or 'Default'}")
        log_print(f"  ✓ Style: {style}")
        log_print(f"  → [DEBUG] main_pipeline.TARGET_LANGUAGE = {main_pipeline.TARGET_LANGUAGE}")
        
        # Шаг 1: Download video
        log_print("\n[2/5] Downloading YouTube video...")
        log_print(f"  → URL: {args.youtube_url}")
        video_path, source_duration = download_youtube_video(args.youtube_url)
        
        if not video_path:
            log_print("  ✗ Failed to download video!")
            sys.exit(1)
        
        log_print(f"  ✓ Video downloaded: {source_duration:.1f}s ({source_duration/60:.1f} minutes)")
        log_print(f"  ✓ File: {video_path}")
        
        # Шаг 2: Transcribe
        log_print("\n[3/5] Transcribing video with Whisper...")
        log_print("  → This may take 1-3 minutes depending on video length...")
        original_text = transcribe_video_with_whisper(video_path)
        
        if not original_text or len(original_text) < 10:
            log_print("  ✗ Transcription failed or empty!")
            sys.exit(1)
        
        word_count = len(original_text.split())
        log_print(f"  ✓ Transcription complete!")
        log_print(f"  ✓ Characters: {len(original_text)}")
        log_print(f"  ✓ Words: {word_count}")
        log_print(f"  ✓ Preview: {original_text[:100]}...")
        
        # Извлекаем контекст
        log_print("\n  → Extracting video context...")
        video_context = extract_video_summary(original_text)
        
        # Шаг 3: Rewrite script (или пропускаем если Gemini не настроен)
        log_print("\n[4/5] Rewriting script with Gemini AI...")

        # v2.0.3: Проверяем наличие Google Cloud credentials
        has_google_cloud = bool(os.getenv("GOOGLE_CLOUD_PROJECT"))
        
        if not has_google_cloud:
            log_print("  ⚠️  GOOGLE_CLOUD_PROJECT not set - skipping rewrite!")
            log_print("  → Using original transcription text")
            rewritten_text = original_text
        else:
            log_print(f"  → Target duration: {source_duration:.1f}s")
            log_print(f"  → Target language: {target_language.upper()}")
            log_print(f"  → Style: {style}")
            log_print(f"  → [VERIFY] main_pipeline.TARGET_LANGUAGE = {main_pipeline.TARGET_LANGUAGE}")
            
            try:
                rewritten_text = rewrite_full_text_with_gemini(
                    original_text,
                    style=style,
                    video_context=video_context,
                    source_duration=source_duration
                )
                
                if not rewritten_text or len(rewritten_text) < 10:
                    log_print("  ✗ Rewriting returned empty text - using original!")
                    rewritten_text = original_text
            except Exception as rewrite_err:
                log_print(f"\n{'='*70}")
                log_print(f"  ✗ EXCEPTION в rewrite_full_text_with_gemini:")
                log_print(f"  → Тип: {type(rewrite_err).__name__}")
                log_print(f"  → Сообщение: {str(rewrite_err)}")
                log_print(f"{'='*70}")
                import traceback
                log_print(f"\n  → Traceback:")
                for line in traceback.format_exc().split('\n'):
                    log_print(f"    {line}")
                log_print(f"{'='*70}\n")
                log_print("  ⚠️  Используем оригинальный текст из-за ошибки")
                rewritten_text = original_text
        
        rewritten_word_count = len(rewritten_text.split())
        log_print(f"  ✓ Text ready!")
        log_print(f"  ✓ Characters: {len(rewritten_text)}")
        log_print(f"  ✓ Words: {rewritten_word_count}")
        log_print(f"  ✓ Preview: {rewritten_text[:100]}...")
        
        # Шаг 4: Generate audio
        log_print("\n[5/5] Generating audio with ElevenLabs...")
        log_print(f"  → Voice ID: {voice_id or 'default (API will choose)'}")
        log_print(f"  → Model: eleven_multilingual_v2")
        log_print(f"  → Language: {target_language.upper()}")
        
        # Разбиваем текст на chunks (ElevenLabs имеет лимит на длину текста)
        chunks = split_text_into_chunks(rewritten_text, max_words=300)
        log_print(f"  → Text split into {len(chunks)} chunks")
        log_print(f"  → Estimated time: {len(chunks) * 10}s (~{len(chunks) * 10 / 60:.1f} minutes)")
        
        # Создаём временную директорию для chunks
        temp_audio_dir = Path("temp_audio_chunks")
        temp_audio_dir.mkdir(exist_ok=True)
        
        # Генерируем аудио для каждого chunk
        chunk_files = []
        total_duration = 0.0
        
        log_print("")
        for i, chunk_text in enumerate(chunks, 1):
            log_print(f"  [{i}/{len(chunks)}] Generating chunk {i}...")
            log_print(f"    → Words: {len(chunk_text.split())}")
            log_print(f"    → Preview: {chunk_text[:60]}...")
            
            chunk_file = temp_audio_dir / f"chunk_{i:03d}.mp3"
            
            # Генерируем аудио
            success = generate_audio(
                chunk_text,
                elevenlabs_api_key,
                str(chunk_file),
                voice_id=voice_id,
                model_id="eleven_multilingual_v2"
            )
            
            if not success:
                log_print(f"    ✗ Failed to generate chunk {i}")
                continue
            
            # Измеряем длительность
            duration = measure_audio_duration(str(chunk_file))
            total_duration += duration
            
            log_print(f"    ✓ Generated: {duration:.2f}s")
            log_print(f"    ✓ File: {chunk_file.name}")
            chunk_files.append(str(chunk_file))
            log_print("")
        
        if len(chunk_files) == 0:
            log_print("\n  ✗ No audio chunks generated!")
            sys.exit(1)
        
        log_print(f"  ✓ Generated {len(chunk_files)}/{len(chunks)} chunks")
        log_print(f"  ✓ Total duration: {total_duration:.1f}s ({total_duration/60:.1f} minutes)")
        
        # Объединяем chunks в один файл
        log_print(f"\n[Final] Concatenating audio chunks...")
        
        if not concatenate_audio_segments(chunk_files, args.output):
            log_print("  ✗ Failed to concatenate audio!")
            sys.exit(1)
        
        # Проверяем финальный файл
        if os.path.exists(args.output):
            final_size_mb = os.path.getsize(args.output) / (1024 * 1024)
            log_print(f"  ✓ Final audio size: {final_size_mb:.2f} MB")
        
        # Cleanup временных файлов
        log_print(f"\n[Cleanup] Removing temporary files...")
        removed_count = 0
        for chunk_file in chunk_files:
            try:
                os.remove(chunk_file)
                removed_count += 1
            except:
                pass
        
        log_print(f"  ✓ Removed {removed_count} temporary chunks")
        
        try:
            temp_audio_dir.rmdir()
            log_print(f"  ✓ Removed temporary directory")
        except:
            pass
        
        # Удаляем скачанное видео
        try:
            if video_path and os.path.exists(video_path):
                os.remove(video_path)
                log_print(f"  ✓ Removed downloaded video")
        except:
            pass
        
        log_print(f"\n{'='*70}")
        log_print(f"✅ AUDIO GENERATION COMPLETE!")
        log_print(f"{'='*70}")
        log_print(f"📁 Output: {args.output}")
        log_print(f"⏱️  Duration: {total_duration:.1f}s ({total_duration/60:.1f} minutes)")
        log_print(f"📝 Chunks: {len(chunk_files)}")
        log_print(f"🎯 Original video: {source_duration:.1f}s → Audio: {total_duration:.1f}s")
        log_print(f"{'='*70}\n")
        
    except Exception as main_err:
        log_print(f"\n{'='*70}")
        log_print(f"✗ КРИТИЧЕСКАЯ ОШИБКА В MAIN():")
        log_print(f"  → Тип: {type(main_err).__name__}")
        log_print(f"  → Сообщение: {str(main_err)}")
        log_print(f"{'='*70}")
        import traceback
        log_print(f"\n  → Traceback:")
        for line in traceback.format_exc().split('\n'):
            log_print(f"    {line}")
        log_print(f"{'='*70}\n")
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        try:
            print("\n✗ Прервано пользователем", flush=True)
        except UnicodeEncodeError:
            print("\nInterrupted by user", flush=True)
        sys.exit(130)
    except Exception as e:
        try:
            print(f"\n✗ КРИТИЧЕСКАЯ ОШИБКА: {type(e).__name__}: {e}", flush=True)
        except UnicodeEncodeError:
            print(f"\nCRITICAL ERROR: {type(e).__name__}: {e}", flush=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)
