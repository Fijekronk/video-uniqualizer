#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка валидности видео сегментов"""

import os
import subprocess
from pathlib import Path

def is_valid_segment(file_path):
    """Проверяет валидность MP4 файла через ffprobe"""
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=codec_name",
             "-of", "default=noprint_wrappers=1:nokey=1",
             file_path],
            capture_output=True,
            text=True,
            timeout=5,
            encoding='utf-8',
            errors='replace'
        )
        return result.returncode == 0 and "h264" in result.stdout
    except Exception as e:
        print(f"Ошибка проверки {file_path}: {e}")
        return False

def main():
    segments_dir = Path("out_scenes")
    segments = sorted(segments_dir.glob("*.mp4"))

    valid_segments = []
    invalid_segments = []

    print(f"Проверка {len(segments)} сегментов...")

    for segment in segments:
        if is_valid_segment(str(segment)):
            valid_segments.append(segment)
        else:
            invalid_segments.append(segment)
            print(f"INVALID: {segment.name}")

    print(f"\nВалидных: {len(valid_segments)}")
    print(f"Поврежденных: {len(invalid_segments)}")

    # Создаем concat list только из валидных
    concat_file = Path("concat_list_validated.txt")
    with open(concat_file, 'w', encoding='utf-8') as f:
        for segment in valid_segments:
            abs_path = segment.resolve().as_posix()
            f.write(f"file '{abs_path}'\n")

    print(f"\nСоздан {concat_file} с {len(valid_segments)} валидными сегментами")

    if invalid_segments:
        print("\nСписок поврежденных файлов:")
        for seg in invalid_segments:
            size = seg.stat().st_size
            print(f"  {seg.name} ({size} байт)")

if __name__ == "__main__":
    main()
