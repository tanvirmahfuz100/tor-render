#!/usr/bin/env python3
"""Render 16:9 TOR course videos from a flat episode directory."""
import argparse
import concurrent.futures
import importlib.util
import json
import math
import multiprocessing
import os
import re
import shutil
import subprocess
import sys

import numpy as np
import scipy.io.wavfile as wf
from PIL import Image, ImageDraw, ImageFont

import tor_fonts
import tor_pipeline as reel

HERE = os.path.dirname(os.path.abspath(__file__))
SR, FPS, W, H = 48000, 30, 1920, 1080
CREAM, DARK, CHAR = (0xF5, 0xF3, 0xEE), (0x0E, 0x0E, 0x0E), (0x1A, 0x1A, 0x1A)
YELLOW = (0xFF, 0xD4, 0x00)
ENC = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS)]


def ff(*args):
    subprocess.run(['ffmpeg', '-y', '-v', 'error', *args], check=True)


def duration(path):
    result = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
         '-of', 'default=nw=1:nk=1', path], capture_output=True, text=True, check=True)
    return float(result.stdout.strip())


def load_plan(episode):
    course = os.path.join(episode, 'course-edit-plan.json')
    regular = os.path.join(episode, 'edit-plan.json')
    if os.path.isfile(course):
        path = course
    elif os.path.isfile(regular):
        path = regular
        with open(path, encoding='utf-8') as source:
            if json.load(source).get('format') != 'course':
                raise SystemExit('edit-plan.json is not a course plan (format must be "course")')
    else:
        raise SystemExit('missing course-edit-plan.json (or edit-plan.json with format "course")')
    with open(path, encoding='utf-8') as source:
        plan = json.load(source)
    if plan.get('format') not in (None, 'course'):
        raise SystemExit('course-edit-plan.json must have format "course"')
    return plan


def validate(plan, graphic_fps):
    timeline = plan.get('timeline')
    if not isinstance(timeline, list) or not timeline:
        raise SystemExit('timeline must contain at least one beat')
    allowed = {'face', 'graphic', 'split', 'pip', 'intro', 'section_card', 'endcard'}
    pos = 0
    for beat in timeline:
        kind = beat.get('type')
        if kind not in allowed:
            raise SystemExit(f'unknown beat type: {kind}')
        start, end = float(beat['t0']), float(beat['t1'])
        f0, f1 = round(start * FPS), round(end * FPS)
        if f0 != pos or f1 <= f0:
            raise SystemExit(f'beat {beat.get("id")}: beats must be contiguous on the {FPS} fps grid')
        if kind in ('face', 'split', 'pip') and not (plan.get('inputs', {}).get('clips') or []):
            raise SystemExit(f'beat {beat.get("id")}: {kind} requires inputs.clips')
        pos = f1
    if graphic_fps <= 0 or graphic_fps > FPS:
        raise SystemExit('graphic_fps must be greater than 0 and no more than 30')
    return pos / FPS


def subtitle_file(episode, out, plan, mode, cutmap, voice_duration, slug):
    from scripts.chunk_subtitles import srt

    script = plan.get('inputs', {}).get('script')
    script_path = os.path.join(episode, script) if script else None
    subs_source = os.path.join(episode, 'subs.json')
    if script_path and os.path.isfile(script_path):
        cmd = [sys.executable, os.path.join(HERE, 'scripts/chunk_subtitles.py'),
               script_path, '--out', os.path.join(out, 'subs.json'),
               '--end', str(voice_duration)]
        if mode in ('gentle', 'reel'):
            cutmap_path = os.path.join(out, 'work', 'cutmap.json')
            with open(cutmap_path, 'w', encoding='utf-8') as target:
                json.dump(cutmap, target)
            cmd += ['--map', cutmap_path]
        subprocess.run(cmd, check=True)
        with open(os.path.join(out, 'subs.json'), encoding='utf-8') as source:
            subs = json.load(source)
    elif os.path.isfile(subs_source):
        with open(subs_source, encoding='utf-8') as source:
            subs = json.load(source)
        with open(os.path.join(out, 'subs.json'), 'w', encoding='utf-8') as target:
            json.dump(subs, target, ensure_ascii=False)
    else:
        raise SystemExit('provide inputs.script or subs.json to generate YouTube captions')
    with open(os.path.join(out, f'{slug}.srt'), 'w', encoding='utf-8') as target:
        target.write(srt(subs))
    return subs


