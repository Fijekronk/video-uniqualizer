"""
Telegram Bot для генерации уникальных видео.
v1.0 - Базовая версия с настройками через кнопки.
v1.1 - Добавлена загрузка своего GIF персонажа.
v1.2 - Кнопка остановки генерации.
v1.3 - Иерархическое меню настроек.
v1.4 - ZIP-архивация для больших видео (50MB-2GB).
v1.5 - Сохранение настроек в файл (persistence).
v1.6 - Graceful shutdown (убивает subprocess при остановке бота).
v1.7 - Pyrogram для отправки больших файлов (до 2 ГБ).
v1.8 - Fill base mode + English interface.
v1.9 - .env file support for configuration.
"""

import asyncio
import json
import os
import subprocess
import re
import zipfile
import signal
import sys
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton  # v3.2: Постоянная клавиатура
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
# v1.7: Pyrogram для больших файлов
from pyrogram import Client as PyroClient

# v1.9: Загружаем переменные окружения из .env файла
load_dotenv()

# ============ КОНФИГУРАЦИЯ ============
# v1.9: Загрузка из .env файла или переменных окружения
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_ID = os.getenv("TELEGRAM_API_ID")
API_HASH = os.getenv("TELEGRAM_API_HASH")

# Local Telegram Bot API Server (docker: aiogram/telegram-bot-api)
USE_LOCAL_API = os.getenv("USE_LOCAL_API", "false").lower() == "true"
LOCAL_API_SERVER = os.getenv("LOCAL_API_SERVER", "http://localhost:8081")
# Маппинг путей Docker -> хост (путь внутри контейнера -> локальный путь)
LOCAL_API_FILES_DOCKER = os.getenv("LOCAL_API_FILES_DOCKER", "/var/lib/telegram-bot-api")
LOCAL_API_FILES_HOST = os.getenv("LOCAL_API_FILES_HOST", "C:/telegram-bot-api")

# ============ ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ============
def get_debug_log_path():
    """Получить путь к debug.log файлу (кроссплатформенный)."""
    project_dir = os.path.dirname(os.path.abspath(__file__))
    cursor_dir = os.path.join(project_dir, ".cursor")
    os.makedirs(cursor_dir, exist_ok=True)
    return os.path.join(cursor_dir, "debug.log")

def safe_input(prompt: str = ""):
    """Безопасный input() - работает только в интерактивном режиме."""
    if sys.stdin.isatty():
        return input(prompt)
    else:
        print(f"[NON-INTERACTIVE] Skipping input: {prompt}")
        return None

# Проверка обязательных переменных
if not BOT_TOKEN:
    print("\n[ERROR] TELEGRAM_BOT_TOKEN not found!")
    print("Create .env file with TELEGRAM_BOT_TOKEN=your_token")
    print("Or set environment variable TELEGRAM_BOT_TOKEN")
    safe_input("\nPress Enter to exit...")
    sys.exit(1)

if not API_ID or not API_HASH:
    print("\n[WARNING] TELEGRAM_API_ID or TELEGRAM_API_HASH not found!")
    print("Pyrogram features (large file upload) may not work.")
    print("Create .env file with:")
    print("  TELEGRAM_API_ID=your_api_id")
    print("  TELEGRAM_API_HASH=your_api_hash")
    print("\nYou can get them from https://my.telegram.org/apps")
    print("\nContinuing without Pyrogram support...\n")

# Преобразуем API_ID в int если задан
if API_ID:
    try:
        API_ID = int(API_ID)
    except (ValueError, TypeError):
        print("[ERROR] TELEGRAM_API_ID must be a number!")
        safe_input("\nPress Enter to exit...")
        sys.exit(1)
CONFIG_FILE = "video_config.json"
OUTPUT_DIR = "bot_outputs"
CHARACTERS_DIR = "characters"  # v1.1: Папка для персонажей
USER_SETTINGS_FILE = "user_settings.json"  # v1.5: Файл настроек пользователей

# Создаём папки с обработкой ошибок
try:
    Path(OUTPUT_DIR).mkdir(exist_ok=True)
    Path(CHARACTERS_DIR).mkdir(exist_ok=True)
except PermissionError as e:
    print(f"[ERROR] Нет прав на создание директорий: {e}")
    sys.exit(1)
except Exception as e:
    print(f"[ERROR] Ошибка при создании директорий: {e}")
    sys.exit(1)


AVAILABLE_LANGUAGES = {
    "ru": "🇷🇺 Русский",
    "en": "🇬🇧 English",
    "es": "🇪🇸 Español",
    "fr": "🇫🇷 Français",
    "de": "🇩🇪 Deutsch",
    "it": "🇮🇹 Italiano",
    "pt": "🇵🇹 Português",
    "pl": "🇵🇱 Polski",
    "tr": "🇹🇷 Türkçe",
    "nl": "🇳🇱 Nederlands",
    "sv": "🇸🇪 Svenska",
    "cs": "🇨🇿 Čeština",
    "ar": "🇸🇦 العربية",
    "zh": "🇨🇳 中文",
    "ja": "🇯🇵 日本語",
    "ko": "🇰🇷 한국어",
    "hi": "🇮🇳 हिन्दी",
    "uk": "🇺🇦 Українська",
}

# Популярные голоса (список самых используемых)
POPULAR_VOICES = {
    # Русские голоса
    "ru_male_1": {"id": "pNInz6obpgDQGcFmaJgB", "name": "Адам (RU Male)", "lang": "ru", "gender": "male"},
    "ru_female_1": {"id": "EXAVITQu4vr4xnSDxMaL", "name": "Белла (RU Female)", "lang": "ru", "gender": "female"},
    "ru_male_2": {"id": "VR6AewLTigWG4xSOukaG", "name": "Арнольд (RU Male)", "lang": "ru", "gender": "male"},
    
    # Английские голоса
    "en_male_1": {"id": "y1adqrqs4jNaANXsIZnD", "name": "Antoni (EN Male)", "lang": "en", "gender": "male"},
    "en_female_1": {"id": "21m00Tcm4TlvDq8ikWAM", "name": "Rachel (EN Female)", "lang": "en", "gender": "female"},
    "en_male_2": {"id": "29vD33N1CtxCmqQRPOHJ", "name": "Drew (EN Male)", "lang": "en", "gender": "male"},
    "en_female_2": {"id": "MF3mGyEYCl7XYWbV9V6O", "name": "Elli (EN Female)", "lang": "en", "gender": "female"},
    
    # Универсальные (multilingual)
    "multi_male_1": {"id": "N2lVS1w4EtoT3dr4eOWO", "name": "Callum (Multi)", "lang": "multi", "gender": "male"},
    "multi_female_1": {"id": "XrExE9yKIg1WjnnlVkGX", "name": "Matilda (Multi)", "lang": "multi", "gender": "female"},
}

# Все доступные голоса (расширенный список)
ALL_VOICES = {
    # Премиум голоса
    "adam": {"id": "pNInz6obpgDQGcFmaJgB", "name": "Adam", "lang": "en", "gender": "male", "premium": True},
    "antoni": {"id": "y1adqrqs4jNaANXsIZnD", "name": "Antoni", "lang": "en", "gender": "male", "premium": True},
    "arnold": {"id": "VR6AewLTigWG4xSOukaG", "name": "Arnold", "lang": "en", "gender": "male", "premium": True},
    "bella": {"id": "EXAVITQu4vr4xnSDxMaL", "name": "Bella", "lang": "en", "gender": "female", "premium": True},
    "callum": {"id": "N2lVS1w4EtoT3dr4eOWO", "name": "Callum", "lang": "en", "gender": "male", "premium": True},
    "charlie": {"id": "IKne3meq5aSn9XLyUdCD", "name": "Charlie", "lang": "en", "gender": "male", "premium": True},
    "charlotte": {"id": "XB0fDUnXU5powFXDhCwa", "name": "Charlotte", "lang": "en", "gender": "female", "premium": True},
    "clyde": {"id": "2EiwWnXFnvU5JabPnv8n", "name": "Clyde", "lang": "en", "gender": "male", "premium": True},
    "daniel": {"id": "onwK4e9ZLuTAKqWW03F9", "name": "Daniel", "lang": "en", "gender": "male", "premium": True},
    "dave": {"id": "CYw3kZ02Hs0563khs1Fj", "name": "Dave", "lang": "en", "gender": "male", "premium": True},
    "dorothy": {"id": "ThT5KcBeYPX3keUQqHPh", "name": "Dorothy", "lang": "en", "gender": "female", "premium": True},
    "drew": {"id": "29vD33N1CtxCmqQRPOHJ", "name": "Drew", "lang": "en", "gender": "male", "premium": True},
    "elli": {"id": "MF3mGyEYCl7XYWbV9V6O", "name": "Elli", "lang": "en", "gender": "female", "premium": True},
    "emily": {"id": "LcfcDJNUP1GQjkzn1xUU", "name": "Emily", "lang": "en", "gender": "female", "premium": True},
    "ethan": {"id": "g5CIjZEefAph4nQFvHAz", "name": "Ethan", "lang": "en", "gender": "male", "premium": True},
    "finn": {"id": "D38z5RcWu1voky8WS1ja", "name": "Finn", "lang": "en", "gender": "male", "premium": True},
    "freya": {"id": "jsCqWAovK2LkecY7zXl4", "name": "Freya", "lang": "en", "gender": "female", "premium": True},
    "george": {"id": "JBFqnCBsd6RMkjVDRZzb", "name": "George", "lang": "en", "gender": "male", "premium": True},
    "gigi": {"id": "jBpfuIE2acCO8z3wKNLl", "name": "Gigi", "lang": "en", "gender": "female", "premium": True},
    "giovanni": {"id": "zcAOhNBS3c14rBihAFp1", "name": "Giovanni", "lang": "it", "gender": "male", "premium": True},
    "glinda": {"id": "z9fAnlkpzviPz146aGWa", "name": "Glinda", "lang": "en", "gender": "female", "premium": True},
    "grace": {"id": "oWAxZDx7w5VEj9dCyTzz", "name": "Grace", "lang": "en", "gender": "female", "premium": True},
    "harry": {"id": "SOYHLrjzK2X1ezoPC6cr", "name": "Harry", "lang": "en", "gender": "male", "premium": True},
    "james": {"id": "ZQe5CZNOzWyzPSCn5a3c", "name": "James", "lang": "en", "gender": "male", "premium": True},
    "jeremy": {"id": "bVMeCyTHy58xNoL34h3p", "name": "Jeremy", "lang": "en", "gender": "male", "premium": True},
    "jessie": {"id": "t0jbNlBVZ17f02VDIeMI", "name": "Jessie", "lang": "en", "gender": "male", "premium": True},
    "joseph": {"id": "Zlb1dXrM653N07WRdFW3", "name": "Joseph", "lang": "en", "gender": "male", "premium": True},
    "josh": {"id": "TxGEqnHWrfWFTfGW9XjX", "name": "Josh", "lang": "en", "gender": "male", "premium": True},
    "liam": {"id": "TX3LPaxmHKxFdv7VOQHJ", "name": "Liam", "lang": "en", "gender": "male", "premium": True},
    "lily": {"id": "pFZP5JQG7iQjIQuC4Bku", "name": "Lily", "lang": "en", "gender": "female", "premium": True},
    "matilda": {"id": "XrExE9yKIg1WjnnlVkGX", "name": "Matilda", "lang": "en", "gender": "female", "premium": True},
    "michael": {"id": "flq6f7yk4E4fJM5XTYuZ", "name": "Michael", "lang": "en", "gender": "male", "premium": True},
    "mimi": {"id": "zrHiDhphv9ZnVXBqCLjz", "name": "Mimi", "lang": "en", "gender": "female", "premium": True},
    "nicole": {"id": "piTKgcLEGmPE4e6mEKli", "name": "Nicole", "lang": "en", "gender": "female", "premium": True},
    "paul": {"id": "5Q0t7uMcjvnagumLfvZi", "name": "Paul", "lang": "en", "gender": "male", "premium": True},
    "rachel": {"id": "21m00Tcm4TlvDq8ikWAM", "name": "Rachel", "lang": "en", "gender": "female", "premium": True},
    "roger": {"id": "CwhRBWXzGAHq8TQ4Fs17", "name": "Roger", "lang": "en", "gender": "male", "premium": True},
    "sam": {"id": "yoZ06aMxZJJ28mfd3POQ", "name": "Sam", "lang": "en", "gender": "male", "premium": True},
    "serena": {"id": "pMsXgVXv3BLzUgSXRplE", "name": "Serena", "lang": "en", "gender": "female", "premium": True},
    "thomas": {"id": "GBv7mTt0atIp3Br8iCZE", "name": "Thomas", "lang": "en", "gender": "male", "premium": True},
    "will": {"id": "bIHbv24MWmeRgasZH58o", "name": "Will", "lang": "en", "gender": "male", "premium": True},
}

# ============ ПОМОЩНИКИ ============

def get_python_executable():
    """
    Определяет правильный путь к Python интерпретатору.
    Приоритет: venv/bin/python3 -> venv/Scripts/python.exe -> sys.executable
    """
    project_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Пробуем venv/bin/python3 (Linux/Mac)
    venv_python3 = os.path.join(project_dir, "venv", "bin", "python3")
    if os.path.exists(venv_python3) and os.access(venv_python3, os.X_OK):
        return venv_python3
    
    # Пробуем venv/Scripts/python.exe (Windows)
    venv_python_exe = os.path.join(project_dir, "venv", "Scripts", "python.exe")
    if os.path.exists(venv_python_exe):
        return venv_python_exe
    
    # Пробуем venv/bin/python (Linux без версии)
    venv_python = os.path.join(project_dir, "venv", "bin", "python")
    if os.path.exists(venv_python) and os.access(venv_python, os.X_OK):
        return venv_python
    
    # Fallback: используем текущий интерпретатор
    print(f"[WARNING] venv Python not found, using sys.executable: {sys.executable}")
    return sys.executable

# ============ ГЛОБАЛЬНЫЕ ПЕРЕМЕННЫЕ ============
if USE_LOCAL_API:
    from aiogram.client.telegram import SimpleFilesPathWrapper
    local_server = TelegramAPIServer.from_base(
        LOCAL_API_SERVER,
        is_local=True,
        wrap_local_file=SimpleFilesPathWrapper(
            server_path=Path(LOCAL_API_FILES_DOCKER),
            local_path=Path(LOCAL_API_FILES_HOST),
        ),
    )
    bot = Bot(token=BOT_TOKEN, session=AiohttpSession(api=local_server))
    print(f"[BOT] Using Local Bot API: {LOCAL_API_SERVER} (is_local=True)")
    print(f"[BOT] File path mapping: {LOCAL_API_FILES_DOCKER} -> {LOCAL_API_FILES_HOST}")
else:
    bot = Bot(token=BOT_TOKEN)
    print("[BOT] Using official Telegram Bot API")
dp = Dispatcher()
# Инициализация менеджера категорий


# Настройки пользователей (загружаются из файла)
user_settings = {}

# v1.1: Состояние ожидания GIF от пользователя
waiting_for_gif = {}  # user_id -> True/False

# v4.0: Состояние ожидания имени категории
waiting_for_category_name = {}  # user_id -> True/False

# v1.8: Fill base mode
user_mode = {}  # user_id -> "main_menu" | "uniqualize" | "fill_base"
fill_base_queue = asyncio.Queue()  # Очередь для нарезки видео
is_processing_base = False
current_base_process = None  # Текущий процесс нарезки для остановки
current_base_user = None  # ID пользователя текущей нарезки


# ============ v1.5: PERSISTENCE НАСТРОЕК ============

