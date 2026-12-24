#!/usr/bin/env python3
"""Render a 4:5 TOR video post from a flat Google Drive episode folder."""
import argparse
import json
import math
import os
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import tor_fonts

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT, FPS = 1080, 1350, 30
DARK = (0x0E, 0x0E, 0x0E)
CARD_DARK = (0x11, 0x11, 0x11)
CREAM = (0xF5, 0xF3, 0xEE)
YELLOW = (0xFF, 0xD4, 0x00)
LIGHT = (0xF5, 0xF3, 0xEE)
UNSAFE_DENTON_GLYPHS = set("/=+%←→↑↓↔≤≥≠×")


def run(command):
    subprocess.run(command, check=True)


def image_font(path, size):
    return ImageFont.truetype(path, size)


def require_file(episode, name, label):
    if not isinstance(name, str) or not name.strip():
        raise SystemExit(f'{label} must be a non-empty filename')
    path = (episode / name).resolve()
    if os.path.commonpath((str(episode.resolve()), str(path))) != str(episode.resolve()):
        raise SystemExit(f'{label} must refer to a file inside the episode folder')
    if not path.is_file():
        raise SystemExit(f'missing {label}: {name}')
    return path


def episode_path(episode, name, label):
    if not isinstance(name, str) or not name.strip():
        raise SystemExit(f'{label} must be a non-empty filename')
    root = episode.resolve()
    path = (root / name).resolve()
    if os.path.commonpath((str(root), str(path))) != str(root):
        raise SystemExit(f'{label} must refer to a file inside the episode folder')
    return path


def load_json(path, label):
    try:
        with path.open(encoding='utf-8') as source:
            return json.load(source)
    except (OSError, json.JSONDecodeError) as error:
        raise SystemExit(f'could not read {label}: {error}') from error


def segmented_line(text, highlights):
    """Return left-to-right text runs, marking exact highlighted substrings."""
    ranges = []
    for phrase in sorted(set(highlights), key=len, reverse=True):
        if not phrase:
            continue
        start = 0
        while (index := text.find(phrase, start)) >= 0:
            end = index + len(phrase)
            if not any(index < old_end and end > old_start for old_start, old_end in ranges):
                ranges.append((index, end))
            start = end
    ranges.sort()
    return [
        (text[index], any(start <= index < end for start, end in ranges))
        for index in range(len(text))
    ]


def measure_headline(draw, text, size, fonts, highlights):
    black = image_font(fonts['black'], size)
    sans = image_font(fonts['subtitle'], size)
    runs = []
    for char, highlighted in segmented_line(text, highlights):
        font = sans if char in UNSAFE_DENTON_GLYPHS else black
        is_sans = font is sans
        if runs and runs[-1][1] == highlighted and runs[-1][2] == is_sans:
            runs[-1] = (runs[-1][0] + char, highlighted, is_sans)
        else:
            runs.append((char, highlighted, is_sans))
    return sum(draw.textlength(part, font=sans if is_sans else black)
               for part, _, is_sans in runs), runs, black, sans


def draw_headline_line(draw, x, y, text, size, fonts, highlights):
    _, runs, black, sans = measure_headline(draw, text, size, fonts, highlights)
    for part, highlighted, is_sans in runs:
        font = sans if is_sans else black
        width = draw.textlength(part, font=font)
        if highlighted:
            bounds = draw.textbbox((x, y), part, font=font)
            draw.rectangle((x - 5, bounds[1] - 3, x + width + 5, bounds[3] + 2), fill=YELLOW)
        draw.text((x, y), part, font=font,
                  fill=DARK if highlighted else LIGHT)
        x += width