class Branding:
    def __init__(self, fonts, subs, burn_subs):
        self.fonts = fonts
        self.subs = subs
        self.burn_subs = burn_subs
        self.logo = Image.open(os.path.join(HERE, 'assets/brand/tor.png')).convert('RGBA')

    def font(self, role, size):
        return ImageFont.truetype(self.fonts[role], size)

    def draw(self, image, t):
        logo = self.logo.resize((88, 88), Image.Resampling.LANCZOS)
        image.paste(logo, (1700, 100), logo)
        if not self.burn_subs:
            return
        caption = next((text for start, end, text in self.subs if start <= t < end), None)
        if not caption:
            return
        draw = ImageDraw.Draw(image)
        size = 42
        while size > 28 and draw.textlength(caption, font=self.font('subtitle', size)) > 1480:
            size -= 2
        font = self.font('subtitle', size)
        half = draw.textlength(caption, font=font) / 2 + 32
        draw.rectangle([W / 2 - half, 948, W / 2 + half, 1028], fill=DARK)
        draw.text((W / 2, 988), caption, font=font, fill=(255, 255, 255), anchor='mm')


def background():
    image = Image.new('RGB', (W, H), CREAM)
    draw = ImageDraw.Draw(image)
    for x in range(0, W, 80):
        draw.line((x, 0, x, H), fill=(232, 229, 221), width=1)
    for y in range(0, H, 80):
        draw.line((0, y, W, y), fill=(232, 229, 221), width=1)
    return image


