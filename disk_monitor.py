#!/usr/bin/env python3
"""
DISK MONITOR - Защита от переполнения диска (read-only режим)

Запускается как фоновый процесс и мониторит:
1. Свободное место на диске
2. Автоматическая очистка при достижении порога
3. Email/Telegram уведомления
4. Предотвращение I/O ошибок

УСТАНОВКА:
1. Скопировать в ~/video-uniqualizer/
2. chmod +x disk_monitor.py
3. Добавить в crontab: */5 * * * * /path/to/disk_monitor.py
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path
from datetime import datetime, timedelta
import json

# ============ НАСТРОЙКИ ============

# Пороги срабатывания (в процентах)
CRITICAL_THRESHOLD = 95  # Критично: удалить ВСЁ старое немедленно
WARNING_THRESHOLD = 85   # Предупреждение: удалить старые файлы
SAFE_THRESHOLD = 70      # Безопасный уровень

# Директория проекта
PROJECT_DIR = Path.home() / "video-uniqualizer"

# Папки для очистки (в порядке приоритета)
CLEANUP_TARGETS = [
    ("temp_youtube_input", 0),    # Временные, удалять сразу
    ("temp_audio", 0),             # Временные, удалять сразу
    ("bot_outputs/video_*.mp4", 3),  # Готовые видео старше 3 дней
    ("bot_outputs/log_*.txt", 7),    # Логи старше 7 дней
    ("bot_outputs/config_*.json", 30),  # Конфиги старше 30 дней
]

# Логирование
LOG_FILE = PROJECT_DIR / "disk_monitor.log"
MAX_LOG_SIZE = 10 * 1024 * 1024  # 10 MB

# Telegram уведомления (опционально)
TELEGRAM_ENABLED = os.getenv("DISK_MONITOR_TELEGRAM_ENABLED", "false").lower() == "true"
TELEGRAM_BOT_TOKEN = os.getenv("DISK_MONITOR_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("DISK_MONITOR_CHAT_ID", "")


# ============ ФУНКЦИИ ============

def get_disk_usage():
    """Получает использование диска в процентах."""
    total, used, free = shutil.disk_usage("/")
    percent = (used / total) * 100
    return {
        "total_gb": total / (1024**3),
        "used_gb": used / (1024**3),
        "free_gb": free / (1024**3),
        "percent": percent
    }


def log(message, level="INFO"):
    """Пишет в лог с ротацией."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"[{timestamp}] [{level}] {message}\n"
    
    # Ротация логов
    if LOG_FILE.exists() and LOG_FILE.stat().st_size > MAX_LOG_SIZE:
        LOG_FILE.rename(LOG_FILE.with_suffix('.log.old'))
    
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(log_line)
    
    # Также в stdout для cron
    print(log_line.strip())


def send_telegram_alert(message):
    """Отправляет уведомление в Telegram."""
    if not TELEGRAM_ENABLED or not TELEGRAM_BOT_TOKEN:
        return
    
    try:
        import requests
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        data = {"chat_id": TELEGRAM_CHAT_ID, "text": message}
        requests.post(url, data=data, timeout=10)
    except Exception as e:
        log(f"Telegram ошибка: {e}", "ERROR")


def cleanup_old_files(target, days_old):
    """Удаляет старые файлы."""
    deleted_count = 0
    freed_mb = 0
    
    try:
        if days_old == 0:
            # Удалить всё в папке
            pattern = PROJECT_DIR / target / "*"
        else:
            # Удалить файлы старше N дней
            pattern = PROJECT_DIR / target
        
        cutoff = datetime.now() - timedelta(days=days_old)
        
        for path in Path(PROJECT_DIR).glob(target):
            if not path.is_file():
                continue
            
            mtime = datetime.fromtimestamp(path.stat().st_mtime)
            if days_old == 0 or mtime < cutoff:
                size_mb = path.stat().st_size / (1024**2)
                path.unlink()
                deleted_count += 1
                freed_mb += size_mb
        
        if deleted_count > 0:
            log(f"Удалено {deleted_count} файлов ({freed_mb:.2f} MB) из {target}", "INFO")
    
    except Exception as e:
        log(f"Ошибка очистки {target}: {e}", "ERROR")
    
    return freed_mb


def emergency_cleanup():
    """Экстренная очистка при критическом уровне."""
    log("🚨 ЭКСТРЕННАЯ ОЧИСТКА! Диск заполнен!", "CRITICAL")
    
    total_freed = 0
    
    # Очистка в порядке приоритета
    for target, days in CLEANUP_TARGETS:
        freed = cleanup_old_files(target, days)
        total_freed += freed
    
    # Если всё еще критично - удаляем старые сцены
    usage = get_disk_usage()
    if usage["percent"] > CRITICAL_THRESHOLD:
        log("⚠️  Критично! Удаляем старые сцены...", "WARNING")
        
        # Удалить сцены старше 60 дней
        scenes_freed = cleanup_old_files("out_scenes/*.mp4", 60)
        total_freed += scenes_freed
    
    log(f"✓ Освобождено: {total_freed:.2f} MB", "INFO")
    
    # Уведомление
    if TELEGRAM_ENABLED:
        send_telegram_alert(
            f"🚨 Экстренная очистка диска!\n"
            f"Освобождено: {total_freed:.2f} MB\n"
            f"Текущее: {usage['percent']:.1f}%"
        )
    
    return total_freed


def normal_cleanup():
    """Обычная очистка при предупреждении."""
    log("⚠️  Превышен порог предупреждения. Очистка...", "WARNING")
    
    total_freed = 0
    
    # Очистка только временных и старых файлов
    for target, days in CLEANUP_TARGETS[:5]:  # Без сцен
        freed = cleanup_old_files(target, days)
        total_freed += freed
    
    log(f"✓ Освобождено: {total_freed:.2f} MB", "INFO")
    return total_freed


def check_disk():
    """Главная проверка диска."""
    usage = get_disk_usage()
    
    log(
        f"Диск: {usage['used_gb']:.1f}/{usage['total_gb']:.1f} GB "
        f"({usage['percent']:.1f}% использовано, "
        f"{usage['free_gb']:.1f} GB свободно)"
    )
    
    # Критический уровень
    if usage["percent"] >= CRITICAL_THRESHOLD:
        emergency_cleanup()
        
        # Проверка после очистки
        usage_after = get_disk_usage()
        if usage_after["percent"] >= CRITICAL_THRESHOLD:
            msg = f"🚨 КРИТИЧНО! Диск заполнен на {usage_after['percent']:.1f}%!\nОчистка не помогла!"
            log(msg, "CRITICAL")
            if TELEGRAM_ENABLED:
                send_telegram_alert(msg)
    
    # Уровень предупреждения
    elif usage["percent"] >= WARNING_THRESHOLD:
        normal_cleanup()
    
    # Всё в порядке
    else:
        log(f"✓ Диск в норме ({usage['percent']:.1f}%)", "INFO")


def main():
    """Главная функция."""
    try:
        log("=" * 60)
        log("DISK MONITOR: Проверка диска")
        log("=" * 60)
        
        check_disk()
        
        log("=" * 60)
        log("DISK MONITOR: Завершено")
        log("=" * 60)
    
    except Exception as e:
        log(f"Критическая ошибка: {e}", "ERROR")
        sys.exit(1)


if __name__ == "__main__":
    main()