def make_header(spec, fonts, logo_path, work_dir):
    try:
        header_height = int(spec.get('header_height', 390))
    except (TypeError, ValueError) as error:
        raise SystemExit('header_height must be an integer') from error
    if not 200 <= header_height <= HEIGHT - 100:
        raise SystemExit('header_height must be between 200 and 1250')
    image = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, WIDTH, header_height), fill=(*DARK, 255))
    for y in range(5, header_height, 14):
        offset = int(y * 0.45) % 18
        for x in range(offset - 18, WIDTH, 18):
            draw.ellipse((x, y, x + 2, y + 2), fill=(24, 24, 24, 85))

    left, right = 64, WIDTH - 64
    categories = spec.get('category', [])
    if isinstance(categories, str):
        categories = [categories]
    if not isinstance(categories, list) or not 1 <= len(categories) <= 3 or not all(
            isinstance(item, str) and item.strip() for item in categories):
        raise SystemExit('category must contain one to three non-empty labels')
    category_text = '   /   '.join(item.upper() for item in categories)
    category_size = 24
    category_font = image_font(fonts['subtitle'], category_size)
    while category_size > 16 and draw.textlength(category_text, font=category_font) > right - left:
        category_size -= 1
        category_font = image_font(fonts['subtitle'], category_size)
    if draw.textlength(category_text, font=category_font) > right - left:
        raise SystemExit('category row does not fit inside the header')
    draw.text((left, 34), category_text, font=category_font, fill=YELLOW)

    lines = spec.get('headline_lines')
    if not isinstance(lines, list) or not 2 <= len(lines) <= 3 or not all(
            isinstance(line, str) and line.strip() for line in lines):
        raise SystemExit('headline_lines must contain two or three non-empty strings')
    highlights = spec.get('highlight_phrases', [])
    if not isinstance(highlights, list) or not all(isinstance(text, str) for text in highlights):
        raise SystemExit('highlight_phrases must be a list of strings')
    source_line = spec.get('source_line')
    if not isinstance(source_line, str) or not source_line.strip():
        raise SystemExit('source_line must be a non-empty string')

    source_font_size = 24
    source_font = image_font(fonts['subtitle'], source_font_size)
    while source_font_size > 16 and draw.textlength(source_line, font=source_font) > right - left:
        source_font_size -= 1
        source_font = image_font(fonts['subtitle'], source_font_size)
    if draw.textlength(source_line, font=source_font) > right - left:
        raise SystemExit('source_line does not fit inside the header')

    title_top = 92
    title_space = header_height - 48 - title_top - 13 - 30
    size = min(82, int(title_space / (len(lines) * 1.08)))
    while size > 46:
        widths = [measure_headline(draw, line, size, fonts, highlights)[0] for line in lines]
        if max(widths, default=0) <= right - left:
            break
        size -= 2
    if size < 46 or max(measure_headline(draw, line, size, fonts, highlights)[0]
                        for line in lines) > right - left:
        raise SystemExit('headline does not fit inside the header; shorten its lines')
    line_height = int(size * 1.08)
    source_y = title_top + line_height * len(lines) + 13
    for index, line in enumerate(lines):
        draw_headline_line(draw, left, title_top + index * line_height,
                           line, size, fonts, highlights)
    if source_line:
        draw.text((left, source_y), source_line, font=source_font, fill=CREAM)

    logo = Image.open(logo_path).convert('RGBA')
    logo_width = 88
    logo_height = max(1, round(logo.height * logo_width / logo.width))
    logo = logo.resize((logo_width, logo_height), Image.Resampling.LANCZOS)
    image.alpha_composite(logo, (48, HEIGHT - 48 - logo_height))
    path = work_dir / 'header-overlay.png'
    image.save(path)
    return path, header_height