def card_image(kind, beat, fonts):
    image = background()
    draw = ImageDraw.Draw(image)
    if kind == 'endcard':
        image = Image.new('RGB', (W, H), YELLOW)
        draw = ImageDraw.Draw(image)
        title, kicker = 'THEORY OF READABILITY', beat.get('subtitle', 'Learn to read the world')
    elif kind == 'intro':
        title = beat.get('title') or beat.get('hero') or 'THEORY OF READABILITY'
        kicker = beat.get('kicker') or beat.get('section') or ''
    else:
        title = beat.get('title') or beat.get('hero') or beat.get('section') or ''
        kicker = beat.get('kicker') or ''
    if kicker:
        draw.text((W // 2, 330), str(kicker).upper(), font=ImageFont.truetype(fonts['bold'], 38),
                  fill=CHAR, anchor='mm')
        draw.rectangle([W // 2 - 70, 372, W // 2 + 70, 384], fill=YELLOW)
    size = 84 if kind != 'endcard' else 60
    font = ImageFont.truetype(fonts['black'], size)
    while size > 38 and draw.textlength(str(title), font=font) > 1500:
        size -= 2
        font = ImageFont.truetype(fonts['black'], size)
    draw.text((W // 2, 540), str(title), font=font, fill=CHAR, anchor='mm')
    if kind == 'endcard':
        draw.line((W // 2 - 360, 610, W // 2 + 360, 610), fill=CHAR, width=5)
    return image


def load_scenes(episode, timeline):
    if not any(beat['type'] in ('graphic', 'split', 'pip') for beat in timeline):
        return None
    path = os.path.join(episode, 'scenes.py')
    if not os.path.isfile(path):
        raise SystemExit('scenes.py is required for graphic, split, or pip beats')
    spec = importlib.util.spec_from_file_location('tor_course_scenes', path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, episode)
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(episode)
    if not callable(getattr(module, 'draw_graphic', None)):
        raise SystemExit('scenes.py must define draw_graphic(t, beat, fonts)')
    return module


def face_decoder(path, beat, seconds):
    clip_in = max(0.0, float(beat.get('clip_in', 0)))
    command = ['ffmpeg', '-v', 'error', '-ss', str(clip_in), '-i', path, '-an', '-vf',
               f'tpad=stop_mode=clone:stop_duration={seconds:.4f},fps={FPS},'
               f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1',
               '-t', f'{seconds:.4f}',
               '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    return subprocess.Popen(command, stdout=subprocess.PIPE)


def get_graphic(scenes, beat, t, fonts, cache):
    fps = cache['fps']

    def sample_at(frame):
        sample = frame / fps
        if sample not in cache['images']:
            image = scenes.draw_graphic(sample, beat, fonts)
            if not isinstance(image, Image.Image) or image.size != (W, H):
                raise SystemExit(f'beat {beat.get("id")}: draw_graphic must return a 1920x1080 PIL image')
            cache['images'][sample] = image.convert('RGB')
        return cache['images'][sample]

    position = t * fps
    first = math.floor(position)
    second = first + 1
    current = sample_at(first)
    following = sample_at(second)
    cache['images'] = {first / fps: current, second / fps: following}
    fraction = position - first
    if fraction > 0:
        return Image.blend(current, following, fraction)
    return current


def compose_graphic(kind, image, face, beat):
    if kind == 'graphic':
        return image.copy()
    if kind == 'split':
        canvas = background()
        face = face.resize((820, H), Image.Resampling.LANCZOS)
        graphic = image.resize((1060, H), Image.Resampling.LANCZOS)
        canvas.paste(face, (0, 0))
        canvas.paste(graphic, (860, 0))
        ImageDraw.Draw(canvas).rectangle((820, 0, 859, H), fill=YELLOW)
        return canvas
    canvas = image.copy()
    face = face.resize((560, 315), Image.Resampling.LANCZOS)
    x, y = int(beat.get('pip_x', 1210)), int(beat.get('pip_y', 540))
    canvas.paste(face, (x, y))
    ImageDraw.Draw(canvas).rectangle((x, y, x + face.width, y + face.height), outline=CHAR, width=8)
    return canvas


def apply_transition(image, beat, frame, previous_frame):
    transition = beat.get('transition_in')
    if transition == 'T2' and frame < 8:
        draw = ImageDraw.Draw(image)
        if frame < 4:
            width = W * (frame + 1) // 4
            draw.rectangle((0, 0, width, H), fill=YELLOW)
        else:
            left = W * (frame - 3) // 4
            draw.rectangle((left, 0, W, H), fill=YELLOW)
    elif transition == 'fade' and frame < 15:
        ratio = (frame + 1) / 15
        source = previous_frame or Image.new('RGB', image.size, CREAM)
        image = Image.blend(source, image, ratio)
    return image


def render_beat(beat, index, episode, work, clips, scenes, fonts, branding, graphic_fps,
                previous_frame, keep_last=True):
    start, end = float(beat['t0']), float(beat['t1'])
    frames = round((end - start) * FPS)
    output = os.path.join(work, f'beat_{index:04d}.mp4')
    kind = beat['type']
    video_kind = kind in ('face', 'split', 'pip')
    decoder, last_face = None, None
    if video_kind:
        selected = beat.get('clip')
        if selected is not None:
            clip_path = os.path.join(episode, os.path.basename(selected))
            if not os.path.isfile(clip_path):
                raise SystemExit(f'beat {beat.get("id")}: missing clip {selected}')
        else:
            clip_path = clips[beat.get('_clip_index', index % len(clips))]
        decoder = face_decoder(clip_path, beat, end - start)

    graphic_cache = {'fps': graphic_fps, 'images': {}}
    last_frame = None
    encoder = subprocess.Popen(
        ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
         '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', *ENC, output],
        stdin=subprocess.PIPE)
    try:
        for frame in range(frames):
            t = start + frame / FPS
            if video_kind:
                raw = decoder.stdout.read(W * H * 3)
                if len(raw) == W * H * 3:
                    last_face = Image.frombytes('RGB', (W, H), raw)
                if last_face is None:
                    raise SystemExit(f'beat {beat.get("id")}: no video frames from {clip_path}')
            if kind in ('graphic', 'split', 'pip'):
                image = get_graphic(scenes, beat, t, fonts, graphic_cache)
                image = compose_graphic(kind, image, last_face, beat) if kind != 'graphic' else image.copy()
            elif kind == 'face':
                image = last_face.copy()
            else:
                image = card_image(kind, beat, fonts)
            branding.draw(image, t)
            image = apply_transition(image, beat, frame, previous_frame)
            encoder.stdin.write(image.tobytes())
            if keep_last:
                last_frame = image
    finally:
        encoder.stdin.close()
    encoder_rc = encoder.wait()
    decoder_rc = decoder.wait() if decoder else 0
    if encoder_rc or decoder_rc:
        raise SystemExit(f'ffmpeg failed rendering beat {beat.get("id")}')
    return output, last_frame


def render_worker(job):
    beat, index, episode, work, clips, fonts, subs, burn_subs, graphic_fps = job
    scenes = load_scenes(episode, [beat])
    branding = Branding(fonts, subs, burn_subs)
    segment, _ = render_beat(beat, index, episode, work, clips, scenes,
                             fonts, branding, graphic_fps, None, keep_last=False)
    return segment


def make_chapters(plan, out):
    if 'chapters' not in plan:
        return None
    path = os.path.join(out, 'chapters.txt')
    lines = []
    for chapter in plan['chapters']:
        seconds = max(0, int(float(chapter['t']) + 0.5))
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        stamp = f'{hours}:{minutes:02d}:{seconds:02d}' if hours else f'{minutes:02d}:{seconds:02d}'
        lines.append(f'{stamp} {chapter["title"]}')
    with open(path, 'w', encoding='utf-8') as target:
        target.write('\n'.join(lines) + ('\n' if lines else ''))
    return path


def prepare_voice(voice, mode, work, payoffs=()):
    voice_wav = os.path.join(work, 'voice.wav')
    ff('-i', voice, '-ar', str(SR), '-ac', '1', voice_wav)
    if mode == 'reel':
        cutmap, speech = reel.tighten_audio(voice_wav, work, payoffs)
        voice_wav = os.path.join(work, 'voice_tight.wav')
    elif mode == 'gentle':
        cutmap, speech, voice_wav = gentle_audio(voice_wav, work)
    else:
        speech = duration(voice_wav)
        cutmap = [[0.0, speech, 0.0]]
    return voice_wav, cutmap, speech


def gentle_audio(source, work):
    """Trim only exceptionally long silences, preserving at least 1.5 seconds."""
    detect = subprocess.run(
        ['ffmpeg', '-hide_banner', '-i', source,
         '-af', 'silencedetect=noise=-40dB:d=2.5', '-f', 'null', '-'],
        capture_output=True, text=True, check=True)
    voice_duration = duration(source)
    silences, silence_start = [], None
    for line in detect.stderr.splitlines():
        start = re.search(r'silence_start:\s*([\d.]+)', line)
        end = re.search(r'silence_end:\s*([\d.]+)', line)
        if start:
            silence_start = float(start.group(1))
        if end and silence_start is not None:
            silences.append((silence_start, float(end.group(1))))
            silence_start = None
    cuts = []
    for start, end in silences:
        if end - start > 2.5:
            cut_start, cut_end = reel.q30(start + 0.75), reel.q30(end - 0.75)
            if cut_end - cut_start >= 0.1:
                cuts.append((cut_start, cut_end))
    keeps, position = [], 0.0
    for start, end in cuts:
        if start > position + 0.01:
            keeps.append((position, start))
        position = end
    if position < reel.q30(voice_duration) - 0.01:
        keeps.append((position, reel.q30(voice_duration)))
    if not cuts:
        cutmap = [[0.0, voice_duration, 0.0]]
        speech = voice_duration
        output = os.path.join(work, 'voice_gentle.wav')
        shutil.copyfile(source, output)
        return cutmap, speech, output

    cutmap, speech = [], 0.0
    for start, end in keeps:
        cutmap.append([round(start, 4), round(end, 4), round(speech, 4)])
        speech += end - start
    rate, raw = wf.read(source)
    if rate != SR:
        raise SystemExit(f'expected {SR} Hz course voice, got {rate} Hz')
    audio = raw.astype(np.float64) / 32768.0
    fade = int(0.012 * SR)
    chunks = []
    for index, (start, end, _post) in enumerate(cutmap):
        segment = audio[int(round(start * SR)):int(round(end * SR))].copy()
        if len(segment) > 2 * fade:
            if index:
                segment[:fade] *= np.linspace(0, 1, fade)
            if index < len(cutmap) - 1:
                segment[-fade:] *= np.linspace(1, 0, fade)
        chunks.append(segment)
    output = os.path.join(work, 'voice_gentle.wav')
    wf.write(output, SR, (np.clip(np.concatenate(chunks), -1, 1) * 32767).astype(np.int16))
    return cutmap, round(speech, 4), output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--episode', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--slug', required=True)
    parser.add_argument('--audio-mode', choices=('off', 'gentle', 'reel'))
    parser.add_argument('--burn-subs', choices=('true', 'false'))
    parser.add_argument('--use-bgm', default='true')
    args = parser.parse_args()
    episode, out = os.path.abspath(args.episode), os.path.abspath(args.out)
    work = os.path.join(out, 'work')
    os.makedirs(work, exist_ok=True)
    plan = load_plan(episode)
    inputs = plan.get('inputs') or {}
    voice = inputs.get('voice')
    if not voice or not os.path.isfile(os.path.join(episode, voice)):
        raise SystemExit(f'missing episode voice input: {voice or "inputs.voice"}')
    mode = args.audio_mode or plan.get('audio_mode', 'gentle')
    if mode not in ('off', 'gentle', 'reel'):
        raise SystemExit('audio_mode must be "off", "gentle", or "reel"')
    planned_burn = plan.get('burn_subs', False)
    if isinstance(planned_burn, str):
        if planned_burn.lower() not in ('true', 'false'):
            raise SystemExit('burn_subs must be a boolean')
        planned_burn = planned_burn.lower() == 'true'
    burn_subs = (args.burn_subs == 'true') if args.burn_subs is not None else bool(planned_burn)
    graphic_fps = int(plan.get('graphic_fps', 12))
    total = validate(plan, graphic_fps)
    clips = [os.path.join(episode, name) for name in inputs.get('clips', [])]
    for clip in clips:
        if not os.path.isfile(clip):
            raise SystemExit(f'missing episode clip: {os.path.basename(clip)}')
    timeline = plan['timeline']
    voice_wav, cutmap, speech = prepare_voice(
        os.path.join(episode, voice), mode, work, plan.get('payoff_starts', ()))
    subs = subtitle_file(episode, out, plan, mode, cutmap, speech, args.slug)
    srt_path = os.path.join(out, f'{args.slug}.srt')

    fonts, standins = tor_fonts.resolve(episode)
    for warning in standins:
        print(f'WARNING stand-in font: {warning}')
    for role, path in fonts.items():
        os.environ[tor_fonts.FONTS[role][0]] = path
    scenes = load_scenes(episode, timeline)
    branding = Branding(fonts, subs, burn_subs)
    render_jobs = []
    clip_index = 0
    for index, beat in enumerate(timeline):
        if beat['type'] in ('face', 'split', 'pip') and beat.get('clip') is None:
            beat = dict(beat, _clip_index=clip_index % len(clips))
            clip_index += 1
        render_jobs.append((beat, index, episode, work, clips, fonts, subs, burn_subs, graphic_fps))
    fade_indexes = {i for i, job in enumerate(render_jobs)
                    if job[0].get('transition_in') == 'fade'}
    ordered_indexes = fade_indexes | {i - 1 for i in fade_indexes if i > 0}
    parallel_indexes = [i for i in range(len(render_jobs)) if i not in ordered_indexes]
    segment_paths = [None] * len(render_jobs)
    if parallel_indexes:
        jobs = [render_jobs[i] for i in parallel_indexes]
        workers = min(2, len(jobs))
        with concurrent.futures.ProcessPoolExecutor(
                max_workers=workers, mp_context=multiprocessing.get_context('spawn')) as pool:
            for i, path in zip(parallel_indexes, pool.map(render_worker, jobs)):
                segment_paths[i] = path
    last_frames = {}
    for i in sorted(ordered_indexes):
        beat, index, _episode, _work, _clips, fonts, _subs, _burn, graphic_fps = render_jobs[i]
        previous_frame = last_frames.get(i - 1) if i in fade_indexes else None
        segment, last_frame = render_beat(
            beat, index, episode, work, clips, scenes, fonts, branding,
            graphic_fps, previous_frame)
        segment_paths[i] = segment

    concat = os.path.join(work, 'segments.txt')
    with open(concat, 'w', encoding='utf-8') as target:
        for path in segment_paths:
            target.write("file '{}'\n".format(path.replace("'", "'\\''")))
    video = os.path.join(work, 'video.mp4')
    ff('-f', 'concat', '-safe', '0', '-i', concat, '-c', 'copy', video)

    cues = [(float(cue['t']), cue['id']) for beat in timeline for cue in beat.get('sfx', [])]
    for beat in timeline:
        if beat.get('transition_in') == 'T2' and not any(
                abs(t - beat['t0']) < 0.2 and name == 'slab_swipe' for t, name in cues):
            cues.append((float(beat['t0']) - 0.13, 'slab_swipe'))
        if beat['type'] == 'endcard' and not any(
                abs(t - beat['t0']) < 0.2 and name == 'stamp_hit' for t, name in cues):
            cues.append((float(beat['t0']), 'stamp_hit'))
    bgm_name = inputs.get('bgm', 'BGM.mp3')
    bgm = os.path.join(episode, bgm_name) if args.use_bgm.lower() == 'true' and bgm_name else None
    if bgm and not os.path.isfile(bgm):
        print(f'WARNING {bgm_name} not found, rendering without music')
        bgm = None
    audio = reel.master_audio(voice_wav, cues, total, bgm, work)
    final = os.path.join(out, f'{args.slug}.mp4')
    ff('-i', video, '-i', audio, '-map', '0:v:0', '-map', '1:a:0',
       '-c:v', 'libx264', '-preset', 'medium', '-b:v', '12M', '-maxrate', '16M',
       '-bufsize', '24M', '-pix_fmt', 'yuv420p', '-r', str(FPS),
       '-c:a', 'aac', '-b:a', '192k', '-ar', str(SR), '-movflags', '+faststart', final)
    make_chapters(plan, out)
    print(f'wrote {final}')


if __name__ == '__main__':
    main()