def load_all_settings():
    """Загрузить все настройки из файла."""
    global user_settings
    if os.path.exists(USER_SETTINGS_FILE):
        try:
            with open(USER_SETTINGS_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # Конвертируем ключи обратно в int (JSON сохраняет как строки)
                user_settings = {int(k): v for k, v in data.items()}
                print(f"[BOT] Загружены настройки для {len(user_settings)} пользователей")
        except Exception as e:
            print(f"[BOT] Ошибка загрузки настроек: {e}")
            user_settings = {}
    else:
        user_settings = {}


def save_all_settings():
    """Сохранить все настройки в файл."""
    try:
        with open(USER_SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(user_settings, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[BOT] Ошибка сохранения настроек: {e}")


# Загружаем настройки при старте модуля
load_all_settings()

# Очередь генерации (v2.0: полноценная очередь вместо отклонения запросов)
generation_queue = asyncio.Queue()
is_generating = False
current_process = None  # v1.2: Текущий процесс генерации для остановки
current_generation_user = None  # v1.2: ID пользователя текущей генерации
MAX_CONCURRENT_GENERATIONS = 2  # v2.0: Количество параллельных генераций (увеличить при наличии ресурсов)


def get_default_settings():
    """Настройки по умолчанию."""
    return {
        "max_scene_duration": 15,
        "category": "default",  # v4.0: Категория видео
        "character_enabled": True,
        "character_interval": 6,
        "character_duration": 4,  # v1.1: Длительность появления
        "custom_character_path": None,  # v1.1: Путь к кастомному GIF
        "meme_sounds_enabled": True,
        "meme_sounds_frequency": "medium",  # v3.2: low/medium/high
        "music_enabled": True,
        "music_volume": 0.12,
        # НОВОЕ: Настройки голоса
        "voice_language": "ru",  # Язык озвучки
        "voice_id": "pNInz6obpgDQGcFmaJgB",  # ID голоса (по умолчанию Adam)
        "voice_name": "Adam (RU Male)",
        # НОВОЕ: Настройки субтитров
        "subtitles_enabled": True  # Включить/выключить субтитры
    }


def get_user_settings(user_id: int) -> dict:
    """Получить настройки пользователя."""
    if user_id not in user_settings:
        user_settings[user_id] = get_default_settings()
        save_all_settings()  # v1.5: Сохраняем при создании
    return user_settings[user_id]

def get_voice_settings_keyboard(settings: dict):
    """Клавиатура настройки голоса (2-й уровень)."""
    current_lang = settings.get("voice_language", "ru")
    current_voice = settings.get("voice_name", "Adam")
    
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🌍 Language: {AVAILABLE_LANGUAGES.get(current_lang, current_lang)} →",
                            callback_data="voice_lang")],
        [InlineKeyboardButton(text=f"🎤 Voice: {current_voice} →",
                            callback_data="voice_select")],
        [InlineKeyboardButton(text="« Back to Settings", callback_data="settings")]
    ])


def get_language_keyboard(settings: dict):
    """Клавиатура выбора языка."""
    current_lang = settings.get("voice_language", "ru")
    
    buttons = []
    
    # Популярные языки первыми
    popular = [("ru", "🇷🇺 Русский"), ("en", "🇬🇧 English"), ("es", "🇪🇸 Español"), 
               ("fr", "🇫🇷 Français"), ("de", "🇩🇪 Deutsch")]
    
    for lang_code, lang_name in popular:
        check = " ✓" if current_lang == lang_code else ""
        buttons.append([
            InlineKeyboardButton(
                text=f"{lang_name}{check}",
                callback_data=f"setlang_{lang_code}"
            )
        ])
    
    # Остальные языки
    buttons.append([InlineKeyboardButton(text="📋 More languages →", callback_data="voice_lang_more")])
    buttons.append([InlineKeyboardButton(text="« Back", callback_data="menu_voice")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_more_languages_keyboard(settings: dict):
    """Расширенный список языков."""
    current_lang = settings.get("voice_language", "ru")
    
    buttons = []
    
    # Все остальные языки
    other_langs = [
        ("it", "🇮🇹 Italiano"), ("pt", "🇵🇹 Português"), ("pl", "🇵🇱 Polski"),
        ("tr", "🇹🇷 Türkçe"), ("nl", "🇳🇱 Nederlands"), ("sv", "🇸🇪 Svenska"),
        ("cs", "🇨🇿 Čeština"), ("ar", "🇸🇦 العربية"), ("zh", "🇨🇳 中文"),
        ("ja", "🇯🇵 日本語"), ("ko", "🇰🇷 한국어"), ("hi", "🇮🇳 हिन्दी"),
        ("uk", "🇺🇦 Українська")
    ]
    
    for lang_code, lang_name in other_langs:
        check = " ✓" if current_lang == lang_code else ""
        buttons.append([
            InlineKeyboardButton(
                text=f"{lang_name}{check}",
                callback_data=f"setlang_{lang_code}"
            )
        ])
    
    buttons.append([InlineKeyboardButton(text="« Back", callback_data="voice_lang")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_voice_select_keyboard(settings: dict):
    """Клавиатура выбора голоса."""
    current_voice_id = settings.get("voice_id", "pNInz6obpgDQGcFmaJgB")
    current_lang = settings.get("voice_language", "ru")
    
    buttons = []
    
    # Фильтруем голоса по выбранному языку
    filtered_voices = {}
    for key, voice in POPULAR_VOICES.items():
        if voice["lang"] == current_lang or voice["lang"] == "multi":
            filtered_voices[key] = voice
    
    # Если нет голосов для языка, показываем универсальные
    if not filtered_voices:
        for key, voice in POPULAR_VOICES.items():
            if voice["lang"] == "multi" or voice["lang"] == "en":
                filtered_voices[key] = voice
    
    # Создаем кнопки
    for key, voice in filtered_voices.items():
        check = " ✓" if voice["id"] == current_voice_id else ""
        gender_emoji = "♂️" if voice["gender"] == "male" else "♀️"
        
        buttons.append([
            InlineKeyboardButton(
                text=f"{gender_emoji} {voice['name']}{check}",
                callback_data=f"setvoice_{key}"
            )
        ])
    
    buttons.append([InlineKeyboardButton(text="📋 All voices →", callback_data="voice_select_all")])
    buttons.append([InlineKeyboardButton(text="« Back", callback_data="menu_voice")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_all_voices_keyboard(settings: dict, page: int = 0):
    """Все доступные голоса (с пагинацией)."""
    current_voice_id = settings.get("voice_id")
    
    buttons = []
    voices_list = list(ALL_VOICES.items())
    
    # Пагинация (по 10 на страницу)
    per_page = 10
    start = page * per_page
    end = start + per_page
    page_voices = voices_list[start:end]
    
    for key, voice in page_voices:
        check = " ✓" if voice["id"] == current_voice_id else ""
        gender_emoji = "♂️" if voice["gender"] == "male" else "♀️"
        premium = "⭐" if voice.get("premium") else ""
        
        buttons.append([
            InlineKeyboardButton(
                text=f"{gender_emoji} {voice['name']}{check} {premium}",
                callback_data=f"setvoice_{key}"
            )
        ])
    
    # Навигация
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text="« Prev", callback_data=f"voicepage_{page-1}"))
    if end < len(voices_list):
        nav_buttons.append(InlineKeyboardButton(text="Next »", callback_data=f"voicepage_{page+1}"))
    
    if nav_buttons:
        buttons.append(nav_buttons)
    
    buttons.append([InlineKeyboardButton(text="« Back", callback_data="voice_select")])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def update_user_setting(user_id: int, key: str, value):
    """Обновить настройку пользователя и сохранить."""
    settings = get_user_settings(user_id)
    settings[key] = value
    save_all_settings()


def save_config_for_generation(settings: dict, config_path: str):
    """Сохранить конфиг для генерации."""
    # #region agent log
    log_path = get_debug_log_path()
    import time
    import json as json_module
    try:
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "bot.py:194", "message": "save_config_for_generation ENTRY", "data": {"config_path": config_path, "config_path_type": type(config_path).__name__}, "timestamp": int(time.time() * 1000)}) + "\n")
    except: pass
    # #endregion
    
    # FIX: Нормализация пути для Linux (замена Windows разделителей \ на /)
    config_path_normalized = config_path.replace("\\", "/") if config_path else ""
    config_dir = os.path.dirname(config_path_normalized) if config_path_normalized else ""
    
    # #region agent log
    try:
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "bot.py:220", "message": "PATH NORMALIZED", "data": {"original_path": config_path, "normalized_path": config_path_normalized, "config_dir": config_dir}, "timestamp": int(time.time() * 1000)}) + "\n")
    except: pass
    # #endregion
    
    # #region agent log
    # Check if directory exists
    dir_exists = os.path.exists(config_dir) if config_dir else False
    dir_writable = os.access(config_dir, os.W_OK) if config_dir and dir_exists else False
    try:
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "C", "location": "bot.py:228", "message": "DIRECTORY CHECK", "data": {"config_dir": config_dir, "dir_exists": dir_exists, "dir_writable": dir_writable}, "timestamp": int(time.time() * 1000)}) + "\n")
    except: pass
    # #endregion
    
    # Ensure directory exists
    if config_dir and not os.path.exists(config_dir):
        os.makedirs(config_dir, exist_ok=True)
        # #region agent log
        try:
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "C", "location": "bot.py:237", "message": "DIRECTORY CREATED", "data": {"config_dir": config_dir}, "timestamp": int(time.time() * 1000)}) + "\n")
        except: pass
        # #endregion
    
    config = {
        "scene": {
            "max_duration": settings["max_scene_duration"],
            "min_duration": 1.5
        },
        "character": {
            "enabled": settings["character_enabled"],
            "interval": settings["character_interval"],
            "duration": settings.get("character_duration", 4),  # v1.1
            "size": 450,
            "custom_path": settings.get("custom_character_path")  # v1.1: Путь к кастомному GIF
        },
        "meme_sounds": {
            "enabled": settings["meme_sounds_enabled"],
            "frequency": settings.get("meme_sounds_frequency", "medium"),  # v3.2
            "volume": 1.5
        },
        "category": settings.get("category", "default"),  # v4.0: Категория видео
        "music": {
            "enabled": settings["music_enabled"],
            "volume": settings["music_volume"]
        },
        # ИСПРАВЛЕНИЕ: Добавляем настройки голоса и языка
        "voice_language": settings.get("voice_language", "ru"),
        "voice_id": settings.get("voice_id", "pNInz6obpgDQGcFmaJgB"),
        "voice_model": "eleven_multilingual_v2",
        "style": settings.get("style", "High-energy Gaming YouTuber"),
        # v2.0: ElevenLabs API key для audio generation
        "elevenlabs_api_key": os.getenv("ELEVENLABS_API_KEY", ""),
        # НОВОЕ: Настройки субтитров
        "subtitles_enabled": settings.get("subtitles_enabled", True)
    }
    
    # #region agent log
    # Check disk space
    import shutil
    try:
        disk_usage = shutil.disk_usage(config_dir if config_dir else ".")
        free_gb = disk_usage.free / (1024**3)
        total_gb = disk_usage.total / (1024**3)
        try:
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "D", "location": "bot.py:260", "message": "DISK SPACE CHECK", "data": {"free_gb": round(free_gb, 2), "total_gb": round(total_gb, 2), "free_percent": round((free_gb/total_gb)*100, 2)}, "timestamp": int(time.time() * 1000)}) + "\n")
        except: pass
    except Exception as disk_err:
        try:
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "D", "location": "bot.py:265", "message": "DISK SPACE CHECK FAILED", "data": {"error": str(disk_err)}, "timestamp": int(time.time() * 1000)}) + "\n")
        except: pass
    # #endregion
    
    # #region agent log
    try:
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "bot.py:269", "message": "BEFORE FILE WRITE", "data": {"config_path_normalized": config_path_normalized, "file_exists_before": os.path.exists(config_path_normalized) if config_path_normalized else False}, "timestamp": int(time.time() * 1000)}) + "\n")
    except: pass
    # #endregion
    
    try:
        with open(config_path_normalized, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
            f.flush()  # Force write to disk
            os.fsync(f.fileno())  # Ensure data is written to disk
        # #region agent log
        try:
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "bot.py:277", "message": "FILE WRITE SUCCESS", "data": {"config_path_normalized": config_path_normalized, "file_exists_after": os.path.exists(config_path_normalized), "file_size": os.path.getsize(config_path_normalized) if os.path.exists(config_path_normalized) else 0}, "timestamp": int(time.time() * 1000)}) + "\n")
        except: pass
        # #endregion
    except Exception as write_err:
        # #region agent log
        try:
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "E", "location": "bot.py:282", "message": "FILE WRITE FAILED", "data": {"config_path_normalized": config_path_normalized, "error": str(write_err), "error_type": type(write_err).__name__, "errno": getattr(write_err, 'errno', None)}, "timestamp": int(time.time() * 1000)}) + "\n")
        except: pass
        # #endregion
        raise


# ============ КЛАВИАТУРЫ v1.3 (иерархическое меню) ============

# v3.2: Постоянная клавиатура внизу чата
def get_persistent_keyboard():
    """Постоянная клавиатура с кнопкой Старт."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🚀 Start")]],
        resize_keyboard=True,
        is_persistent=True
    )


def get_mode_selection_keyboard():
    """v2.0: Главное меню выбора режима."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎬 Uniqualize Video", callback_data="mode_uniqualize")],
        [InlineKeyboardButton(text="🎵 Uniqualize Audio", callback_data="mode_audio")],  # v2.0: Новый режим
        [InlineKeyboardButton(text="📦 Fill Video Base", callback_data="mode_fill_base")],
        [InlineKeyboardButton(text="ℹ️ Help", callback_data="help")]
    ])