def wrap_text(draw, text, font, max_width):
    words = text.split()
    lines, current = [], ''
    for word in words:
        candidate = f'{current} {word}'.strip()
        if current and draw.textlength(candidate, font=font) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def make_comment_card(comment, fonts, logo_path, out_path):
    paragraphs = comment.get('paragraphs')
    source_line = comment.get('source_line', '')
    if not isinstance(paragraphs, list) or len(paragraphs) != 2 or not all(
            isinstance(text, str) and text.strip() for text in paragraphs):
        raise SystemExit('comment_card.paragraphs must contain exactly two non-empty strings')
    if not isinstance(source_line, str):
        raise SystemExit('comment_card.source_line must be a string')
    image = Image.new('RGB', (2160, 2160), CARD_DARK)
    draw = ImageDraw.Draw(image)
    x, max_width = 180, 1800
    size = 72
    while size > 44:
        font = image_font(fonts['subtitle'], size)
        wrapped = [wrap_text(draw, paragraph, font, max_width) for paragraph in paragraphs]
        line_count = sum(map(len, wrapped))
        if line_count * int(size * 1.38) + 110 <= 1390:
            break
        size -= 2
    font = image_font(fonts['subtitle'], size)
    y = 350
    for paragraph_index, paragraph in enumerate(paragraphs):
        for line in wrap_text(draw, paragraph, font, max_width):
            draw.text((x, y), line, font=font, fill=CREAM)
            y += int(size * 1.38)
        if paragraph_index == 0:
            y += 86
    source_font = image_font(fonts['subtitle'], 30)
    draw.text((x, 1935), source_line, font=source_font, fill=CREAM)
    logo = Image.open(logo_path).convert('RGBA')
    logo = logo.resize((120, max(1, round(120 * logo.height / logo.width))), Image.Resampling.LANCZOS)
    image.paste(logo, (2160 - 108 - logo.width, 2160 - 108 - logo.height), logo)
    image.save(out_path)


def subtitle_cues(subs_path):
    if not subs_path.is_file():
        return []
    data = load_json(subs_path, 'subs_file')
    if not isinstance(data, list):
        raise SystemExit('subs.json must be a list of [start, end, text] cues')
    cues = []
    for index, cue in enumerate(data):
        if (not isinstance(cue, list) or len(cue) != 3 or
                not isinstance(cue[2], str)):
            raise SystemExit(f'subtitle cue {index + 1} must be [start, end, text]')
        try:
            start, end = float(cue[0]), float(cue[1])
        except (TypeError, ValueError) as error:
            raise SystemExit(f'subtitle cue {index + 1} times must be numbers') from error
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            raise SystemExit(f'subtitle cue {index + 1} has invalid times')
        cues.append((start, end, cue[2]))
    return cues


def timestamp_srt(seconds):
    total_ms = round(seconds * 1000)
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f'{hours:02}:{minutes:02}:{secs:02},{millis:03}'


def export_srt(cues, path):
    blocks = [f'{index}\n{timestamp_srt(start)} --> {timestamp_srt(end)}\n{text}'
              for index, (start, end, text) in enumerate(cues, 1)]
    path.write_text('\n\n'.join(blocks) + ('\n' if blocks else ''), encoding='utf-8')


def escape_filter_path(path):
    return str(path).replace('\\', '\\\\').replace(':', r'\:').replace("'", r"\'")


def make_subtitle_filters(cues, fonts, work_dir):
    filters = []
    for index, (start, end, text) in enumerate(cues):
        text_path = work_dir / f'subtitle-{index:04}.txt'
        text_path.write_text(text.replace('\r', ' ').replace('\n', ' '), encoding='utf-8')
        font_path = escape_filter_path(fonts['subtitle'])
        file_path = escape_filter_path(text_path)
        filters.append(
            "drawtext=fontfile='{font}':textfile='{file}':fontcolor=0xFFD400:"
            "fontsize=42:borderw=3:bordercolor=0x0E0E0E:shadowcolor=0x0E0E0E@0.8:"
            "shadowx=2:shadowy=3:x=(w-text_w)/2+48:y=h-142:"
            "enable='between(t\\,{start:.3f}\\,{end:.3f})'".format(
                font=font_path, file=file_path, start=start, end=end))
    return filters


def probe(path):
    result = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
         '-show_entries', 'stream=codec_type', '-of', 'json', str(path)],
        check=True, capture_output=True, text=True)
    data = json.loads(result.stdout)
    return float(data['format']['duration']), any(
        stream.get('codec_type') == 'audio' for stream in data.get('streams', []))


