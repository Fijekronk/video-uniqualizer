#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Subtitle Generator for Video Rewriter

v2.5.2 UPDATE: Simplified monolithic white text
- Убраны все karaoke эффекты ({\k...} теги)
- Простой белый текст без динамических цветовых сдвигов
- Multi-line subtitles (4 words max per screen) сохранены

v2.3.8: Multi-line subtitles (4 words max per screen)
- Разбивает длинные тексты на короткие chunks (TikTok standard)
- Каждый chunk = max 4 слова (читаемость +300%)

Generates ASS (Advanced SubStation Alpha) subtitle files.
"""

import re
from pathlib import Path
from typing import List, Dict


def generate_ass_subtitle(
    segments: List[Dict],
    output_path: str,
    style: str = "Simple",
    start_offset_ms: int = 0  # v2.4.1: Накопительный offset для multi-segment concat
) -> str:
    """
    Generate ASS subtitle file from segments with multi-line support

    v2.5.2 UPDATE:
    - Убраны все karaoke эффекты - простой монолитный белый текст
    - Без динамических цветовых сдвигов и highlighting

    v2.4.1 CRITICAL FIX:
    - Добавлен start_offset_ms для правильной синхронизации при конкатенации
    - Решает проблему desync когда сегменты объединяются в финальное видео

    v2.3.8 IMPROVEMENTS:
    - Splits long text into 4-word chunks (readability)
    - Each chunk gets its own timing window

    Args:
        segments: List of {"text": str, "duration_ms": int}
        output_path: Path to save .ass file
        style: Subtitle style preset ("Simple", "TikTok", "Minimal", "Bold")
        start_offset_ms: Начальное смещение в миллисекундах (для multi-segment concat)

    Returns:
        Path to generated ASS file
    """

    # ASS Header with simple white styling (v2.5.2: no karaoke colors)
    ass_header = """[Script Info]
Title: Auto-Generated Subtitles
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Simple,Arial,48,&H00FFFFFF,&H00FFFFFF,&H00000000,&HCC000000,-1,0,0,0,100,100,0,0,1,3,2,2,20,20,150,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    events = []
    current_time_ms = start_offset_ms  # v2.4.1: Начинаем с offset вместо 0!

    WORDS_PER_CHUNK = 4  # TikTok standard: 3-5 words max

    for i, segment in enumerate(segments):
        text = segment.get("text", "")
        duration_ms = segment.get("duration_ms", 0)

        if not text or duration_ms <= 0:
            continue

        # Split into words
        words = text.split()
        if not words:
            continue

        # v2.3.8 CRITICAL: Split into chunks of WORDS_PER_CHUNK
        chunks = []
        for j in range(0, len(words), WORDS_PER_CHUNK):
            chunk_words = words[j:j+WORDS_PER_CHUNK]
            chunks.append(chunk_words)

        # Distribute timing evenly across chunks
        per_chunk_ms = duration_ms / len(chunks)
        chunk_start_ms = current_time_ms

        for chunk_words in chunks:
            chunk_text = ' '.join(chunk_words)

            # v2.5.2: No karaoke - simple monolithic white text
            # Just use chunk_text directly without {\k...} tags

            # Convert to ASS time format
            start_time = ms_to_ass_time(chunk_start_ms)
            end_time = ms_to_ass_time(chunk_start_ms + per_chunk_ms)

            # Add dialogue line for this chunk (simple white text)
            events.append(
                f"Dialogue: 0,{start_time},{end_time},Simple,,0,0,0,,{chunk_text}"
            )

            chunk_start_ms += per_chunk_ms

        current_time_ms += duration_ms

    # Write file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(ass_header)
        f.write('\n'.join(events))

    return output_path


def ms_to_ass_time(ms: int) -> str:
    """Convert milliseconds to ASS time format (H:MM:SS.CS)"""
    total_seconds = ms / 1000.0
    hours = int(total_seconds // 3600)
    minutes = int((total_seconds % 3600) // 60)
    seconds = int(total_seconds % 60)
    centiseconds = int((total_seconds % 1) * 100)

    return f"{hours}:{minutes:02d}:{seconds:02d}.{centiseconds:02d}"


if __name__ == "__main__":
    # Test with sample data
    test_segments = [
        {"text": "Welcome to this amazing video", "duration_ms": 2500},
        {"text": "Today we're going to explore something incredible", "duration_ms": 3800},
        {"text": "Get ready for an epic adventure", "duration_ms": 2200}
    ]

    output = generate_ass_subtitle(test_segments, "test_subtitles.ass")
    print(f"Generated: {output}")
    print("\nSubtitle file created successfully!")
    print("Use with FFmpeg: ffmpeg -i video.mp4 -vf \"ass=test_subtitles.ass\" output.mp4")