def get_main_keyboard():
    """Клавиатура режима уникализации."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚙️ Settings", callback_data="settings")],
        [InlineKeyboardButton(text="« Back to Menu", callback_data="back_mode_menu")]
    ])


def get_fill_base_keyboard(user_id: int):
    """v1.8: Клавиатура режима заливки базы."""
    # v4.0: Показываем текущую категорию
    settings = get_user_settings(user_id)
    category = settings.get("category", "default")
    
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"📁 Category: {category}", callback_data="menu_category")],
        [InlineKeyboardButton(text="« Back to Menu", callback_data="back_mode_menu")]
    ])


def get_settings_keyboard(settings: dict):
    """Клавиатура настроек (1-й уровень)."""
    char_status = "✅" if settings["character_enabled"] else "❌"
    sound_status = "✅" if settings["meme_sounds_enabled"] else "❌"
    music_status = "✅" if settings["music_enabled"] else "❌"
    music_vol = int(settings["music_volume"] * 100)
    
    # НОВОЕ: Статус субтитров
    subtitles_status = "✅" if settings.get("subtitles_enabled", True) else "❌"

    # v3.2: Частота мемов
    freq = settings.get("meme_sounds_frequency", "medium")
    freq_labels = {"low": "🔉 Rare", "medium": "🔊 Normal", "high": "📢 Often"}
    freq_label = freq_labels.get(freq, "🔊 Normal")

    voice_name = settings.get("voice_name", "Adam")
    voice_lang = AVAILABLE_LANGUAGES.get(settings.get("voice_language", "ru"), "🇷🇺 Русский")

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"📹 Scenes: max {settings['max_scene_duration']}s →", callback_data="menu_scene")],
        [InlineKeyboardButton(text=f"📁 Category: {settings.get('category', 'default')} →", callback_data="menu_category")],
        [InlineKeyboardButton(text=f"🦍 Character: {char_status} →", callback_data="menu_character")],
        [InlineKeyboardButton(text=f"🔊 Sounds: {sound_status}", callback_data="toggle_sounds"),
         InlineKeyboardButton(text=f"Freq: {freq_label}", callback_data="cycle_sound_freq")],
        [InlineKeyboardButton(text=f"🎵 Music: {music_status} ({music_vol}%) →", callback_data="menu_music")],
        [InlineKeyboardButton(text=f"🎤 Voice: {voice_name} ({voice_lang}) →", callback_data="menu_voice")],
        [InlineKeyboardButton(text=f"📝 Subtitles: {subtitles_status}", callback_data="toggle_subtitles")],
        [InlineKeyboardButton(text="« Back", callback_data="back_main")]
    ])


def get_scene_keyboard(settings: dict):
    """Клавиатура настройки сцен (2-й уровень)."""
    current = settings["max_scene_duration"]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"📹 Max scene length: {current}s", callback_data="label")],
        [
            InlineKeyboardButton(text="3s" + (" ✓" if current == 3 else ""), callback_data="scene_3"),
            InlineKeyboardButton(text="6s" + (" ✓" if current == 6 else ""), callback_data="scene_6"),
            InlineKeyboardButton(text="10s" + (" ✓" if current == 10 else ""), callback_data="scene_10"),
        ],
        [
            InlineKeyboardButton(text="12s" + (" ✓" if current == 12 else ""), callback_data="scene_12"),
            InlineKeyboardButton(text="15s" + (" ✓" if current == 15 else ""), callback_data="scene_15"),
        ],
        [InlineKeyboardButton(text="« Back to Settings", callback_data="settings")]
    ])


def get_character_keyboard(settings: dict):
    """Клавиатура персонажа (2-й уровень)."""
    char_status = "✅" if settings["character_enabled"] else "❌"
    custom_char = settings.get("custom_character_path")
    char_type = "custom GIF" if custom_char else "gorilla"
    char_duration = settings.get("character_duration", 4)
    char_interval = settings["character_interval"]

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"On/Off: {char_status}", callback_data="toggle_character")],
        [InlineKeyboardButton(text=f"Type: {char_type}", callback_data="label")],
        [InlineKeyboardButton(text=f"⏱ Duration: {char_duration}s →", callback_data="menu_char_duration")],
        [InlineKeyboardButton(text=f"🔁 Frequency: {char_interval}s →", callback_data="menu_char_interval")],
        [
            InlineKeyboardButton(text="📤 Upload GIF", callback_data="upload_character"),
            InlineKeyboardButton(text="🔄 Reset", callback_data="reset_character"),
        ],
        [InlineKeyboardButton(text="« Back to Settings", callback_data="settings")]
    ])


def get_char_duration_keyboard(settings: dict):
    """Клавиатура длительности персонажа (3-й уровень)."""
    current = settings.get("character_duration", 4)
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"⏱ Appearance duration: {current}s", callback_data="label")],
        [
            InlineKeyboardButton(text="2s" + (" ✓" if current == 2 else ""), callback_data="char_dur_2"),
            InlineKeyboardButton(text="3s" + (" ✓" if current == 3 else ""), callback_data="char_dur_3"),
        ],
        [
            InlineKeyboardButton(text="4s" + (" ✓" if current == 4 else ""), callback_data="char_dur_4"),
            InlineKeyboardButton(text="5s" + (" ✓" if current == 5 else ""), callback_data="char_dur_5"),
        ],
        [InlineKeyboardButton(text="« Back to Character", callback_data="menu_character")]
    ])


def get_char_interval_keyboard(settings: dict):
    """Клавиатура частоты персонажа (3-й уровень)."""
    current = settings["character_interval"]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🔁 Frequency: every {current}s", callback_data="label")],
        [
            InlineKeyboardButton(text="4s" + (" ✓" if current == 4 else ""), callback_data="char_4"),
            InlineKeyboardButton(text="6s" + (" ✓" if current == 6 else ""), callback_data="char_6"),
        ],
        [
            InlineKeyboardButton(text="8s" + (" ✓" if current == 8 else ""), callback_data="char_8"),
            InlineKeyboardButton(text="10s" + (" ✓" if current == 10 else ""), callback_data="char_10"),
        ],
        [InlineKeyboardButton(text="« Back to Character", callback_data="menu_character")]
    ])


def get_music_keyboard(settings: dict):
    """Клавиатура музыки (2-й уровень)."""
    music_status = "✅" if settings["music_enabled"] else "❌"
    current_vol = int(settings["music_volume"] * 100)
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"On/Off: {music_status}", callback_data="toggle_music")],
        [InlineKeyboardButton(text=f"🔊 Volume: {current_vol}%", callback_data="label")],
        [
            InlineKeyboardButton(text="5%" + (" ✓" if current_vol == 5 else ""), callback_data="music_5"),
            InlineKeyboardButton(text="10%" + (" ✓" if current_vol == 10 else ""), callback_data="music_10"),
        ],
        [
            InlineKeyboardButton(text="15%" + (" ✓" if current_vol == 15 else ""), callback_data="music_15"),
            InlineKeyboardButton(text="20%" + (" ✓" if current_vol == 20 else ""), callback_data="music_20"),
        ],
        [InlineKeyboardButton(text="« Back to Settings", callback_data="settings")]
    ])


# ============ ХЭНДЛЕРЫ ============

@dp.message(Command("start"))
async def cmd_start(message: Message):
    """Обработка команды /start."""
    user_id = message.from_user.id
    get_user_settings(user_id)  # Инициализация настроек
    user_mode[user_id] = "main_menu"  # v1.8: Устанавливаем режим

    # v3.2: Показываем постоянную клавиатуру
    await message.answer(
        "🎬 <b>Unique Video Generator</b>\n\n"
        "Choose mode to get started:",
        parse_mode="HTML",
        reply_markup=get_persistent_keyboard()
    )
    # Отправляем инлайн-кнопки отдельно
    await message.answer(
        "Select action:",
        reply_markup=get_mode_selection_keyboard()
    )


@dp.message(F.text == "🚀 Start")
async def btn_start(message: Message):
    """v3.2: Обработка нажатия кнопки Старт."""
    user_id = message.from_user.id
    get_user_settings(user_id)
    user_mode[user_id] = "main_menu"  # v1.8

    await message.answer(
        "🎬 <b>Unique Video Generator</b>\n\n"
        "Select action:",
        parse_mode="HTML",
        reply_markup=get_mode_selection_keyboard()
    )


@dp.callback_query(F.data == "mode_uniqualize")
async def mode_uniqualize(callback: CallbackQuery):
    """v1.8: Переход в режим уникализации."""
    user_id = callback.from_user.id
    user_mode[user_id] = "uniqualize"
    
    await callback.message.edit_text(
        "🎬 <b>Uniqualize Video Mode</b>\n\n"
        "Send a YouTube URL to generate unique video.\n\n"
        "You can configure settings before generation:",
        parse_mode="HTML",
        reply_markup=get_main_keyboard()
    )
    await callback.answer()


@dp.callback_query(F.data == "mode_audio")
async def mode_audio(callback: CallbackQuery):
    """v2.0: Переход в режим генерации только аудио."""
    user_id = callback.from_user.id
    user_mode[user_id] = "audio"
    
    await callback.message.edit_text(
        "🎵 <b>Uniqualize Audio Mode</b>\n\n"
        "Send a YouTube URL to generate unique audio track.\n\n"
        "📝 This mode will:\n"
        "1. Transcribe the video (Whisper)\n"
        "2. Rewrite the script (Gemini)\n"
        "3. Generate audio only (ElevenLabs)\n\n"
        "You can configure language and voice before generation:",
        parse_mode="HTML",
        reply_markup=get_main_keyboard()
    )
    await callback.answer()


@dp.callback_query(F.data == "mode_fill_base")
async def mode_fill_base(callback: CallbackQuery):
    """v1.8: Переход в режим заливки базы."""
    user_id = callback.from_user.id
    user_mode[user_id] = "fill_base"
    
    await callback.message.edit_text(
        "📦 <b>Fill Video Base Mode</b>\n\n"
        "Send YouTube URLs or video files to add to the base.\n"
        "Videos will be cut into scenes (3-15s) and added to the database.\n\n"
        "📝 You can send multiple links/videos - they will be queued.\n"
        "📎 Supported: YouTube URLs, video files (MP4, MKV, WebM)\n"
        "⏳ Processing takes ~2-5 minutes per 10-minute video.",
        parse_mode="HTML",
        reply_markup=get_fill_base_keyboard(user_id)
    )
    await callback.answer("📦 Fill Base mode activated")


@dp.callback_query(F.data == "back_mode_menu")
async def back_to_mode_menu(callback: CallbackQuery):
    """v1.8: Вернуться в меню выбора режима."""
    user_id = callback.from_user.id
    user_mode[user_id] = "main_menu"
    
    await callback.message.edit_text(
        "🎬 <b>Unique Video Generator</b>\n\n"
        "Choose mode to get started:",
        parse_mode="HTML",
        reply_markup=get_mode_selection_keyboard()
    )
    await callback.answer()


@dp.callback_query(F.data == "settings")
async def show_settings(callback: CallbackQuery):
    """Показать настройки."""
    settings = get_user_settings(callback.from_user.id)
    await callback.message.edit_text(
        "⚙️ <b>Generation Settings</b>\n\n"
        "Configure parameters for the next video:",
        parse_mode="HTML",
        reply_markup=get_settings_keyboard(settings)
    )
    await callback.answer()


@dp.callback_query(F.data == "back_main")
async def back_to_main(callback: CallbackQuery):
    """Вернуться в главное меню режима."""
    user_id = callback.from_user.id
    current_mode = user_mode.get(user_id, "uniqualize")
    
    if current_mode == "fill_base":
        await callback.message.edit_text(
            "📦 <b>Fill Video Base Mode</b>\n\n"
            "Send YouTube URLs or video files to add to the base.",
            parse_mode="HTML",
            reply_markup=get_fill_base_keyboard(user_id)
        )
    else:
        await callback.message.edit_text(
            "🎬 <b>Uniqualize Video Mode</b>\n\n"
            "Send a YouTube URL to generate unique video.\n\n"
            "You can configure settings before generation:",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
    await callback.answer()


@dp.callback_query(F.data == "help")
async def show_help(callback: CallbackQuery):
    """Показать помощь."""
    await callback.message.edit_text(
        "ℹ️ <b>How to use:</b>\n\n"
        "<b>🎬 Uniqualize Mode:</b>\n"
        "1. Configure settings in ⚙️ Settings\n"
        "2. Send YouTube URL\n"
        "3. Wait for generation (~2-9 min)\n"
        "4. Get unique video!\n\n"
        "<b>📦 Fill Base Mode:</b>\n"
        "1. Send YouTube URLs\n"
        "2. Videos are cut into 3-15s scenes\n"
        "3. Scenes added to database\n"
        "4. Ready for uniqualization!\n\n"
        "<b>Parameters:</b>\n"
        "• <b>Scene length</b> - max duration (copyright protection)\n"
        "• <b>Character</b> - animated host\n"
        "• <b>Meme sounds</b> - sound effects\n"
        "• <b>Music</b> - background music",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="« Back", callback_data="back_mode_menu")]
        ])
    )
    await callback.answer()


# ============ v1.3: НАВИГАЦИЯ ПО ПОДМЕНЮ ============

@dp.callback_query(F.data == "menu_scene")
async def show_scene_menu(callback: CallbackQuery):
    """Показать меню настройки сцен."""
    settings = get_user_settings(callback.from_user.id)
    await callback.message.edit_text(
        "📹 <b>Scene Settings</b>\n\n"
        "Maximum length of one scene.\n"
        "Shorter scenes = better copyright protection.",
        parse_mode="HTML",
        reply_markup=get_scene_keyboard(settings)
    )
    await callback.answer()


@dp.callback_query(F.data == "menu_character")
async def show_character_menu(callback: CallbackQuery):
    """Показать меню персонажа."""
    settings = get_user_settings(callback.from_user.id)
    await callback.message.edit_text(
        "🦍 <b>Character Settings</b>\n\n"
        "Animated host appears in screen corners.",
        parse_mode="HTML",
        reply_markup=get_character_keyboard(settings)
    )
    await callback.answer()


@dp.callback_query(F.data == "menu_char_duration")
async def show_char_duration_menu(callback: CallbackQuery):
    """Показать меню длительности персонажа."""
    settings = get_user_settings(callback.from_user.id)
    await callback.message.edit_text(
        "⏱ <b>Appearance Duration</b>\n\n"
        "How many seconds character stays on screen.",
        parse_mode="HTML",
        reply_markup=get_char_duration_keyboard(settings)
    )
    await callback.answer()


@dp.callback_query(F.data == "menu_char_interval")
async def show_char_interval_menu(callback: CallbackQuery):
    """Показать меню частоты персонажа."""
    settings = get_user_settings(callback.from_user.id)
    await callback.message.edit_text(
        "🔁 <b>Appearance Frequency</b>\n\n"
        "How often character appears on screen.",
        parse_mode="HTML",
        reply_markup=get_char_interval_keyboard(settings)
    )
    await callback.answer()


@dp.callback_query(F.data == "menu_music")
async def show_music_menu(callback: CallbackQuery):
    """Показать меню музыки."""
    settings = get_user_settings(callback.from_user.id)
    await callback.message.edit_text(
        "🎵 <b>Music Settings</b>\n\n"
        "Background music for video.",
        parse_mode="HTML",
        reply_markup=get_music_keyboard(settings)
    )
    await callback.answer()


# ============ ОБРАБОТЧИКИ НАСТРОЕК ============

@dp.callback_query(F.data.startswith("scene_"))
async def set_scene_duration(callback: CallbackQuery):
    """Установить длину сцены."""
    duration = int(callback.data.split("_")[1])
    settings = get_user_settings(callback.from_user.id)
    settings["max_scene_duration"] = duration
    save_all_settings()  # v1.5

    await callback.message.edit_reply_markup(reply_markup=get_scene_keyboard(settings))
    await callback.answer(f"✅ Max scene length: {duration}s")


# v1.3: char_dur_ ДОЛЖЕН быть ПЕРЕД char_ (более специфичный паттерн)
@dp.callback_query(F.data.startswith("char_dur_"))
async def set_character_duration(callback: CallbackQuery):
    """Установить длительность появления персонажа."""
    duration = int(callback.data.split("_")[2])
    settings = get_user_settings(callback.from_user.id)
    settings["character_duration"] = duration
    save_all_settings()  # v1.5

    await callback.message.edit_reply_markup(reply_markup=get_char_duration_keyboard(settings))
    await callback.answer(f"⏱ Duration: {duration}s")


@dp.callback_query(F.data.in_({"char_4", "char_6", "char_8", "char_10"}))
async def set_character_interval(callback: CallbackQuery):
    """Установить частоту персонажа."""
    interval = int(callback.data.split("_")[1])
    settings = get_user_settings(callback.from_user.id)
    settings["character_interval"] = interval
    save_all_settings()  # v1.5

    await callback.message.edit_reply_markup(reply_markup=get_char_interval_keyboard(settings))
    await callback.answer(f"🔁 Frequency: every {interval}s")


@dp.callback_query(F.data == "toggle_character")
async def toggle_character(callback: CallbackQuery):
    """Вкл/выкл персонажа."""
    settings = get_user_settings(callback.from_user.id)
    settings["character_enabled"] = not settings["character_enabled"]
    save_all_settings()  # v1.5
    status = "enabled" if settings["character_enabled"] else "disabled"

    await callback.message.edit_reply_markup(reply_markup=get_character_keyboard(settings))
    await callback.answer(f"🦍 Character {status}")


@dp.callback_query(F.data == "toggle_sounds")
async def toggle_sounds(callback: CallbackQuery):
    """Вкл/выкл звуки мемов."""
    settings = get_user_settings(callback.from_user.id)
    settings["meme_sounds_enabled"] = not settings["meme_sounds_enabled"]
    save_all_settings()  # v1.5
    status = "enabled" if settings["meme_sounds_enabled"] else "disabled"

    await callback.message.edit_reply_markup(reply_markup=get_settings_keyboard(settings))
    await callback.answer(f"🔊 Meme sounds {status}")


@dp.callback_query(F.data == "cycle_sound_freq")
async def cycle_sound_frequency(callback: CallbackQuery):
    """v3.2: Циклическое переключение частоты мемов."""
    settings = get_user_settings(callback.from_user.id)
    current = settings.get("meme_sounds_frequency", "medium")

    # Цикл: low -> medium -> high -> low
    cycle = {"low": "medium", "medium": "high", "high": "low"}
    new_freq = cycle.get(current, "medium")
    settings["meme_sounds_frequency"] = new_freq
    save_all_settings()

    labels = {"low": "Rare (25%)", "medium": "Normal (50%)", "high": "Often (100%)"}
    await callback.message.edit_reply_markup(reply_markup=get_settings_keyboard(settings))
    await callback.answer(f"📊 Meme frequency: {labels[new_freq]}")


@dp.callback_query(F.data == "toggle_subtitles")
async def toggle_subtitles(callback: CallbackQuery):
    """Включить/выключить субтитры."""
    settings = get_user_settings(callback.from_user.id)
    settings["subtitles_enabled"] = not settings.get("subtitles_enabled", True)
    save_all_settings()
    status = "enabled" if settings["subtitles_enabled"] else "disabled"

    await callback.message.edit_reply_markup(reply_markup=get_settings_keyboard(settings))
    await callback.answer(f"📝 Subtitles {status}")


# v4.0: Меню выбора категории
@dp.callback_query(F.data == "menu_category")
async def show_category_menu(callback: CallbackQuery):
    """Показать меню выбора категории."""
    settings = get_user_settings(callback.from_user.id)
    current_category = settings.get("category", "default")
    
    # Получаем список доступных категорий из Qdrant
    from qdrant_helpers_simple import list_categories, get_all_categories_stats
    
    try:
        categories = list_categories()
        if not categories:
            categories = ["default"]
        
        # Получаем статистику
        stats = get_all_categories_stats()
        
        # Формируем текст меню
        text = "📁 <b>Video Category Selection</b>\n\n"
        text += "Выберите категорию для нарезки и уникализации:\n\n"
        
        for cat in categories:
            scenes_count = stats.get(cat, {}).get("points_count", 0)
            marker = "✓" if cat == current_category else " "
            text += f"[{marker}] <code>{cat}</code>: {scenes_count} сцен\n"
        
        text += "\n💡 Категории изолируют сцены друг от друга"
        
        # Кнопки категорий
        buttons = []
        for cat in categories:
            check = " ✓" if cat == current_category else ""
            buttons.append([
                InlineKeyboardButton(
                    text=f"{cat}{check}",
                    callback_data=f"setcat_{cat}"
                ),
                InlineKeyboardButton(
                    text="🗑",
                    callback_data=f"delcat_{cat}"
                )
            ])
        
        # Добавить новую категорию
        buttons.append([
            InlineKeyboardButton(
                text="➕ Create new category",
                callback_data="create_category"
            )
        ])
        
        # Очистить текущую категорию
        if current_category and stats.get(current_category, {}).get("points_count", 0) > 0:
            buttons.append([
                InlineKeyboardButton(
                    text=f"🧹 Clear '{current_category}' (remove all scenes)",
                    callback_data=f"clearcat_{current_category}"
                )
            ])
        
        buttons.append([
            InlineKeyboardButton(text="« Back", callback_data="settings")
        ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        
        await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
        await callback.answer()
        
    except Exception as e:
        print(f"[ERROR] show_category_menu: {e}")
        await callback.answer("❌ Error loading categories")


@dp.callback_query(F.data.startswith("setcat_"))
async def set_category(callback: CallbackQuery):
    """Установить категорию."""
    category = callback.data.replace("setcat_", "")
    settings = get_user_settings(callback.from_user.id)
    settings["category"] = category
    save_all_settings()
    
    # Обновляем меню категорий
    await show_category_menu(callback)
    await callback.answer(f"📁 Category: {category}")


@dp.callback_query(F.data.startswith("delcat_confirm_"))
async def delete_category_execute(callback: CallbackQuery):
    """Выполнить удаление категории."""
    category = callback.data.replace("delcat_confirm_", "")
    
    try:
        from qdrant_helpers_simple import init_qdrant_client, get_collection_name
        from pathlib import Path
        import os
        
        deleted_files = 0
        
        # 1. Удаляем коллекцию Qdrant
        try:
            client = init_qdrant_client()
            collection_name = get_collection_name(category)
            client.delete_collection(collection_name=collection_name)
            print(f"[BOT] Удалена коллекция: {collection_name}")
        except Exception as e:
            print(f"[BOT WARN] Ошибка удаления коллекции '{category}': {e}")
        
        # 2. Удаляем файлы сцен (построчно, безопасно)
        try:
            scenes_dir = Path("out_scenes") / category
            if scenes_dir.exists() and scenes_dir.is_dir():
                # Удаляем файлы по одному
                for file_path in scenes_dir.rglob("*"):
                    if file_path.is_file():
                        try:
                            file_path.unlink()
                            deleted_files += 1
                        except Exception as e:
                            print(f"[BOT WARN] Не удалось удалить файл {file_path}: {e}")
                
                # Удаляем директорию
                try:
                    scenes_dir.rmdir()
                    print(f"[BOT] Удалена директория: {scenes_dir}")
                except OSError:
                    # Если директория не пуста - пробуем force
                    import shutil
                    shutil.rmtree(scenes_dir, ignore_errors=True)
                    print(f"[BOT] Удалена директория (force): {scenes_dir}")
        except Exception as e:
            print(f"[BOT WARN] Ошибка удаления файлов '{category}': {e}")
        
        # 3. Если это была текущая категория пользователя - переключаем на default
        user_id = callback.from_user.id
        settings = get_user_settings(user_id)
        if settings.get("category") == category:
            settings["category"] = "default"
            save_all_settings()
        
        await callback.message.edit_text(
            f"✅ <b>Category Deleted</b>\n\n"
            f"Category '<code>{category}</code>' has been permanently deleted.\n"
            f"• Qdrant collection removed\n"
            f"• {deleted_files} files deleted from disk",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="« Back to Categories", callback_data="menu_category")]
            ])
        )
            
    except Exception as e:
        print(f"[ERROR] delete_category_execute: {e}")
        import traceback
        traceback.print_exc()
        await callback.answer(f"❌ Error: {str(e)}", show_alert=True)


@dp.callback_query(F.data.startswith("delcat_") & ~F.data.startswith("delcat_confirm_"))
async def delete_category_confirm(callback: CallbackQuery):
    """Подтверждение удаления категории."""
    category = callback.data.replace("delcat_", "")
    
    # Проверяем можно ли удалить
    if category == "default":
        await callback.answer("❌ Cannot delete default category!", show_alert=True)
        return
    
    from qdrant_helpers_simple import get_all_categories_stats
    stats = get_all_categories_stats()
    cat_stats = stats.get(category, {})
    scenes_count = cat_stats.get("points_count", 0)
    
    # Проверяем файлы
    from pathlib import Path
    scenes_dir = Path("out_scenes") / category
    file_count = 0
    if scenes_dir.exists():
        file_count = len(list(scenes_dir.glob("*.mp4")))
    
    text = (
        f"⚠️ <b>Delete Category: {category}</b>\n\n"
        f"This will permanently delete:\n"
        f"• {scenes_count} scenes from Qdrant database\n"
        f"• {file_count} video files from disk\n\n"
        f"❗️ This action cannot be undone!\n\n"
        f"Are you sure?"
    )
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Yes, delete", callback_data=f"delcat_confirm_{category}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data="menu_category")
        ]
    ])
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()


@dp.callback_query(F.data.startswith("clearcat_confirm_"))
async def clear_category_execute(callback: CallbackQuery):
    """Выполнить очистку категории."""
    category = callback.data.replace("clearcat_confirm_", "")
    
    try:
        from qdrant_helpers_simple import init_qdrant_client, get_collection_name, EMBEDDING_DIMENSION
        from qdrant_client.models import Distance, VectorParams
        from pathlib import Path
        import os
        
        deleted_files = 0
        
        # 1. Пересоздаём коллекцию Qdrant
        try:
            client = init_qdrant_client()
            collection_name = get_collection_name(category)
            
            # Удаляем старую
            try:
                client.delete_collection(collection_name=collection_name)
                print(f"[BOT] Удалена коллекция: {collection_name}")
            except Exception as e:
                print(f"[BOT WARN] Ошибка удаления коллекции: {e}")
            
            # Создаём новую пустую
            client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=EMBEDDING_DIMENSION, distance=Distance.COSINE)
            )
            print(f"[BOT] Создана новая коллекция: {collection_name}")
        except Exception as e:
            print(f"[BOT ERROR] Ошибка пересоздания коллекции '{category}': {e}")
            await callback.answer(f"❌ Error: {str(e)}", show_alert=True)
            return
        
        # 2. Удаляем файлы сцен
        try:
            scenes_dir = Path("out_scenes") / category
            if scenes_dir.exists() and scenes_dir.is_dir():
                # Удаляем файлы по одному
                for file_path in scenes_dir.rglob("*"):
                    if file_path.is_file():
                        try:
                            file_path.unlink()
                            deleted_files += 1
                        except Exception as e:
                            print(f"[BOT WARN] Не удалось удалить файл {file_path}: {e}")
                
                print(f"[BOT] Очищена директория: {scenes_dir} ({deleted_files} файлов)")
        except Exception as e:
            print(f"[BOT WARN] Ошибка очистки файлов '{category}': {e}")
        
        await callback.message.edit_text(
            f"✅ <b>Category Cleared</b>\n\n"
            f"Category '<code>{category}</code>' has been cleared.\n"
            f"• Qdrant collection recreated (empty)\n"
            f"• {deleted_files} files deleted from disk\n\n"
            f"You can add new videos now.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="« Back to Categories", callback_data="menu_category")]
            ])
        )
            
    except Exception as e:
        print(f"[ERROR] clear_category_execute: {e}")
        import traceback
        traceback.print_exc()
        await callback.answer(f"❌ Error: {str(e)}", show_alert=True)


@dp.callback_query(F.data.startswith("clearcat_") & ~F.data.startswith("clearcat_confirm_"))
async def clear_category_confirm(callback: CallbackQuery):
    """Подтверждение очистки категории."""
    category = callback.data.replace("clearcat_", "")
    
    from qdrant_helpers_simple import get_all_categories_stats
    stats = get_all_categories_stats()
    cat_stats = stats.get(category, {})
    scenes_count = cat_stats.get("points_count", 0)
    
    # Проверяем файлы
    from pathlib import Path
    scenes_dir = Path("out_scenes") / category
    file_count = 0
    if scenes_dir.exists():
        file_count = len(list(scenes_dir.glob("*.mp4")))
    
    text = (
        f"🧹 <b>Clear Category: {category}</b>\n\n"
        f"This will remove all scenes but keep the category:\n"
        f"• {scenes_count} scenes from Qdrant database\n"
        f"• {file_count} video files from disk\n\n"
        f"The category will remain empty and can be filled again.\n\n"
        f"Are you sure?"
    )
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Yes, clear", callback_data=f"clearcat_confirm_{category}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data="menu_category")
        ]
    ])
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()


@dp.callback_query(F.data == "create_category")
async def ask_category_name(callback: CallbackQuery):
    """Запросить имя новой категории."""
    user_id = callback.from_user.id
    waiting_for_category_name[user_id] = True
    
    await callback.message.answer(
        "📁 <b>Create New Category</b>\n\n"
        "Введите название категории (латиница, цифры, _):\n"
        "Примеры: <code>minecraft</code>, <code>cooking</code>, <code>tutorial</code>, <code>gaming</code>\n\n"
        "❌ Отправьте /cancel для отмены",
        parse_mode="HTML"
    )
    await callback.answer("Enter category name")


@dp.callback_query(F.data == "toggle_music")
async def toggle_music(callback: CallbackQuery):
    """Вкл/выкл музыку."""
    settings = get_user_settings(callback.from_user.id)
    settings["music_enabled"] = not settings["music_enabled"]
    save_all_settings()  # v1.5
    status = "enabled" if settings["music_enabled"] else "disabled"

    await callback.message.edit_reply_markup(reply_markup=get_music_keyboard(settings))
    await callback.answer(f"🎵 Music {status}")


@dp.callback_query(F.data.startswith("music_"))
async def set_music_volume(callback: CallbackQuery):
    """Установить громкость музыки."""
    volume_percent = int(callback.data.split("_")[1])
    settings = get_user_settings(callback.from_user.id)
    settings["music_volume"] = volume_percent / 100.0  # Конвертируем в 0.0-1.0
    save_all_settings()  # v1.5

    await callback.message.edit_reply_markup(reply_markup=get_music_keyboard(settings))
    await callback.answer(f"🔊 Volume: {volume_percent}%")


# v1.1: Обработчики для персонажа (загрузка GIF)
@dp.callback_query(F.data == "upload_character")
async def upload_character(callback: CallbackQuery):
    """Начать загрузку своего GIF персонажа."""
    user_id = callback.from_user.id
    waiting_for_gif[user_id] = True

    await callback.message.answer(
        "📤 <b>Upload Custom Character</b>\n\n"
        "Send GIF or video (MP4/WebM) to use as character.\n\n"
        "⚠️ <b>Requirements:</b>\n"
        "• Format: GIF, MP4 or WebM\n"
        "• Size: up to 5 MB\n"
        "• Recommended: square aspect ratio\n"
        "• Transparent background (for GIF/WebM)\n\n"
        "Or press /cancel to abort.",
        parse_mode="HTML"
    )
    await callback.answer()


@dp.callback_query(F.data == "reset_character")
async def reset_character(callback: CallbackQuery):
    """Сбросить персонажа на стандартного."""
    settings = get_user_settings(callback.from_user.id)
    settings["custom_character_path"] = None
    save_all_settings()  # v1.5

    await callback.message.edit_reply_markup(reply_markup=get_character_keyboard(settings))
    await callback.answer("🦍 Character reset to default")


@dp.callback_query(F.data == "label")
async def ignore_label(callback: CallbackQuery):
    """Игнорировать нажатие на label."""
    await callback.answer()


# ============ v1.1: ЗАГРУЗКА GIF ПЕРСОНАЖА ============

@dp.message(Command("cancel"))
async def cmd_cancel(message: Message):
    """Отмена текущего действия."""
    user_id = message.from_user.id
    
    # v4.0: Отмена создания категории
    if waiting_for_category_name.get(user_id):
        waiting_for_category_name[user_id] = False
        await message.answer(
            "❌ Category creation cancelled.",
            reply_markup=get_mode_selection_keyboard()
        )
        return
    
    # v1.1: Отмена загрузки GIF
    if waiting_for_gif.get(user_id):
        waiting_for_gif[user_id] = False
        await message.answer(
            "❌ Character upload cancelled.",
            reply_markup=get_main_keyboard()
        )
        return
    
    await message.answer("Nothing to cancel.", reply_markup=get_main_keyboard())


@dp.message(F.animation)
async def handle_animation(message: Message):
    """Обработка GIF анимации."""
    user_id = message.from_user.id

    if not waiting_for_gif.get(user_id):
        await message.answer(
            "ℹ️ To upload custom character, press '📤 Upload GIF' button in settings first.",
            reply_markup=get_main_keyboard()
        )
        return

    # Скачиваем GIF
    animation = message.animation
    file_id = animation.file_id
    file_name = f"character_{user_id}.mp4"  # Telegram конвертирует GIF в MP4
    file_path = os.path.join(CHARACTERS_DIR, file_name)

    try:
        # Скачиваем файл
        file = await bot.get_file(file_id)
        await bot.download_file(file.file_path, file_path)

        # Обновляем настройки пользователя
        settings = get_user_settings(user_id)
        settings["custom_character_path"] = file_path
        save_all_settings()  # v1.5
        waiting_for_gif[user_id] = False

        await message.answer(
            f"✅ <b>Character uploaded!</b>\n\n"
            f"Your GIF will be used instead of default gorilla.\n"
            f"To restore default character, press '🔄 Reset' in settings.",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
        print(f"[BOT] User {user_id} uploaded character: {file_path}")

    except Exception as e:
        await message.answer(f"❌ Upload error: {e}")
        waiting_for_gif[user_id] = False


async def download_telegram_video(file_id: str, file_name: str, message: "Message | None" = None) -> str:
    """Скачивает видео из Telegram и возвращает путь к файлу.

    Использует aiogram Bot API, с fallback на Pyrogram для больших файлов (>20MB).
    """
    download_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloaded_videos")
    os.makedirs(download_dir, exist_ok=True)
    dest_path = os.path.join(download_dir, file_name)

    try:
        file = await bot.get_file(file_id)
        print(f"[BOT] get_file returned: file_path={file.file_path}, file_size={file.file_size}")

        if USE_LOCAL_API and file.file_path:
            import shutil
            # aiogram с SimpleFilesPathWrapper автоматически замапит путь Docker -> хост
            # при вызове bot.download(). Но мы копируем напрямую для скорости.
            # Маппим путь вручную: /var/lib/telegram-bot-api/... -> C:/telegram-bot-api/...
            local_path = file.file_path.replace(LOCAL_API_FILES_DOCKER, LOCAL_API_FILES_HOST)
            local_path = local_path.replace("/", os.sep)  # Для Windows: / -> \

            if os.path.exists(local_path):
                shutil.copy2(local_path, dest_path)
                print(f"[BOT] Local API: copied {local_path} -> {dest_path}")
            else:
                # Fallback: скачиваем через aiogram (он сам замапит путь)
                print(f"[BOT] Local file not found at {local_path}, downloading via aiogram...")
                await bot.download_file(file.file_path, dest_path)
                print(f"[BOT] Downloaded via aiogram: {dest_path}")
        else:
            await bot.download_file(file.file_path, dest_path)
            print(f"[BOT] Downloaded via API: {dest_path}")

        return dest_path

    except Exception as e:
        error_msg = str(e).lower()
        # Если ошибка "file too big" — используем Pyrogram (MTProto, без лимита)
        if "too big" in error_msg or "file is too big" in error_msg:
            print(f"[BOT] File too big for Bot API, trying Pyrogram...")

            if not API_ID or not API_HASH:
                raise Exception(
                    "File too big (>20MB). Pyrogram not configured.\n"
                    "Set TELEGRAM_API_ID and TELEGRAM_API_HASH in .env"
                )

            if message is None:
                raise Exception(
                    "File too big (>20MB). Cannot use Pyrogram without message context."
                )

            try:
                pyro_bot = PyroClient(
                    "bot_download_session",
                    api_id=API_ID,
                    api_hash=API_HASH,
                    bot_token=BOT_TOKEN,
                    workdir=download_dir,
                    in_memory=True  # Не создаём файл сессии
                )

                print(f"[BOT] Pyrogram: connecting...")
                async with pyro_bot:
                    print(f"[BOT] Pyrogram: connected, getting message {message.chat.id}:{message.message_id}")
                    # Получаем сообщение через Pyrogram
                    pyro_message = await asyncio.wait_for(
                        pyro_bot.get_messages(
                            chat_id=message.chat.id,
                            message_ids=message.message_id
                        ),
                        timeout=30.0
                    )
                    print(f"[BOT] Pyrogram: got message, downloading media...")
                    # Скачиваем медиа из сообщения
                    downloaded = await asyncio.wait_for(
                        pyro_bot.download_media(
                            message=pyro_message,
                            file_name=dest_path
                        ),
                        timeout=300.0  # 5 минут на скачивание
                    )
                    if downloaded:
                        print(f"[BOT] Downloaded via Pyrogram: {downloaded}")
                        return str(downloaded)
                    else:
                        raise Exception("Pyrogram download returned None")

            except asyncio.TimeoutError:
                print(f"[BOT] Pyrogram download timeout")
                raise Exception("File too big. Pyrogram download timed out (5 min)")
            except Exception as pyro_err:
                print(f"[BOT] Pyrogram download error: {pyro_err}")
                raise Exception(f"File too big. Pyrogram fallback failed: {pyro_err}")
        else:
            # Другая ошибка — пробрасываем
            raise


async def handle_fill_base_video(message: Message, video_file_path: str, display_name: str):
    """Обработка загруженного видео файла в режиме fill_base (добавляет в очередь)."""
    user_id = message.from_user.id

    status_msg = await message.answer(
        f"✅ <b>Video added to queue</b>\n\n"
        f"📎 {display_name}\n\n"
        f"⏳ Adding to queue...",
        parse_mode="HTML"
    )

    queue_item = {
        'user_id': user_id,
        'youtube_url': f"📎 {display_name}",
        'video_path': video_file_path,
        'original_message': message,
        'status_msg': status_msg,
        'added_at': datetime.now()
    }
    await fill_base_queue.put(queue_item)

    queue_size = fill_base_queue.qsize()
    await status_msg.edit_text(
        f"✅ <b>Video added to queue</b>\n\n"
        f"📎 {display_name}\n\n"
        f"📊 <b>Queue position: {queue_size}</b>\n"
        f"⏳ Estimated wait: ~{queue_size * 3} minutes",
        parse_mode="HTML"
    )

    if queue_size == 1 and not is_processing_base:
        asyncio.create_task(process_fill_base_queue())

    asyncio.create_task(update_queue_position_periodically(queue_item))


async def queue_video_for_uniqualization(message: Message, video_file_path: str, display_name: str):
    """v4.9: Добавляет загруженный видеофайл в очередь уникализации."""
    user_id = message.from_user.id
    settings = get_user_settings(user_id)

    music_vol = int(settings['music_volume'] * 100)
    settings_text = (
        f"📹 Max scene: {settings['max_scene_duration']}s\n"
        f"🦍 Character: {'On' if settings['character_enabled'] else 'Off'} "
        f"(every {settings['character_interval']}s)\n"
        f"🔊 Sounds: {'On' if settings['meme_sounds_enabled'] else 'Off'}\n"
        f"🎵 Music: {'On' if settings['music_enabled'] else 'Off'} ({music_vol}%)"
    )

    queue_size = generation_queue.qsize()
    if queue_size > 0:
        status_msg = await message.answer(
            f"🎬 <b>Video queued for uniqualization</b>\n\n"
            f"📎 {display_name}\n\n"
            f"<b>Settings:</b>\n{settings_text}\n\n"
            f"📋 Position in queue: {queue_size + 1}\n"
            f"⏳ Will start when current generation finishes...",
            parse_mode="HTML"
        )
    else:
        status_msg = await message.answer(
            f"🎬 <b>Starting uniqualization from file</b>\n\n"
            f"📎 {display_name}\n\n"
            f"<b>Settings:</b>\n{settings_text}\n\n"
            f"⏳ Generation will take ~2-9 minutes...",
            parse_mode="HTML"
        )

    await generation_queue.put({
        "message": message,
        "status_msg": status_msg,
        "youtube_url": f"📎 {display_name}",
        "local_video_path": video_file_path,
        "settings": settings
    })


@dp.message(F.video)
async def handle_video_upload(message: Message):
    """Обработка видео файлов (сжатые Telegram-ом)."""
    user_id = message.from_user.id
    current_mode = user_mode.get(user_id, "uniqualize")

    video = message.video
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = ".mp4"

    if current_mode == "fill_base":
        file_name = f"upload_{user_id}_{timestamp}{ext}"
        try:
            status = await message.answer("⏳ Downloading video...")
            file_path = await download_telegram_video(video.file_id, file_name, message=message)
            await status.delete()
            await handle_fill_base_video(message, file_path, file_name)
        except Exception as e:
            await message.answer(f"❌ Download error: {e}")

    elif current_mode == "uniqualize":
        # v4.9: Уникализация из видеофайла
        file_name = f"uniqualize_{user_id}_{timestamp}{ext}"
        try:
            status = await message.answer("⏳ Downloading video for uniqualization...")
            file_path = await download_telegram_video(video.file_id, file_name, message=message)
            await status.delete()
            await queue_video_for_uniqualization(message, file_path, file_name)
        except Exception as e:
            await message.answer(f"❌ Download error: {e}")

    else:
        await message.answer(
            "ℹ️ Video upload is supported in 🎬 Uniqualize and 📦 Fill Video Base modes.\n\n"
            "Switch mode via the menu.",
            reply_markup=get_main_keyboard()
        )


@dp.message(F.document)
async def handle_document(message: Message):
    """Обработка документов (для видео файлов и GIF персонажей)."""
    user_id = message.from_user.id
    current_mode = user_mode.get(user_id, "uniqualize")
    doc = message.document
    mime_type = doc.mime_type or ""

    # v5.0: В режиме fill_base — принимаем видео-документы для нарезки
    video_mimes = {"video/mp4", "video/webm", "video/quicktime", "video/x-matroska", "video/avi"}
    if current_mode == "fill_base" and mime_type in video_mimes:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        original_name = doc.file_name or f"upload_{user_id}_{timestamp}.mp4"
        safe_name = re.sub(r'[^\w\-_.]', '_', original_name)
        file_name = f"upload_{user_id}_{timestamp}_{safe_name}"

        try:
            status = await message.answer("⏳ Downloading video...")
            file_path = await download_telegram_video(doc.file_id, file_name, message=message)
            await status.delete()
            await handle_fill_base_video(message, file_path, original_name)
        except Exception as e:
            await message.answer(f"❌ Download error: {e}")
        return

    # v4.9: В режиме uniqualize — принимаем видео-документы для уникализации
    if current_mode == "uniqualize" and mime_type in video_mimes:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        original_name = doc.file_name or f"upload_{user_id}_{timestamp}.mp4"
        safe_name = re.sub(r'[^\w\-_.]', '_', original_name)
        file_name = f"uniqualize_{user_id}_{timestamp}_{safe_name}"

        try:
            status = await message.answer("⏳ Downloading video for uniqualization...")
            file_path = await download_telegram_video(doc.file_id, file_name, message=message)
            await status.delete()
            await queue_video_for_uniqualization(message, file_path, original_name)
        except Exception as e:
            await message.answer(f"❌ Download error: {e}")
        return

    # Старая логика: загрузка GIF-персонажа
    if not waiting_for_gif.get(user_id):
        await message.answer(
            "ℹ️ To upload custom character, press '📤 Upload GIF' button in settings first.\n\n"
            "💡 To add video to scene base, switch to 📦 Fill Video Base mode."
        )
        return

    # Проверяем тип файла
    allowed_types = ["image/gif", "video/mp4", "video/webm"]
    if mime_type not in allowed_types:
        await message.answer(
            f"❌ Unsupported format: {mime_type}\n\n"
            "Supported: GIF, MP4, WebM"
        )
        return

    # Проверяем размер (до 5 МБ)
    if doc.file_size > 5 * 1024 * 1024:
        await message.answer("❌ File too large. Maximum 5 MB.")
        return

    # Определяем расширение
    ext_map = {"image/gif": ".gif", "video/mp4": ".mp4", "video/webm": ".webm"}
    ext = ext_map.get(mime_type, ".mp4")
    file_name = f"character_{user_id}{ext}"
    file_path = os.path.join(CHARACTERS_DIR, file_name)

    try:
        # Скачиваем файл
        file = await bot.get_file(doc.file_id)
        await bot.download_file(file.file_path, file_path)

        # Обновляем настройки пользователя
        settings = get_user_settings(user_id)
        settings["custom_character_path"] = file_path
        save_all_settings()  # v1.5
        waiting_for_gif[user_id] = False

        await message.answer(
            f"✅ <b>Character uploaded!</b>\n\n"
            f"File: {file_name}\n"
            f"Your character will be used instead of default gorilla.",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
        print(f"[BOT] User {user_id} uploaded character: {file_path}")

    except Exception as e:
        await message.answer(f"❌ Upload error: {e}")
        waiting_for_gif[user_id] = False


# ============ v1.2: ОСТАНОВКА ГЕНЕРАЦИИ ============

def get_stop_keyboard():
    """Клавиатура с кнопкой остановки."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏹ Stop Generation", callback_data="stop_generation")]
    ])