def render_video(spec, episode, out_dir, slug, burn_subs, fonts, logo_path):
    video_path = require_file(episode, spec.get('input_video'), 'input_video')
    video_duration, has_audio = probe(video_path)
    try:
        start = 0.0 if spec.get('start_sec') is None else float(spec['start_sec'])
    except (TypeError, ValueError) as error:
        raise SystemExit('start_sec must be null or a number') from error
    if not math.isfinite(start):
        raise SystemExit('start_sec must be finite')
    end = spec.get('end_sec')
    if start < 0 or start >= video_duration:
        raise SystemExit('start_sec must be inside the input video duration')
    if end is None:
        duration = video_duration - start
    else:
        try:
            end = float(end)
        except (TypeError, ValueError) as error:
            raise SystemExit('end_sec must be null or a number') from error
        if not math.isfinite(end):
            raise SystemExit('end_sec must be finite')
        if end <= start:
            raise SystemExit('end_sec must be greater than start_sec')
        duration = end - start
    if duration <= 0:
        raise SystemExit('trimmed video duration must be positive')

    crop_mode = spec.get('crop_mode', 'cover')
    if crop_mode not in ('cover', 'contain'):
        raise SystemExit('crop_mode must be "cover" or "contain"')
    try:
        crop_x, crop_y = float(spec.get('crop_x', 0.5)), float(spec.get('crop_y', 0.5))
    except (TypeError, ValueError) as error:
        raise SystemExit('crop_x and crop_y must be between 0 and 1') from error
    if not math.isfinite(crop_x) or not math.isfinite(crop_y) or not (
            0 <= crop_x <= 1 and 0 <= crop_y <= 1):
        raise SystemExit('crop_x and crop_y must be between 0 and 1')
    try:
        volume = float(spec.get('volume', 1.0))
    except (TypeError, ValueError) as error:
        raise SystemExit('volume must be a non-negative number') from error
    if not math.isfinite(volume) or volume < 0:
        raise SystemExit('volume must be a non-negative number')

    work_dir = out_dir / 'work'
    work_dir.mkdir(parents=True, exist_ok=True)
    overlay_path, header_height = make_header(spec, fonts, logo_path, work_dir)
    background_path = work_dir / 'background.png'
    Image.new('RGB', (WIDTH, HEIGHT), DARK).save(background_path)
    content_height = HEIGHT - header_height
    if crop_mode == 'cover':
        video_filter = (
            f'fps={FPS},scale={WIDTH}:{content_height}:force_original_aspect_ratio=increase:'
            f'flags=lanczos,crop={WIDTH}:{content_height}:'
            f'(iw-{WIDTH})*{crop_x}:(ih-{content_height})*{crop_y},setsar=1')
    else:
        video_filter = (
            f'fps={FPS},scale={WIDTH}:{content_height}:force_original_aspect_ratio=decrease:'
            f'flags=lanczos,pad={WIDTH}:{content_height}:(ow-iw)/2:(oh-ih)/2:color=0x0E0E0E,setsar=1')

    command = ['ffmpeg', '-y', '-hide_banner', '-v', 'error']
    if start:
        command += ['-ss', f'{start:.6f}']
    command += ['-i', str(video_path),
                '-loop', '1', '-framerate', str(FPS), '-i', str(background_path),
                '-loop', '1', '-framerate', str(FPS), '-i', str(overlay_path)]
    graph = (
        f'[0:v]{video_filter}[footage];'
        f'[1:v][footage]overlay=0:{header_height}:shortest=1[composite];'
        '[composite][2:v]overlay=0:0:shortest=1,format=yuv420p[vbase]')
    video_output = 'vbase'
    subs_name = spec.get('subs_file', 'subs.json')
    subs_path = episode_path(episode, subs_name, 'subs_file')
    cues = subtitle_cues(subs_path) if subs_path.is_file() else []
    if subs_path.is_file():
        export_srt(cues, out_dir / f'{slug}.srt')
    if burn_subs and cues:
        extra_filters = make_subtitle_filters(cues, fonts, work_dir)
        graph += ';[vbase]' + ','.join(extra_filters) + '[vout]'
        video_output = 'vout'

    audio_mode = spec.get('audio_mode', 'source')
    if audio_mode not in ('source', 'mute', 'voice'):
        raise SystemExit('audio_mode must be "source", "mute", or "voice"')
    bgm_name = spec.get('bgm') if audio_mode != 'mute' else None
    bgm_path = require_file(episode, bgm_name, 'bgm') if bgm_name else None
    voice_path = None
    if audio_mode == 'voice':
        voice_path = require_file(episode, spec.get('voice_file'), 'voice_file')

    has_output_audio = audio_mode != 'mute' and (audio_mode == 'voice' or has_audio or bgm_path)
    audio_index = 3
    if voice_path:
        command += ['-i', str(voice_path)]
        voice_index = audio_index
        audio_index += 1
    if bgm_path:
        command += ['-stream_loop', '-1', '-i', str(bgm_path)]
        bgm_index = audio_index
    if has_output_audio:
        primary_index = voice_index if voice_path else 0
        if audio_mode == 'source' and not has_audio:
            graph += f';[{bgm_index}:a]volume={volume}[aout]'
        else:
            graph += f';[{primary_index}:a]volume={volume}[primary]'
            if bgm_path:
                graph += f';[{bgm_index}:a]volume=0.2[bgm];[primary][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]'
            else:
                graph += ';[primary]anull[aout]'

    command += ['-filter_complex', graph, '-map', f'[{video_output}]']
    if has_output_audio:
        command += ['-map', '[aout]', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2']
    else:
        command += ['-an']
    command += [
        '-t', f'{duration:.6f}', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
        '-pix_fmt', 'yuv420p', '-r', str(FPS), '-movflags', '+faststart',
        str(out_dir / f'{slug}.mp4'),
    ]
    run(command)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--episode', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--slug', required=True)
    parser.add_argument('--burn-subs', choices=('true', 'false'))
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9._-]+', args.slug):
        raise SystemExit('slug may contain only letters, digits, dot, underscore, and hyphen')
    episode = Path(args.episode).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = load_json(episode / 'video_post_spec.json', 'video_post_spec.json')
    if not isinstance(spec, dict):
        raise SystemExit('video_post_spec.json must contain a JSON object')
    if spec.get('resolution', [WIDTH, HEIGHT]) != [WIDTH, HEIGHT]:
        raise SystemExit('resolution must be [1080, 1350]')
    if spec.get('fps', FPS) != FPS:
        raise SystemExit('fps must be 30')
    fonts, standins = tor_fonts.resolve(str(episode))
    for standin in standins:
        print(f'WARNING stand-in font: {standin}')
    logo_name = spec.get('logo', 'tor.png')
    logo_path = episode_path(episode, logo_name, 'logo')
    if not logo_path.is_file():
        logo_path = HERE / 'assets' / 'brand' / 'tor.png'
    if not logo_path.is_file():
        raise SystemExit(f'missing logo: {logo_name}')

    comment_card = spec.get('comment_card')
    if comment_card is not None:
        if not isinstance(comment_card, dict):
            raise SystemExit('comment_card must be an object')
        paragraphs = comment_card.get('paragraphs')
        if not isinstance(paragraphs, list) or len(paragraphs) != 2 or not all(
                isinstance(text, str) and text.strip() for text in paragraphs):
            raise SystemExit('comment_card.paragraphs must contain exactly two non-empty strings')
        if not isinstance(comment_card.get('source_line', ''), str):
            raise SystemExit('comment_card.source_line must be a string')

    burn_subs = spec.get('burn_subs', False)
    if not isinstance(burn_subs, bool):
        raise SystemExit('burn_subs in the spec must be true or false')
    if args.burn_subs is not None:
        burn_subs = args.burn_subs == 'true'
    render_video(spec, episode, out_dir, args.slug, burn_subs, fonts, logo_path)
    if comment_card is not None:
        make_comment_card(comment_card, fonts, logo_path,
                          out_dir / f'{args.slug}-comment-card.png')
    print(f'wrote {out_dir / f"{args.slug}.mp4"}')


if __name__ == '__main__':
    main()