def get_stop_base_keyboard():
    """v1.8: Клавиатура с кнопкой остановки нарезки."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏹ Stop Processing", callback_data="stop_base_processing")]
    ])


@dp.callback_query(F.data == "stop_generation")
async def stop_generation(callback: CallbackQuery):
    """Остановить текущую генерацию."""
    global is_generating, current_process, current_generation_user

    user_id = callback.from_user.id

    # Проверяем, что это владелец генерации
    if current_generation_user != user_id:
        try:
            await callback.answer("❌ You cannot stop someone else's generation", show_alert=True)
        except Exception as e:
            print(f"[BOT] Error answering callback (query too old): {e}")
        return

    if current_process is None:
        try:
            await callback.answer("ℹ️ Generation already completed", show_alert=True)
        except Exception as e:
            print(f"[BOT] Error answering callback (query too old): {e}")
        return

    try:
        # Убиваем процесс
        current_process.terminate()
        await asyncio.sleep(0.5)
        if current_process.returncode is None:
            current_process.kill()

        current_process = None
        is_generating = False
        current_generation_user = None

        try:
            await callback.message.edit_text(
                "⏹ <b>Generation stopped</b>\n\n"
                "You can start new generation.",
                parse_mode="HTML",
                reply_markup=get_main_keyboard()
            )
        except Exception as e:
            print(f"[BOT] Error editing message: {e}")
        
        try:
            await callback.answer("✅ Generation stopped")
        except Exception as e:
            print(f"[BOT] Error answering callback (query too old): {e}")
        
        print(f"[BOT] User {user_id} stopped generation")

    except Exception as e:
        try:
            await callback.answer(f"❌ Error: {e}", show_alert=True)
        except Exception as callback_err:
            print(f"[BOT] Error answering callback (query too old): {callback_err}")
            print(f"[BOT] Original error: {e}")


@dp.callback_query(F.data == "stop_base_processing")
async def stop_base_processing(callback: CallbackQuery):
    """v1.8: Остановить текущую нарезку базы."""
    global is_processing_base, current_base_process, current_base_user

    user_id = callback.from_user.id

    # Проверяем, что это владелец нарезки
    if current_base_user != user_id:
        try:
            await callback.answer("❌ You cannot stop someone else's processing", show_alert=True)
        except Exception as e:
            print(f"[BOT] Error answering callback (query too old): {e}")
        return

    if current_base_process is None:
        try:
            await callback.answer("ℹ️ Processing already completed", show_alert=True)
        except Exception as e:
            print(f"[BOT] Error answering callback (query too old): {e}")
        return

    try:
        # Убиваем процесс
        current_base_process.terminate()
        await asyncio.sleep(0.5)
        if current_base_process.returncode is None:
            current_base_process.kill()

        current_base_process = None
        is_processing_base = False
        current_base_user = None

        try:
            await callback.message.edit_text(
                "⏹ <b>Processing stopped</b>\n\n"
                "You can continue adding videos.",
                parse_mode="HTML",
                reply_markup=get_fill_base_keyboard(user_id)
            )
        except Exception as e:
            print(f"[BOT] Error editing message: {e}")
        
        try:
            await callback.answer("✅ Processing stopped")
        except Exception as e:
            print(f"[BOT] Error answering callback (query too old): {e}")
        
        print(f"[BOT] User {user_id} stopped base processing")

    except Exception as e:
        try:
            await callback.answer(f"❌ Error: {e}", show_alert=True)
        except Exception as callback_err:
            print(f"[BOT] Error answering callback (query too old): {callback_err}")
            print(f"[BOT] Original error: {e}")


# ============ ОБРАБОТКА YOUTUBE ССЫЛОК ============

def is_youtube_url(text: str) -> bool:
    """Проверка YouTube ссылки."""
    patterns = [
        r'(https?://)?(www\.)?youtube\.com/watch\?v=[\w-]+',
        r'(https?://)?(www\.)?youtu\.be/[\w-]+',
        r'(https?://)?(www\.)?youtube\.com/shorts/[\w-]+'
    ]
    return any(re.match(p, text) for p in patterns)


@dp.message(F.text)
async def handle_message(message: Message):
    """Обработка текстовых сообщений (YouTube ссылок и имён категорий)."""
    text = message.text.strip()
    user_id = message.from_user.id
    
    # v4.0: Обработка создания новой категории
    if waiting_for_category_name.get(user_id):
        # Проверяем формат имени
        import re
        if not re.match(r'^[a-zA-Z0-9_]+$', text):
            await message.answer(
                "❌ <b>Invalid category name!</b>\n\n"
                "Use only:\n"
                "• Latin letters (a-z, A-Z)\n"
                "• Numbers (0-9)\n"
                "• Underscores (_)\n\n"
                "Try again or send /cancel",
                parse_mode="HTML"
            )
            return
        
        # v4.2: СОЗДАЁМ КОЛЛЕКЦИЮ QDRANT И ДИРЕКТОРИЮ
        from qdrant_helpers_simple import ensure_collection_exists
        from pathlib import Path
        
        category_name = text.lower()
        
        # 1. Создаём коллекцию в Qdrant
        try:
            if ensure_collection_exists(category_name):
                print(f"[BOT] Создана коллекция для категории '{category_name}'")
            else:
                print(f"[BOT] Коллекция '{category_name}' уже существует")
        except Exception as e:
            print(f"[BOT ERROR] Ошибка создания коллекции '{category_name}': {e}")
            await message.answer(
                f"❌ <b>Error creating category!</b>\n\n"
                f"Failed to create Qdrant collection: {str(e)}\n\n"
                f"Try again or send /cancel",
                parse_mode="HTML"
            )
            return
        
        # 2. Создаём директорию для сцен
        try:
            scenes_dir = Path("out_scenes") / category_name
            scenes_dir.mkdir(parents=True, exist_ok=True)
            print(f"[BOT] Создана директория: {scenes_dir}")
        except Exception as e:
            print(f"[BOT ERROR] Ошибка создания директории '{category_name}': {e}")
        
        # 3. Сохраняем в настройки
        settings = get_user_settings(user_id)
        settings["category"] = category_name
        save_all_settings()
        
        waiting_for_category_name[user_id] = False
        
        await message.answer(
            f"✅ <b>Category created!</b>\n\n"
            f"📁 Category: <code>{category_name}</code>\n\n"
            f"Now you can:\n"
            f"• Fill base with videos in this category\n"
            f"• Uniqualize videos using this category",
            parse_mode="HTML",
            reply_markup=get_mode_selection_keyboard()
        )
        return
    
    # Определяем текущий режим пользователя
    current_mode = user_mode.get(user_id, "uniqualize")

    if not is_youtube_url(text):
        await message.answer(
            "❌ This doesn't look like YouTube URL.\n\n"
            "Send link in format:\n"
            "• https://youtube.com/watch?v=...\n"
            "• https://youtu.be/...",
            reply_markup=get_mode_selection_keyboard() if current_mode == "main_menu" else 
                        (get_fill_base_keyboard(user_id) if current_mode == "fill_base" else get_main_keyboard())
        )
        return

    # v1.8: Если режим fill_base - добавляем в очередь нарезки
    if current_mode == "fill_base":
        await handle_fill_base_url(message, text)
        return
    
    # v2.0: Если режим audio - генерация только аудио
    if current_mode == "audio":
        await handle_audio_generation_url(message, text)
        return

    # Режим uniqualize - обычная генерация
    settings = get_user_settings(user_id)

    # Показываем текущие настройки
    music_vol = int(settings['music_volume'] * 100)
    settings_text = (
        f"📹 Max scene: {settings['max_scene_duration']}s\n"
        f"🦍 Character: {'On' if settings['character_enabled'] else 'Off'} "
        f"(every {settings['character_interval']}s)\n"
        f"🔊 Sounds: {'On' if settings['meme_sounds_enabled'] else 'Off'}\n"
        f"🎵 Music: {'On' if settings['music_enabled'] else 'Off'} ({music_vol}%)"
    )

    # v2.0: Добавляем в очередь вместо прямого вызова
    queue_size = generation_queue.qsize()
    if queue_size > 0:
        status_msg = await message.answer(
            f"🎬 <b>Queued for generation</b>\n\n"
            f"🔗 {text}\n\n"
            f"<b>Settings:</b>\n{settings_text}\n\n"
            f"📋 Position in queue: {queue_size + 1}\n"
            f"⏳ Will start when current generation finishes...",
            parse_mode="HTML"
        )
    else:
        status_msg = await message.answer(
            f"🎬 <b>Starting generation</b>\n\n"
            f"🔗 {text}\n\n"
            f"<b>Settings:</b>\n{settings_text}\n\n"
            f"⏳ Generation will take ~2-9 minutes...",
            parse_mode="HTML"
        )

    await generation_queue.put({
        "message": message,
        "status_msg": status_msg,
        "youtube_url": text,
        "settings": settings
    })


async def update_queue_position_periodically(queue_item: dict):
    """
    v1.9: Периодически обновляет позицию в очереди для пользователя.
    Останавливается автоматически когда начинается обработка.
    
    Args:
        queue_item: Словарь с информацией о видео в очереди
    """
    status_msg = queue_item['status_msg']
    youtube_url = queue_item['youtube_url']
    
    try:
        await asyncio.sleep(5)  # Первое обновление через 5 секунд
        
        while True:
            # Проверяем, началась ли обработка этого видео
            if is_processing_base and current_base_user == queue_item['user_id']:
                # Обработка началась - останавливаем обновления
                break
            
            # Вычисляем текущую позицию в очереди
            # (сложно сделать точно с asyncio.Queue, поэтому используем qsize)
            queue_size = fill_base_queue.qsize()
            
            if queue_size == 0:
                # Очередь пуста - значит обработка началась или завершилась
                break
            
            # Обновляем сообщение с текущей позицией
            try:
                # Примерная позиция (может быть неточной из-за параллельных операций)
                estimated_position = queue_size
                await status_msg.edit_text(
                    f"✅ <b>Video in queue</b>\n\n"
                    f"🔗 {youtube_url}\n\n"
                    f"📊 <b>Queue position: ~{estimated_position}</b>\n"
                    f"⏳ Estimated wait: ~{estimated_position * 3} minutes\n\n"
                    f"<i>Position updates every 10 seconds</i>",
                    parse_mode="HTML"
                )
            except Exception as e:
                # Сообщение может быть удалено или недоступно
                print(f"[BOT] Could not update queue position: {e}")
                break
            
            # Ждём перед следующим обновлением
            await asyncio.sleep(10)  # Обновляем каждые 10 секунд
            
    except asyncio.CancelledError:
        # Задача отменена - это нормально
        pass
    except Exception as e:
        print(f"[BOT] Error in update_queue_position_periodically: {e}")


async def handle_fill_base_url(message: Message, youtube_url: str):
    """v1.8: Обработка YouTube URL в режиме fill_base."""
    user_id = message.from_user.id
    
    # ИСПРАВЛЕНИЕ v1.9: Создаём сообщение-статус для обновлений
    # Это сообщение будет редактироваться когда начнётся реальная обработка
    status_msg = await message.answer(
        f"✅ <b>Video added to queue</b>\n\n"
        f"🔗 {youtube_url}\n\n"
        f"⏳ Adding to queue...",
        parse_mode="HTML"
    )
    
    # Добавляем в очередь (включаем status_msg для последующих обновлений)
    queue_item = {
        'user_id': user_id,
        'youtube_url': youtube_url,
        'original_message': message,
        'status_msg': status_msg,
        'added_at': datetime.now()
    }
    await fill_base_queue.put(queue_item)
    
    # Получаем размер очереди
    queue_size = fill_base_queue.qsize()
    
    # ИСПРАВЛЕНИЕ: ВСЕГДА показываем позицию в очереди
    # НЕ показываем "Processing started" здесь - это будет только когда РЕАЛЬНО начнётся
    await status_msg.edit_text(
        f"✅ <b>Video added to queue</b>\n\n"
        f"🔗 {youtube_url}\n\n"
        f"📊 <b>Queue position: {queue_size}</b>\n"
        f"⏳ Estimated wait: ~{queue_size * 3} minutes",
        parse_mode="HTML"
    )
    
    # Запускаем обработку если очередь была пустая
    if queue_size == 1 and not is_processing_base:
        asyncio.create_task(process_fill_base_queue())
    
    # НОВОЕ v1.9: Запускаем периодическое обновление позиции в очереди
    # (останавливается автоматически когда начнётся обработка)
    asyncio.create_task(update_queue_position_periodically(queue_item))


async def handle_audio_generation_url(message: Message, youtube_url: str):
    """v2.0: Обработка YouTube URL в режиме audio generation."""
    user_id = message.from_user.id
    settings = get_user_settings(user_id)
    
    # Показываем текущие настройки (только язык и голос актуальны для audio)
    settings_text = (
        f"🌐 Language: {settings.get('voice_language', 'ru').upper()}\n"
        f"🎤 Voice: {settings.get('voice_id', 'Default')}\n"
        f"✍️ Style: {settings.get('style', 'High-energy Gaming YouTuber')}"
    )
    
    status_msg = await message.answer(
        f"🎵 <b>Starting audio generation</b>\n\n"
        f"🔗 {youtube_url}\n\n"
        f"<b>Settings:</b>\n{settings_text}\n\n"
        f"📝 Steps:\n"
        f"1. Download & transcribe video\n"
        f"2. Rewrite script with AI\n"
        f"3. Generate audio track\n\n"
        f"⏳ This will take ~3-5 minutes...",
        parse_mode="HTML"
    )
    
    # Запускаем генерацию аудио
    await run_audio_generation(message, status_msg, youtube_url, settings)


async def process_fill_base_queue():
    """v1.8: Обработка очереди нарезки видео."""
    global is_processing_base, current_base_process, current_base_user
    
    # v5.0: Используем ОДИН консолидированный лог файл для ВСЕХ нарезок
    session_log_file = f"{OUTPUT_DIR}/narezka.log"
    
    # Обрабатываем всю очередь до конца
    while True:
        try:
            # ИСПРАВЛЕНИЕ v1.9: Получаем словарь с данными из очереди
            queue_item = await fill_base_queue.get()
            user_id = queue_item['user_id']
            youtube_url = queue_item['youtube_url']
            video_path = queue_item.get('video_path')  # v5.0: прямой путь к файлу (None для YouTube)
            original_message = queue_item['original_message']
            status_msg = queue_item['status_msg']
        except asyncio.CancelledError:
            break
        
        is_processing_base = True
        current_base_user = user_id
        
        # ИСПРАВЛЕНИЕ v1.9: Обновляем СУЩЕСТВУЮЩЕЕ сообщение вместо создания нового
        # Это сообщение уже показывало "Queue position: N"
        # ТЕПЕРЬ обновляем его на "Processing started"
        try:
            await status_msg.edit_text(
                f"🎬 <b>Processing started</b>\n\n"
                f"🔗 {youtube_url}\n\n"
                f"⏳ Downloading and cutting into scenes...\n"
                f"This will take ~2-5 minutes per 10-minute video.",
                parse_mode="HTML",
                reply_markup=get_stop_base_keyboard()
            )
        except Exception as e:
            print(f"[BOT] Warning: Could not update status message: {e}")
            # Fallback: создаём новое сообщение если редактирование не удалось
            status_msg = await original_message.answer(
                f"🎬 <b>Processing started</b>\n\n"
                f"🔗 {youtube_url}\n\n"
                f"⏳ Downloading and cutting into scenes...\n"
                f"This will take ~2-5 minutes per 10-minute video.",
                parse_mode="HTML",
                reply_markup=get_stop_base_keyboard()
            )
        
        # Инициализируем process как None для проверки в finally
        process = None
        process_returncode = None
        
        try:
            # Получаем абсолютный путь к директории проекта
            project_dir = os.path.dirname(os.path.abspath(__file__))
            narezka_script = os.path.join(project_dir, "narezka_windows.py")
            python_exe = get_python_executable()

            # v4.0: Получаем категорию пользователя
            settings = get_user_settings(user_id)
            category = settings.get("category", "default")

            # v5.0: Различаем YouTube URL и прямой видео файл
            if video_path:
                # Прямой видео файл — используем --video
                cmd = [
                    python_exe,
                    narezka_script,
                    "--category", category,
                    "--video", video_path
                ]
                youtube_links_file = None  # Не нужен файл со ссылками
            else:
                # YouTube URL — старый механизм через youtube_links.txt
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                youtube_links_file = f"youtube_links_{user_id}_{timestamp}.txt"
                with open(youtube_links_file, 'w', encoding='utf-8') as f:
                    f.write(youtube_url + '\n')
                cmd = [
                    python_exe,
                    narezka_script,
                    "--category", category
                ]

            print(f"[BOT] Python executable: {python_exe}")
            print(f"[BOT] Category: {category}")

            print(f"\n{'='*60}")
            print(f"[BOT] Starting base filling for user {user_id}")
            print(f"[BOT] Source: {youtube_url}")
            if video_path:
                print(f"[BOT] Video file: {video_path}")
            print(f"[BOT] Category: {category}")
            print(f"[BOT] Session log: {session_log_file}")
            print(f"[BOT] Project dir: {project_dir}")
            print(f"[BOT] Working dir will be: {project_dir}")
            print(f"{'='*60}\n")
            
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUNBUFFERED"] = "1"  # КРИТИЧНО: отключает буферизацию stdout/stderr
            
            # v5.0: Записываем разделитель в консолидированный лог (с датой и временем)
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(session_log_file, 'a', encoding='utf-8', buffering=1) as session_log:  # line-buffered
                session_log.write(f"\n{'='*80}\n")
                session_log.write(f"[STARTED] {current_time} - New video processing\n")
                session_log.write(f"[USER] {user_id}\n")
                session_log.write(f"[URL] {youtube_url}\n")
                session_log.write(f"[CATEGORY] {category}\n")
                session_log.write(f"{'='*80}\n\n")
            
            # Открываем лог файл в append режиме для записи вывода процесса
            with open(session_log_file, 'a', encoding='utf-8', buffering=1) as log_f:  # line-buffered для реального времени
                original_cwd = os.getcwd()
                backup_exists = False
                original_links_file_full = ""
                backup_file_full = ""

                try:
                    # v5.0: youtube_links.txt нужен только для YouTube URL, не для --video
                    if youtube_links_file:
                        original_links_file = "youtube_links.txt"
                        backup_file = original_links_file + ".backup"

                        backup_file_full = os.path.join(project_dir, backup_file)
                        if os.path.exists(backup_file_full):
                            os.remove(backup_file_full)

                        original_links_file_full = os.path.join(project_dir, original_links_file)
                        backup_exists = os.path.exists(original_links_file_full)
                        if backup_exists:
                            os.rename(original_links_file_full, backup_file_full)

                        youtube_links_file_full = os.path.join(project_dir, youtube_links_file)
                        if os.path.exists(youtube_links_file_full):
                            os.rename(youtube_links_file_full, original_links_file_full)

                    process = await asyncio.create_subprocess_exec(
                        *cmd,
                        stdout=log_f,
                        stderr=asyncio.subprocess.STDOUT,
                        cwd=project_dir,
                        env=env
                    )
                    current_base_process = process

                    print(f"[BOT] Process started, waiting for completion...")
                    try:
                        return_code = await process.wait()
                        print(f"[BOT] ✅ Process.wait() returned: {return_code}")
                    except Exception as wait_error:
                        print(f"[BOT] ❌ ERROR in process.wait(): {wait_error}")
                        import traceback
                        traceback.print_exc()
                        return_code = getattr(process, 'returncode', None) or -1

                    process_returncode = return_code
                    current_base_process = None
                    print(f"[BOT] Process finished with return code: {process_returncode}")

                    # Восстанавливаем оригинальный файл (только для YouTube режима)
                    if youtube_links_file:
                        if os.path.exists(original_links_file_full):
                            os.remove(original_links_file_full)
                        if backup_exists and os.path.exists(backup_file_full):
                            os.rename(backup_file_full, original_links_file_full)

                    # v5.0: Удаляем загруженный видео файл после обработки
                    if video_path and os.path.exists(video_path):
                        try:
                            os.remove(video_path)
                            print(f"[BOT] Cleaned up uploaded video: {video_path}")
                        except Exception as del_err:
                            print(f"[BOT] Warning: could not delete {video_path}: {del_err}")

                finally:
                    if os.getcwd() != original_cwd:
                        os.chdir(original_cwd)
                    print(f"[BOT] Exited from 'with open(log_f)' block. Process returncode: {process_returncode}")
            
            print(f"[BOT] ===== AFTER 'with open()' BLOCK =====")
            print(f"[BOT] About to check notification logic...")
            
            # Сохраняем returncode перед проверкой (если еще не сохранен)
            if process and process_returncode is None:
                try:
                    process_returncode = process.returncode
                    print(f"[BOT] Retrieved returncode from process object: {process_returncode}")
                except Exception as e:
                    print(f"[BOT] Could not get returncode from process: {e}")
            
            print(f"[BOT] ===== STARTING NOTIFICATION LOGIC =====")
            print(f"[BOT] process_returncode = {process_returncode}")
            print(f"[BOT] process is not None = {process is not None}")
            
            # Читаем последнюю часть сессионного лога для анализа
            log_content = ""
            if os.path.exists(session_log_file):
                with open(session_log_file, 'r', encoding='utf-8', errors='replace') as log_f:
                    log_content = log_f.read()
            
            print(f"\n[BOT] Processing completed. Return code: {process_returncode}")
            print(f"[BOT] Process object exists: {process is not None}")
            print(f"[BOT] Log file exists: {os.path.exists(session_log_file)}")
            print(f"[BOT] Log file size: {len(log_content)} bytes")
            
            # Если returncode не был установлен, пробуем получить его из process
            if process_returncode is None and process is not None:
                try:
                    process_returncode = process.returncode
                    print(f"[BOT] Retrieved returncode from process: {process_returncode}")
                except Exception as e:
                    print(f"[BOT] Could not get returncode: {e}")
            
            # Извлекаем количество сцен из логов
            import re
            scenes_count = 0
            if "Найдено сцен" in log_content:
                match = re.search(r'Найдено сцен.*?(\d+)', log_content)
                if match:
                    scenes_count = int(match.group(1))

            # Извлекаем количество созданных эмбеддингов
            embeddings_created = 0
            embeddings_skipped = 0
            embeddings_errors = 0
            emb_match = re.search(r'Создано:\s*(\d+)', log_content)
            if emb_match:
                embeddings_created = int(emb_match.group(1))
            skip_match = re.search(r'Пропущено:\s*(\d+)', log_content)
            if skip_match:
                embeddings_skipped = int(skip_match.group(1))
            err_match = re.search(r'Ошибок:\s*(\d+)', log_content)
            if err_match:
                embeddings_errors = int(err_match.group(1))

            print(f"[BOT] Scenes count extracted: {scenes_count}")
            print(f"[BOT] Embeddings: created={embeddings_created}, skipped={embeddings_skipped}, errors={embeddings_errors}")
            print(f"[BOT] About to check returncode: {process_returncode}")
            
            # Если returncode None, но в логах есть успешный результат - считаем успехом
            if process_returncode is None and scenes_count > 0:
                print(f"[BOT] ⚠️ Returncode is None, but scenes found ({scenes_count}). Treating as success.")
                process_returncode = 0
            
            # КРИТИЧНО: Отправляем уведомление ОБЯЗАТЕЛЬНО
            notification_sent = False
            if process_returncode == 0:
                print(f"[BOT] ✅ Video cutting completed successfully for user {user_id}")
                print(f"[BOT] Sending success notification...")
                # Успех! Отправляем новое сообщение + редактируем старое
                try:
                    emb_info = ""
                    if embeddings_created > 0 or embeddings_skipped > 0:
                        emb_info = f"🧠 Embeddings: {embeddings_created} created"
                        if embeddings_skipped > 0:
                            emb_info += f", {embeddings_skipped} skipped"
                        if embeddings_errors > 0:
                            emb_info += f", {embeddings_errors} errors"
                        emb_info += "\n"
                    msg_result = await original_message.answer(
                        f"✅ <b>Video processed successfully!</b>\n\n"
                        f"🔗 {youtube_url}\n\n"
                        f"📦 Found scenes: {scenes_count}\n"
                        f"{emb_info}"
                        f"Scenes saved to: <code>out_scenes/</code>\n\n"
                        f"Ready for uniqualization!",
                        parse_mode="HTML"
                    )
                    print(f"[BOT] ✅ Success notification sent! Message ID: {msg_result.message_id if msg_result else 'None'}")
                    notification_sent = True
                except Exception as notify_error:
                    print(f"[BOT] ❌ ERROR sending success notification: {notify_error}")
                    import traceback
                    traceback.print_exc()
                
                # Также редактируем старое сообщение для истории
                try:
                    emb_info2 = ""
                    if embeddings_created > 0 or embeddings_skipped > 0:
                        emb_info2 = f"🧠 Embeddings: {embeddings_created} created"
                        if embeddings_skipped > 0:
                            emb_info2 += f", {embeddings_skipped} skipped"
                        emb_info2 += "\n"
                    await status_msg.edit_text(
                        f"✅ <b>Processing completed!</b>\n\n"
                        f"🔗 {youtube_url}\n\n"
                        f"📦 Found scenes: {scenes_count}\n"
                        f"{emb_info2}"
                        f"Ready for uniqualization!",
                        parse_mode="HTML"
                    )
                    print(f"[BOT] Status message updated")
                except Exception as edit_error:
                    print(f"[BOT] Could not edit status message (may be deleted): {edit_error}")
            elif process_returncode is None:
                # Если returncode None, но процесс завершился - пробуем понять что случилось
                print(f"[BOT] ⚠️ Returncode is None, but process finished. Scenes: {scenes_count}")
                if scenes_count > 0:
                    # Есть сцены - значит успех, просто returncode не получен
                    print(f"[BOT] Treating as success (scenes found)")
                    try:
                        emb_info3 = ""
                        if embeddings_created > 0 or embeddings_skipped > 0:
                            emb_info3 = f"🧠 Embeddings: {embeddings_created} created"
                            if embeddings_skipped > 0:
                                emb_info3 += f", {embeddings_skipped} skipped"
                            emb_info3 += "\n"
                        await original_message.answer(
                            f"✅ <b>Video processed!</b>\n\n"
                            f"🔗 {youtube_url}\n\n"
                            f"📦 Found scenes: {scenes_count}\n"
                            f"{emb_info3}"
                            f"Scenes saved to: <code>out_scenes/</code>",
                            parse_mode="HTML"
                        )
                        print(f"[BOT] ✅ Success notification sent (None returncode)")
                    except Exception as notify_error:
                        print(f"[BOT] ❌ ERROR sending notification: {notify_error}")
                else:
                    # Нет сцен и нет returncode - ошибка
                    print(f"[BOT] Sending error notification (no scenes, no returncode)...")
                    error_text = log_content[-500:] if log_content else "Process completed but no return code available"
                    error_text = error_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                    try:
                        await original_message.answer(
                            f"⚠️ <b>Processing completed, but status unclear</b>\n\n"
                            f"🔗 {youtube_url}\n\n"
                            f"<code>{error_text}</code>",
                            parse_mode="HTML"
                        )
                        print(f"[BOT] Warning notification sent!")
                    except Exception as notify_error:
                        print(f"[BOT] ❌ ERROR sending notification: {notify_error}")
            else:
                print(f"[BOT] ❌ Video cutting failed with return code {process_returncode}")
                print(f"[BOT] Sending error notification...")
                # Ошибка
                error_text = log_content[-500:] if log_content else "Unknown error"
                error_text = error_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                try:
                    await original_message.answer(
                        f"❌ <b>Processing error</b>\n\n"
                        f"🔗 {youtube_url}\n\n"
                        f"<code>{error_text}</code>",
                        parse_mode="HTML"
                    )
                    print(f"[BOT] Error notification sent!")
                except Exception as notify_error:
                    print(f"[BOT] ❌ ERROR sending error notification: {notify_error}")
        
        except Exception as e:
            print(f"[BOT] ❌ EXCEPTION in process_fill_base_queue: {e}")
            import traceback
            traceback.print_exc()
            
            # Если process еще не был создан или вернул ошибку, process_returncode останется None
            error_str = str(e).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            try:
                await status_msg.edit_text(f"❌ Error: {error_str}")
                # Также отправляем отдельное сообщение
                await original_message.answer(
                    f"❌ <b>Processing error</b>\n\n"
                    f"🔗 {youtube_url}\n\n"
                    f"<code>{error_str}</code>",
                    parse_mode="HTML"
                )
                print(f"[BOT] Exception notification sent!")
            except Exception as notify_error:
                print(f"[BOT] ❌ Could not send exception notification: {notify_error}")
        
        finally:
            # КРИТИЧНО: Помечаем задачу как выполненную ДО сброса флагов
            fill_base_queue.task_done()
            
            # v5.0: Записываем завершение в консолидированный лог
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(session_log_file, 'a', encoding='utf-8', buffering=1) as session_log:  # line-buffered
                session_log.write(f"\n[COMPLETED] {current_time} - Video processing finished. Return code: {process_returncode}\n")
                session_log.write(f"{'='*80}\n\n")
            
            is_processing_base = False
            current_base_process = None
            current_base_user = None
            
            # Уведомляем о следующем видео в очереди (проверяем ДО завершения обработки)
            queue_remaining = fill_base_queue.qsize()
            if queue_remaining > 0:
                await original_message.answer(
                    f"⏳ <b>Processing next video in queue...</b>\n\n"
                    f"📊 Remaining: {queue_remaining}",
                    parse_mode="HTML"
                )


async def run_generation(message: Message, status_msg: Message, youtube_url: str, settings: dict, local_video_path: str = None):
    """Запуск генерации видео. Вызывается из generation_queue_consumer."""
    global is_generating, current_process, current_generation_user

    is_generating = True
    user_id = message.from_user.id
    current_generation_user = user_id  # v1.2: Запоминаем владельца
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(OUTPUT_DIR, f"video_{user_id}_{timestamp}.mp4")
    config_file = os.path.join(OUTPUT_DIR, f"config_{user_id}_{timestamp}.json")
    # #region agent log
    log_path = get_debug_log_path()
    import time
    import json as json_module
    try:
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "bot.py:1369", "message": "CONFIG FILE PATH CREATED", "data": {"config_file": config_file, "OUTPUT_DIR": OUTPUT_DIR, "user_id": user_id, "timestamp": timestamp}, "timestamp": int(time.time() * 1000)}) + "\n")
    except: pass
    # #endregion

    try:
        # Сохраняем конфиг
        save_config_for_generation(settings, config_file)

        # ИСПРАВЛЕНИЕ: Получаем абсолютный путь к main_pipeline.py
        project_dir = os.path.dirname(os.path.abspath(__file__))
        main_pipeline_script = os.path.join(project_dir, "main_pipeline.py")
        
        # ИСПРАВЛЕНИЕ: Используем правильный путь к Python3 из venv
        python_exe = get_python_executable()
        
        # v5.0: Используем ОДИН консолидированный лог файл для ВСЕХ сборок видео
        log_file = f"{OUTPUT_DIR}/assembly.log"
        # v2.0: Уникальный workspace для изоляции параллельных генераций
        workspace_dir = os.path.join(OUTPUT_DIR, f"workspace_{user_id}_{timestamp}")
        cmd = [
            python_exe,
            "-u",
            main_pipeline_script,
            "--output", output_file,
            "--config", config_file,
            "--workspace", workspace_dir
        ]

        # v4.9: Передаём либо локальный файл, либо YouTube URL
        if local_video_path:
            cmd.extend(["--local-video", local_video_path])
        else:
            cmd.extend(["--youtube-url", youtube_url])

        source_info = local_video_path if local_video_path else youtube_url
        print(f"\n{'='*60}")
        print(f"[BOT] Запуск генерации для user {user_id}")
        print(f"[BOT] Source: {source_info}")
        print(f"[BOT] Output: {output_file}")
        print(f"[BOT] Consolidated log: {log_file}")
        print(f"[BOT] Python: {python_exe}")
        print(f"[BOT] Script: {main_pipeline_script}")
        print(f"[BOT] Команда: {' '.join(cmd)}")
        print(f"{'='*60}\n")

        # v5.0: Открываем консолидированный лог файл в режиме APPEND
        # Добавляем разделитель в начале каждой обработки
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(log_file, 'a', encoding='utf-8', buffering=1) as log_f:  # line-buffered для реального времени
            log_f.write(f"\n{'='*80}\n")
            log_f.write(f"[STARTED] {current_time} - New video assembly\n")
            log_f.write(f"[USER] {user_id}\n")
            log_f.write(f"[URL] {youtube_url}\n")
            log_f.write(f"[OUTPUT] {output_file}\n")
            log_f.write(f"{'='*80}\n\n")
            log_f.flush()
            
        # Открываем лог файл для записи процесса
        # Устанавливаем UTF-8 для Windows и UNBUFFERED режим для логов в реальном времени
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"  # КРИТИЧНО: отключает буферизацию stdout/stderr

        with open(log_file, 'a', encoding='utf-8', buffering=1) as log_f:  # line-buffered для реального времени
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=log_f,
                stderr=asyncio.subprocess.STDOUT,
                cwd=project_dir,  # ИСПРАВЛЕНИЕ: Используем директорию проекта
                env=env
            )
            current_process = process  # v1.2: Сохраняем для остановки

            await process.wait()
            current_process = None  # v1.2: Очищаем после завершения

        # v5.0: Записываем завершение в консолидированный лог
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(log_file, 'a', encoding='utf-8', buffering=1) as log_f:
            log_f.write(f"\n[COMPLETED] {current_time} - Video assembly finished. Return code: {process.returncode}\n")
            log_f.write(f"{'='*80}\n\n")

        # Читаем логи для вывода ошибки если нужно
        with open(log_file, 'r', encoding='utf-8', errors='replace') as log_f:
            log_content = log_f.read()

        print(f"\n[BOT] Генерация завершена. Return code: {process.returncode}")

        # Выводим последние строки лога
        log_lines = log_content.strip().split('\n')
        print(f"[BOT] Последние 10 строк лога:")
        for line in log_lines[-10:]:
            print(f"  {line}")

        stdout = b""
        stderr = log_content.encode('utf-8') if process.returncode != 0 else b""

        if process.returncode == 0 and os.path.exists(output_file):
            # Успех! Отправляем видео
            file_size_bytes = os.path.getsize(output_file)
            file_size_mb = file_size_bytes / (1024 * 1024)  # MB

            # v4.9: Лимиты Telegram
            # Local Bot API с --local поддерживает до 2 ГБ через обычный Bot API
            LIMIT_DIRECT_MB = 2000 if USE_LOCAL_API else 50
            LIMIT_MAX_MB = 2000  # Максимум для Telegram

            zip_file = None  # Для cleanup

            if file_size_mb < LIMIT_DIRECT_MB:
                # v4.9: Отправляем через aiogram (Local API поддерживает до 2 ГБ)
                method = "Local Bot API" if USE_LOCAL_API else "Bot API"
                await status_msg.edit_text(
                    f"📤 <b>Sending video...</b>\n\n"
                    f"Size: {file_size_mb:.1f} MB\n"
                    f"Method: {method}",
                    parse_mode="HTML"
                )
                print(f"[BOT] Sending {file_size_mb:.1f} MB via {method}...")

                try:
                    doc = FSInputFile(output_file)
                    await message.answer_document(
                        doc,
                        caption=f"✅ Your unique video is ready!\n📦 Size: {file_size_mb:.1f} MB"
                    )
                    await status_msg.delete()
                    print(f"[BOT] Video sent via {method}: {file_size_mb:.1f} MB")
                except Exception as send_err:
                    print(f"[BOT] Send error: {send_err}")
                    await status_msg.edit_text(
                        f"✅ <b>Video ready!</b>\n\n"
                        f"⚠️ Failed to send ({file_size_mb:.1f} MB).\n"
                        f"Error: {str(send_err)[:100]}\n\n"
                        f"📁 File path:\n<code>{output_file}</code>",
                        parse_mode="HTML"
                    )

            elif file_size_mb < LIMIT_MAX_MB and not USE_LOCAL_API:
                # Fallback на Pyrogram только если Local API не используется
                await status_msg.edit_text(
                    f"📤 <b>Sending large video...</b>\n\n"
                    f"Size: {file_size_mb:.1f} MB\n"
                    f"Using Pyrogram for delivery.",
                    parse_mode="HTML"
                )

                if not API_ID or not API_HASH:
                    await status_msg.edit_text(
                        f"✅ <b>Video ready!</b>\n\n"
                        f"⚠️ Pyrogram not configured ({file_size_mb:.1f} MB).\n"
                        f"Please set TELEGRAM_API_ID and TELEGRAM_API_HASH in .env\n\n"
                        f"📁 File path:\n<code>{output_file}</code>",
                        parse_mode="HTML"
                    )
                else:
                    try:
                        pyro_bot = PyroClient(
                            "bot_session",
                            api_id=API_ID,
                            api_hash=API_HASH,
                            bot_token=BOT_TOKEN,
                            workdir=OUTPUT_DIR,
                            in_memory=True
                        )

                        print(f"[BOT] Pyrogram: connecting for upload...")
                        async with pyro_bot:
                            print(f"[BOT] Pyrogram: connected, sending {file_size_mb:.1f} MB...")
                            await asyncio.wait_for(
                                pyro_bot.send_document(
                                    chat_id=user_id,
                                    document=output_file,
                                    caption=f"✅ Your unique video is ready!\n📦 Size: {file_size_mb:.1f} MB"
                                ),
                                timeout=600.0
                            )
                            print(f"[BOT] Video sent via Pyrogram: {file_size_mb:.1f} MB")
                        await status_msg.delete()

                    except asyncio.TimeoutError:
                        print(f"[BOT] Pyrogram upload timeout")
                        await status_msg.edit_text(
                            f"✅ <b>Video ready!</b>\n\n"
                            f"⚠️ Upload timed out ({file_size_mb:.1f} MB).\n\n"
                            f"📁 File path:\n<code>{output_file}</code>",
                            parse_mode="HTML"
                        )
                    except Exception as pyro_err:
                        print(f"[BOT] Pyrogram error: {pyro_err}")
                        await status_msg.edit_text(
                            f"✅ <b>Video ready!</b>\n\n"
                            f"⚠️ Failed to send ({file_size_mb:.1f} MB).\n"
                            f"Error: {str(pyro_err)[:100]}\n\n"
                            f"📁 File path:\n<code>{output_file}</code>",
                            parse_mode="HTML"
                        )

            else:
                # Файл слишком большой даже для ZIP
                await status_msg.edit_text(
                    f"✅ <b>Video ready!</b>\n\n"
                    f"⚠️ File too large ({file_size_mb:.1f} MB) for Telegram.\n"
                    f"Limit: 2 GB\n\n"
                    f"📁 File path:\n<code>{output_file}</code>",
                    parse_mode="HTML"
                )
        else:
            # Ошибка - экранируем HTML символы
            error_text = stderr.decode('utf-8', errors='replace')[-500:]
            # Экранируем < > & для HTML
            error_text = error_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            await status_msg.edit_text(
                f"❌ <b>Generation error</b>\n\n"
                f"<code>{error_text}</code>",
                parse_mode="HTML"
            )

    except Exception as e:
        # Экранируем HTML символы в ошибке
        error_str = str(e).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        await status_msg.edit_text(f"❌ Ошибка: {error_str}")

    finally:
        is_generating = False
        current_process = None  # v1.2: Очищаем
        current_generation_user = None  # v1.2: Очищаем
        # v2.0: Очистка workspace
        try:
            if workspace_dir and os.path.exists(workspace_dir):
                import shutil
                shutil.rmtree(workspace_dir, ignore_errors=True)
        except Exception:
            pass
        # Удаляем временный конфиг
        # #region agent log
        log_path = get_debug_log_path()
        import time
        import json as json_module
        try:
            config_file_normalized = config_file.replace("\\", "/") if config_file else ""
            file_exists_before_remove = os.path.exists(config_file_normalized) if config_file_normalized else False
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "F", "location": "bot.py:1546", "message": "BEFORE FILE REMOVE", "data": {"config_file": config_file, "config_file_normalized": config_file_normalized, "file_exists": file_exists_before_remove}, "timestamp": int(time.time() * 1000)}) + "\n")
        except: pass
        # #endregion
        if config_file:
            config_file_normalized = config_file.replace("\\", "/")
            if os.path.exists(config_file_normalized):
                try:
                    os.remove(config_file_normalized)
                    # #region agent log
                    try:
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "F", "location": "bot.py:1555", "message": "FILE REMOVE SUCCESS", "data": {"config_file_normalized": config_file_normalized}, "timestamp": int(time.time() * 1000)}) + "\n")
                    except: pass
                    # #endregion
                except Exception as remove_err:
                    # #region agent log
                    try:
                        with open(log_path, 'a', encoding='utf-8') as f:
                            f.write(json_module.dumps({"sessionId": "debug-session", "runId": "run1", "hypothesisId": "F", "location": "bot.py:1561", "message": "FILE REMOVE FAILED", "data": {"config_file_normalized": config_file_normalized, "error": str(remove_err), "error_type": type(remove_err).__name__, "errno": getattr(remove_err, 'errno', None)}, "timestamp": int(time.time() * 1000)}) + "\n")
                    except: pass
                    # #endregion
                    # Don't raise - cleanup errors shouldn't crash the bot
                    print(f"[BOT] Warning: Failed to remove config file {config_file_normalized}: {remove_err}")


# ============ ЗАПУСК ============

def cleanup_on_shutdown():
    """v1.6: Graceful shutdown - убивает subprocess при остановке бота."""
    global current_process, current_base_process
    print("\n[BOT] Received stop signal...")

    if current_process is not None:
        print(f"[BOT] Stopping generation (PID: {current_process.pid})...")
        try:
            current_process.terminate()
            # Даём 3 секунды на graceful shutdown
            import time
            time.sleep(1)
            if current_process.returncode is None:
                print("[BOT] Process didn't terminate, force killing...")
                current_process.kill()
            print("[BOT] Generation stopped")
        except Exception as e:
            print(f"[BOT] Error during stop: {e}")
    
    if current_base_process is not None:
        print(f"[BOT] Stopping base processing (PID: {current_base_process.pid})...")
        try:
            current_base_process.terminate()
            import time
            time.sleep(1)
            if current_base_process.returncode is None:
                print("[BOT] Process didn't terminate, force killing...")
                current_base_process.kill()
            print("[BOT] Base processing stopped")
        except Exception as e:
            print(f"[BOT] Error during stop: {e}")

    print("[BOT] Bot stopped")
    sys.exit(0)


async def run_audio_generation(message: Message, status_msg: Message, youtube_url: str, settings: dict):
    """v2.0: Запуск генерации ТОЛЬКО аудио (без видео)."""
    global is_generating, current_process, current_generation_user

    if is_generating:
        await status_msg.edit_text(
            "⏳ Another generation is in progress. Please wait...\n"
            "Your request is queued."
        )
        return

    is_generating = True
    user_id = message.from_user.id
    current_generation_user = user_id
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(OUTPUT_DIR, f"audio_{user_id}_{timestamp}.mp3")
    config_file = os.path.join(OUTPUT_DIR, f"config_audio_{user_id}_{timestamp}.json")

    try:
        # Сохраняем конфиг
        save_config_for_generation(settings, config_file)

        await status_msg.edit_text(
            "🎵 <b>Audio generation started!</b>\n\n"
            "📝 Steps:\n"
            "1. ⏳ Downloading video...\n"
            "2. ⏳ Transcribing with Whisper...\n"
            "3. ⏳ Rewriting script with Gemini...\n"
            "4. ⏳ Generating audio with ElevenLabs...\n\n"
            "⏳ This will take ~3-5 minutes.\n\n"
            "Press button below to stop.",
            parse_mode="HTML",
            reply_markup=get_stop_keyboard()
        )

        # Получаем абсолютный путь к audio_pipeline.py
        project_dir = os.path.dirname(os.path.abspath(__file__))
        audio_pipeline_script = os.path.join(project_dir, "audio_pipeline.py")
        
        # Используем правильный путь к Python3 из venv
        python_exe = get_python_executable()
        
        # Лог файл для audio generation
        log_file = f"{OUTPUT_DIR}/audio_generation.log"
        cmd = [
            python_exe,
            "-u",
            audio_pipeline_script,
            "--youtube-url", youtube_url,
            "--output", output_file,
            "--config", config_file
        ]

        print(f"\n{'='*60}")
        print(f"[BOT] Запуск audio generation для user {user_id}")
        print(f"[BOT] URL: {youtube_url}")
        print(f"[BOT] Output: {output_file}")
        print(f"[BOT] Log: {log_file}")
        print(f"[BOT] Python: {python_exe}")
        print(f"[BOT] Script: {audio_pipeline_script}")
        print(f"[BOT] Команда: {' '.join(cmd)}")
        print(f"{'='*60}\n")

        # Записываем начало в лог
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(log_file, 'a', encoding='utf-8', buffering=1) as log_f:
            log_f.write(f"\n{'='*80}\n")
            log_f.write(f"[STARTED] {current_time} - New audio generation\n")
            log_f.write(f"[USER] {user_id}\n")
            log_f.write(f"[URL] {youtube_url}\n")
            log_f.write(f"[OUTPUT] {output_file}\n")
            log_f.write(f"{'='*80}\n\n")
            log_f.flush()
            
        # Запускаем процесс
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"

        with open(log_file, 'a', encoding='utf-8', buffering=1) as log_f:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=log_f,
                stderr=asyncio.subprocess.STDOUT,
                cwd=project_dir,
                env=env
            )
            current_process = process

            await process.wait()
            current_process = None

        # Записываем завершение в лог
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(log_file, 'a', encoding='utf-8', buffering=1) as log_f:
            log_f.write(f"\n[COMPLETED] {current_time} - Audio generation finished. Return code: {process.returncode}\n")
            log_f.write(f"{'='*80}\n\n")

        print(f"\n[BOT] Audio generation завершена. Return code: {process.returncode}")
        print(f"[BOT] Проверка файла: {output_file}")
        print(f"[BOT] Файл существует: {os.path.exists(output_file)}")
        
        # Проверяем существование файла (более надёжная проверка)
        output_exists = os.path.exists(output_file)
        file_size_bytes = 0
        if output_exists:
            file_size_bytes = os.path.getsize(output_file)
            print(f"[BOT] Размер файла: {file_size_bytes} bytes ({file_size_bytes / (1024 * 1024):.2f} MB)")

        if output_exists and file_size_bytes > 0:
            # Успех! Отправляем аудио (даже если returncode != 0, файл создан = успех)
            file_size_mb = file_size_bytes / (1024 * 1024)

            await status_msg.edit_text("📤 Sending audio...", parse_mode="HTML")
            
            try:
                # Отправляем как аудио файл
                audio_file = FSInputFile(output_file)
                await message.answer_audio(
                    audio_file,
                    caption=f"✅ Your unique audio is ready!\n📦 Size: {file_size_mb:.1f} MB",
                    title=f"Unique Audio {timestamp}",
                    performer="Video Uniqualizer"
                )
                await status_msg.delete()

                # Удаляем файл после отправки
                try:
                    os.remove(output_file)
                except:
                    pass
                    
                print(f"[BOT] ✓ Аудио успешно отправлено!")
                
            except Exception as send_err:
                print(f"[BOT] ✗ Ошибка отправки аудио: {send_err}")
                await status_msg.edit_text(
                    f"❌ <b>Error sending audio</b>\n\n"
                    f"File created but failed to send.\n"
                    f"Error: {str(send_err)[:200]}",
                    parse_mode="HTML"
                )

        else:
            # Ошибка - файл не создан
            error_details = []
            if not output_exists:
                error_details.append("Output file not found")
            if file_size_bytes == 0:
                error_details.append("File is empty")
            if process.returncode != 0:
                error_details.append(f"Process returned code {process.returncode}")
            
            # Читаем последние строки лога для деталей (без HTML тегов)
            log_preview = ""
            try:
                with open(log_file, 'r', encoding='utf-8', errors='replace') as log_f:
                    log_lines = log_f.readlines()
                    # Берём последние 5 строк (меньше чтобы не перегружать)
                    log_preview = "\n".join(log_lines[-5:])
                    # Экранируем ВСЕ HTML символы
                    log_preview = (log_preview
                                 .replace("&", "&amp;")
                                 .replace("<", "&lt;")
                                 .replace(">", "&gt;")
                                 .replace('"', "&quot;")
                                 .replace("'", "&#39;"))
                    # Ограничиваем длину
                    if len(log_preview) > 300:
                        log_preview = "..." + log_preview[-300:]
            except Exception as log_err:
                log_preview = f"Could not read log: {str(log_err)}"
            
            # Экранируем error_details
            error_details_str = ", ".join(error_details).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            
            # Используем простой текст без <code> тега
            await status_msg.edit_text(
                "❌ <b>Audio generation error</b>\n\n"
                f"Return code: {process.returncode}\n"
                f"Issues: {error_details_str}\n\n"
                f"Check log file: <code>audio_generation.log</code>",
                parse_mode="HTML"
            )
            print(f"[BOT] ✗ Ошибка генерации аудио:")
            print(f"  → Return code: {process.returncode}")
            print(f"  → File exists: {output_exists}")
            print(f"  → File size: {file_size_bytes}")
            print(f"  → Issues: {', '.join(error_details)}")

    except asyncio.CancelledError:
        print("[BOT] Audio generation cancelled")
        if current_process and current_process.returncode is None:
            current_process.kill()
        raise

    except Exception as e:
        print(f"[BOT] Exception during audio generation: {e}")
        import traceback
        traceback.print_exc()
        
        error_str = str(e).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        await status_msg.edit_text(f"❌ Error: {error_str}", parse_mode="HTML")

    finally:
        is_generating = False
        current_process = None
        current_generation_user = None
        
        # Удаляем временный конфиг
        if config_file and os.path.exists(config_file):
            try:
                os.remove(config_file)
            except:
                pass


async def generation_queue_consumer():
    """v2.0: Фоновый consumer очереди генерации видео."""
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_GENERATIONS)

    while True:
        item = await generation_queue.get()
        try:
            async with semaphore:
                message = item["message"]
                status_msg = item["status_msg"]
                youtube_url = item["youtube_url"]
                settings = item["settings"]
                local_video_path = item.get("local_video_path")  # v4.9: None для YouTube

                # Обновляем статус если был в очереди
                try:
                    await status_msg.edit_text(
                        f"🎬 <b>Generation started!</b>\n\n"
                        f"🔗 {youtube_url}\n\n"
                        f"⏳ This will take ~2-9 minutes.\n"
                        f"I'll send you the video when ready.\n\n"
                        f"Press button below to stop.",
                        parse_mode="HTML",
                        reply_markup=get_stop_keyboard()
                    )
                except Exception:
                    pass  # Сообщение могло быть удалено

                await run_generation(message, status_msg, youtube_url, settings, local_video_path=local_video_path)
        except Exception as e:
            print(f"[BOT] Queue consumer error: {e}")
            try:
                await item["status_msg"].edit_text(f"❌ Queue error: {str(e)[:200]}")
            except Exception:
                pass
        finally:
            generation_queue.task_done()


async def main():
    """Запуск бота."""
    # v1.6: Регистрируем обработчик сигналов для graceful shutdown
    # На Windows SIGINT работает для Ctrl+C
    signal.signal(signal.SIGINT, lambda s, f: cleanup_on_shutdown())
    if hasattr(signal, 'SIGTERM'):
        signal.signal(signal.SIGTERM, lambda s, f: cleanup_on_shutdown())

    # v2.0: Запускаем фоновый consumer очереди генерации
    asyncio.create_task(generation_queue_consumer())

    print("🤖 Bot started!")
    print(f"   Max concurrent generations: {MAX_CONCURRENT_GENERATIONS}")
    print("   Press Ctrl+C to stop (generation will be interrupted)")
    await dp.start_polling(bot)



@dp.callback_query(F.data == "menu_voice")
async def show_voice_menu(callback: CallbackQuery):
    """Показать меню настройки голоса."""
    settings = get_user_settings(callback.from_user.id)
    await callback.message.edit_text(
        "🎤 <b>Voice Settings</b>\n\n"
        "Configure language and voice for narration.",
        parse_mode="HTML",
        reply_markup=get_voice_settings_keyboard(settings)
    )
    await callback.answer()


@dp.callback_query(F.data == "voice_lang")
async def show_language_menu(callback: CallbackQuery):
    """Показать меню выбора языка."""
    settings = get_user_settings(callback.from_user.id)
    await callback.message.edit_text(
        "🌍 <b>Select Language</b>\n\n"
        "Choose narration language:",
        parse_mode="HTML",
        reply_markup=get_language_keyboard(settings)
    )
    await callback.answer()


@dp.callback_query(F.data == "voice_lang_more")
async def show_more_languages(callback: CallbackQuery):
    """Показать больше языков."""
    settings = get_user_settings(callback.from_user.id)
    await callback.message.edit_text(
        "🌍 <b>More Languages</b>",
        parse_mode="HTML",
        reply_markup=get_more_languages_keyboard(settings)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("setlang_"))
async def set_language(callback: CallbackQuery):
    """Установить язык."""
    lang_code = callback.data.replace("setlang_", "")
    
    settings = get_user_settings(callback.from_user.id)
    settings["voice_language"] = lang_code
    
    # При смене языка сбрасываем на дефолтный голос
    if lang_code == "ru":
        settings["voice_id"] = "pNInz6obpgDQGcFmaJgB"
        settings["voice_name"] = "Adam (RU Male)"
    else:
        settings["voice_id"] = "y1adqrqs4jNaANXsIZnD"
        settings["voice_name"] = "Antoni (EN Male)"
    
    save_all_settings()
    
    lang_name = AVAILABLE_LANGUAGES.get(lang_code, lang_code)
    await callback.answer(f"Language: {lang_name}", show_alert=False)
    await callback.message.edit_reply_markup(reply_markup=get_voice_settings_keyboard(settings))


@dp.callback_query(F.data == "voice_select")
async def show_voice_select(callback: CallbackQuery):
    """Показать выбор голоса."""
    settings = get_user_settings(callback.from_user.id)
    
    current_lang = AVAILABLE_LANGUAGES.get(settings.get("voice_language", "ru"), "Russian")
    
    await callback.message.edit_text(
        f"🎤 <b>Select Voice</b>\n\n"
        f"Language: {current_lang}",
        parse_mode="HTML",
        reply_markup=get_voice_select_keyboard(settings)
    )
    await callback.answer()


@dp.callback_query(F.data == "voice_select_all")
async def show_all_voices(callback: CallbackQuery):
    """Показать все голоса."""
    settings = get_user_settings(callback.from_user.id)
    await callback.message.edit_text(
        "🎤 <b>All Available Voices</b>\n\n"
        "⭐ = Premium quality",
        parse_mode="HTML",
        reply_markup=get_all_voices_keyboard(settings, page=0)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("voicepage_"))
async def change_voice_page(callback: CallbackQuery):
    """Смена страницы голосов."""
    page = int(callback.data.replace("voicepage_", ""))
    settings = get_user_settings(callback.from_user.id)
    
    await callback.message.edit_reply_markup(
        reply_markup=get_all_voices_keyboard(settings, page=page)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("setvoice_"))
async def set_voice(callback: CallbackQuery):
    """Установить голос."""
    voice_key = callback.data.replace("setvoice_", "")
    
    # Ищем голос
    voice = POPULAR_VOICES.get(voice_key) or ALL_VOICES.get(voice_key)
    
    if not voice:
        await callback.answer("Voice not found", show_alert=True)
        return
    
    settings = get_user_settings(callback.from_user.id)
    settings["voice_id"] = voice["id"]
    settings["voice_name"] = voice["name"]
    
    save_all_settings()
    
    await callback.answer(f"Voice: {voice['name']}", show_alert=False)
    await callback.message.edit_reply_markup(reply_markup=get_voice_settings_keyboard(settings))

if __name__ == "__main__":
    asyncio.run(main())