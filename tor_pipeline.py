#!/usr/bin/env python3
"""TOR reel renderer.

Usage: tor_pipeline.py --episode DIR --out DIR --slug NAME [--use-bgm true|false]

DIR holds edit-plan.json, the clips and voice it names, scenes.py (draw_graphic),
a timestamp script (or ready-made subs.json) and optionally BGM.mp3.
All timeline times are seconds on the post-cut timeline.
"""
import argparse, importlib.util, json, os, re, subprocess, sys
import numpy as np
import scipy.io.wavfile as wf
from PIL import Image, ImageDraw, ImageFont

import sfx
import tor_fonts

HERE = os.path.dirname(os.path.abspath(__file__))
SR, FPS, W, H = 48000, 30, 1080, 1920
YELLOW, CHAR, WHITE = (0xFF, 0xD4, 0x00), (0x1A, 0x1A, 0x1A), (255, 255, 255)
ENC = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', '30']


def ff(*args):
    subprocess.run(['ffmpeg', '-y', '-v', 'error', *args], check=True)


def q30(t):
    return round(t * 30) / 30.0

def tighten_audio(src_mp3, work_dir, payoff_starts=()):
    p = subprocess.run(
        ['ffmpeg', '-hide_banner', '-i', src_mp3, '-af', 'silencedetect=noise=-35dB:d=0.1', '-f', 'null', '-'],
        capture_output=True, text=True, check=True
    )
    dur_p = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', src_mp3],
        capture_output=True, text=True, check=True
    )
    dur = float(dur_p.stdout.strip())
    silences, cur_s = [], None
    for line in p.stderr.splitlines():
        m1 = re.search(r'silence_start:\s*([\d.]+)', line)
        m2 = re.search(r'silence_end:\s*([\d.]+)', line)
        if m1: cur_s = float(m1.group(1))
        if m2 and cur_s is not None:
            silences.append((cur_s, float(m2.group(1))))
            cur_s = None

    cuts = []
    for s, e in silences:
        d = e - s
        if s < 0.05:
            kf = max(0.0, e - 0.35)
            if kf > 0.05: cuts.append((0.0, q30(kf)))
        elif e > dur - 0.1:
            rf = q30(s + 0.20)
            if rf < dur - 0.05: cuts.append((rf, q30(dur)))
        elif d > 0.35:
            is_po = any(abs(s - ps) < 0.15 for ps in payoff_starts)
            keep = 0.33 if is_po else (0.20 if d > 0.60 else 0.16)
            r0, r1 = q30(s + keep / 2), q30(e - keep / 2)
            if r1 - r0 >= 0.06: cuts.append((r0, r1))

    keeps, pos = [], 0.0
    for r0, r1 in sorted(cuts):
        if r0 > pos + 0.01: keeps.append((round(pos, 4), round(r0, 4)))
        pos = r1
    if pos < q30(dur) - 0.01: keeps.append((round(pos, 4), round(q30(dur), 4)))

    cutmap, ft = [], 0.0
    for a, b in keeps:
        cutmap.append([a, b, round(ft, 4)])
        ft += (b - a)
    json.dump(cutmap, open(f'{work_dir}/cutmap.json', 'w'), indent=2)

    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', src_mp3, '-ar', str(SR), '-ac', '1', f'{work_dir}/src_48k.wav'], check=True)
    _, raw = wf.read(f'{work_dir}/src_48k.wav')
    raw_f = raw.astype(np.float64) / 32768.0
    fade_n = int(0.012 * SR)
    chunks = []
    for idx, (a, b, _) in enumerate(cutmap):
        seg = raw_f[int(round(a * SR)):int(round(b * SR))].copy()
        if len(seg) > 2 * fade_n:
            if idx > 0: seg[:fade_n] *= np.linspace(0, 1, fade_n)
            if idx < len(cutmap) - 1: seg[-fade_n:] *= np.linspace(1, 0, fade_n)
        chunks.append(seg)
    voice_tight = np.concatenate(chunks)
    wf.write(f'{work_dir}/voice_tight.wav', SR, (np.clip(voice_tight, -1, 1) * 32767).astype(np.int16))
    return cutmap, round(ft, 4)

def build_face_track(clips, cutmap, work):
    """CFR 30 fps + cover-crop every clip, join them, then cut with the frame-aligned cutmap."""
    parts = []
    for i, src in enumerate(clips):
        out = f'{work}/norm_{i}.mp4'
        ff('-i', src, '-an', '-vf',
           f'fps=30,setpts=PTS-STARTPTS,scale={W}:{H}:force_original_aspect_ratio=increase,'
           f'crop={W}:{H},setsar=1,format=yuv420p', *ENC, out)
        parts.append(out)
    inputs = [x for p in parts for x in ('-i', p)]
    n = len(cutmap)
    graph = ''.join(f'[{i}:v]' for i in range(len(parts))) + f'concat=n={len(parts)}:v=1:a=0,split={n}'
    graph += ''.join(f'[s{i}]' for i in range(n)) + ';'
    graph += ''.join(f'[s{i}]trim=start_frame={round(a*FPS)}:end_frame={round(b*FPS)},setpts=PTS-STARTPTS[c{i}];'
                     for i, (a, b, _) in enumerate(cutmap))
    graph += ''.join(f'[c{i}]' for i in range(n)) + f'concat=n={n}:v=1:a=0[out]'
    out = f'{work}/face.mp4'
    ff(*inputs, '-filter_complex', graph, '-map', '[out]', *ENC, out)
    return out


def crop_filter(framing, face_xy):
    """Zoomed cover-crop that moves the eyes toward (517, 640). 100% leaves the frame as is."""
    z = max(1.0, float(str(framing or '100').rstrip('%')) / 100)
    cw, ch = int(round(W / z / 2)) * 2, int(round(H / z / 2)) * 2
    x = max(0, min(W - cw, int(round(face_xy[0] - 517 / z))))
    y = max(0, min(H - ch, int(round(face_xy[1] - 640 / z))))
    return f'crop={cw}:{ch}:{x}:{y},scale={W}:{H}:flags=lanczos'


class Overlay:
    def __init__(self, fonts, subs):
        self.fonts, self.subs = fonts, subs
        self.logo = Image.open(f'{HERE}/assets/brand/tor.png').convert('RGBA')

    def font(self, role, size):
        return ImageFont.truetype(self.fonts[role], size)

    def brand(self, im, t):
        logo = self.logo.resize((110, 110), Image.LANCZOS)
        im.paste(logo, (820, 240), logo)
        text = next((s for a, b, s in self.subs if a <= t < b), None)
        if not text:
            return
        d, size = ImageDraw.Draw(im), 48
        while size > 30 and d.textlength(text, font=self.font('subtitle', size)) > 790:
            size -= 2
        f = self.font('subtitle', size)
        half = d.textlength(text, font=f) / 2 + 24
        d.rectangle([540 - half, 1316, 540 + half, 1400], fill=CHAR)
        d.text((540, 1358), text, font=f, fill=WHITE, anchor='mm')

    def endcard(self, t):
        im = Image.new('RGB', (W, H), YELLOW)
        d = ImageDraw.Draw(im)
        logo = self.logo.resize((330, 330), Image.LANCZOS)
        im.paste(logo, (375, 560), logo)
        f, title = self.font('black', 58), 'THEORY OF READABILITY'
        while d.textlength(title, font=f) > 840:
            f = self.font('black', f.size - 2)
        d.text((540, 980), title, font=f, fill=CHAR, anchor='mm')
        half = d.textlength(title, font=f) / 2
        d.line([(540 - half, 1025), (540 + half, 1025)], fill=CHAR, width=4)
        d.text((540, 1100), 'Follow for more', font=self.font('italic', 42), fill=CHAR, anchor='mm')
        return im


def wipe(im, offset):
    """T2 slab: offset is frames from the cut, -4..3."""
    d = ImageDraw.Draw(im)
    if offset < 0:
        d.rectangle([0, 0, W * (offset + 4) // 4, H], fill=YELLOW)
    else:
        d.rectangle([W * offset // 4, 0, W, H], fill=YELLOW)


def render_segment(beat, span, face, scenes, overlay, wipes, face_xy, out):
    f0, f1 = span
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                            '-s', f'{W}x{H}', '-r', '30', '-i', '-', *ENC, out], stdin=subprocess.PIPE)
    dec = None
    if beat['type'] == 'face':
        vf = f'trim=start_frame={f0}:end_frame={f1},setpts=PTS-STARTPTS,' + crop_filter(beat.get('framing'), face_xy)
        dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', face, '-vf', vf, '-f', 'rawvideo',
                                '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    last = None
    for n in range(f0, f1):
        t = n / FPS
        if dec:
            raw = dec.stdout.read(W * H * 3)
            if len(raw) == W * H * 3:
                last = raw
            if last is None:
                raise SystemExit(f'beat {beat.get("id")}: no face footage at {t:.2f}s')
            im = Image.frombytes('RGB', (W, H), last)
            overlay.brand(im, t)
        elif beat['type'] == 'graphic':
            im = scenes.draw_graphic(round(t * 12) / 12, beat, overlay.fonts).convert('RGB')
            if im.size != (W, H):
                raise SystemExit('draw_graphic must return a 1080x1920 image')
            overlay.brand(im, t)
        else:
            im = overlay.endcard(t)
        for cut in wipes:
            if -4 <= n - cut < 4:
                wipe(im, n - cut)
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    if enc.wait() or (dec and dec.wait()):
        raise SystemExit(f'ffmpeg failed on beat {beat.get("id")}')


def loudness(path):
    log = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'ebur128=peak=true',
                          '-f', 'null', '-'], capture_output=True, text=True, check=True).stderr
    log = log[log.rindex('Summary:'):]
    i = float(re.search(r'I:\s*(-?[\d.]+) LUFS', log).group(1))
    tp = float(re.search(r'Peak:\s*(-?[\d.]+) dBFS', log).group(1))
    return i, tp


def master_audio(voice_wav, cues, total, bgm, work):
    _, v = wf.read(voice_wav)
    voice = v.astype(np.float64) / 32768.0
    peak = np.max(np.abs(voice)) or 1.0
    levels = json.load(open(f'{HERE}/assets/sfx/MANIFEST.json'))['files']
    mix = np.zeros(int(round(total * SR)))
    mix[:len(voice)] += voice[:len(mix)]
    for t, name in cues:
        if name not in sfx.GEN:
            print(f'WARNING unknown SFX "{name}" skipped')
            continue
        s = sfx.make(name) * peak * 10 ** (levels[name]['rel_db'] / 20)
        i = int(max(0, t) * SR)
        mix[i:i + len(s)] += s[:max(0, len(mix) - i)]
    dry = f'{work}/mix_dry.wav'
    wf.write(dry, SR, (np.clip(mix, -1, 1) * 32767).astype(np.int16))
    raw = dry
    if bgm:
        gain = loudness(voice_wav)[0] - 26 - loudness(bgm)[0]  # bed 26 dB under voice
        raw = f'{work}/mix_bgm.wav'
        ff('-i', dry, '-stream_loop', '-1', '-i', bgm, '-filter_complex',
           f'[0:a]aformat=channel_layouts=stereo,asplit=2[v][key];'
           f'[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total},volume={gain:.2f}dB,'
           f'afade=t=in:d=1.6,afade=t=out:st={max(0, total - 2):.3f}:d=2[m];'
           f'[m][key]sidechaincompress=threshold=0.02:ratio=2:attack=25:release=450[duck];'
           f'[v][duck]amix=inputs=2:normalize=0:duration=first', '-ar', '48000', raw)
    out, gain = f'{work}/master.wav', -14 - loudness(raw)[0]
    for _ in range(5):
        ff('-i', raw, '-af', f'acompressor=threshold=-20dB:ratio=3:attack=4:release=90,'
           f'volume={gain + 3:.2f}dB,alimiter=limit=0.75:attack=3:release=60:level=false',
           '-ar', '48000', '-ac', '2', out)
        i, _tp = loudness(out)
        if abs(i + 14) <= 0.5:
            break
        gain += -14 - i
    return out


def validate(timeline, speech):
    if not timeline or timeline[-1]['type'] != 'endcard':
        raise SystemExit('timeline must end with an endcard beat')
    pos = 0
    for b in timeline:
        if b['type'] not in ('face', 'graphic', 'endcard'):
            raise SystemExit(f'unknown beat type: {b["type"]}')
        if round(b['t0'] * FPS) != pos or round(b['t1'] * FPS) <= pos:
            raise SystemExit(f'beat {b.get("id")}: beats must be contiguous from 0 with t1 > t0')
        pos = round(b['t1'] * FPS)
    end_start = timeline[-1]['t0']
    if speech > end_start + 0.05:
        raise SystemExit(f'speech ends at {speech:.2f}s but the end card starts at {end_start:.2f}s')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--episode', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--slug', required=True)
    ap.add_argument('--use-bgm', default='true')
    a = ap.parse_args()
    ep, out = os.path.abspath(a.episode), os.path.abspath(a.out)
    work = f'{out}/work'
    os.makedirs(work, exist_ok=True)
    plan = json.load(open(f'{ep}/edit-plan.json'))

    def need(name):
        path = os.path.join(ep, name)
        if not os.path.isfile(path):
            raise SystemExit(f'missing episode input: {name}')
        return path

    payoffs = plan.get('payoff_starts', [])
    cutmap, speech = tighten_audio(need(plan['inputs']['voice']), work, payoffs)
    print(f'speech after cuts: {speech:.2f}s')
    timeline = plan['timeline']
    validate(timeline, speech)
    total = timeline[-1]['t1']

    subs_path = f'{out}/subs.json'
    script = plan['inputs'].get('script')
    if script and os.path.isfile(f'{ep}/{script}'):
        subprocess.run([sys.executable, f'{HERE}/scripts/chunk_subtitles.py', need(script), '--out', subs_path,
                        '--map', f'{work}/cutmap.json'], check=True)
        subs = json.load(open(subs_path))
    else:
        subs = json.load(open(need('subs.json')))
        json.dump(subs, open(subs_path, 'w'), ensure_ascii=False)

    fonts, standins = tor_fonts.resolve(ep)
    for s in standins:
        print(f'WARNING stand-in font: {s}')
    for role, path in fonts.items():
        os.environ[tor_fonts.FONTS[role][0]] = path

    scenes = None
    if any(b['type'] == 'graphic' for b in timeline):
        path = f'{ep}/scenes.py'
        if not os.path.isfile(path):
            path = f'{HERE}/templates/default_scenes.py'
        spec = importlib.util.spec_from_file_location('scenes', path)
        scenes = importlib.util.module_from_spec(spec)
        sys.path.insert(0, ep)
        spec.loader.exec_module(scenes)

    face = None
    if any(b['type'] == 'face' for b in timeline):
        face = build_face_track([need(c) for c in plan['inputs']['clips']], cutmap, work)

    overlay = Overlay(fonts, subs)
    wipes = [round(b['t0'] * FPS) for b in timeline if b.get('transition_in') == 'T2']
    segments = []
    for i, beat in enumerate(timeline):
        seg = f'{work}/seg_{i:03d}.mp4'
        render_segment(beat, (round(beat['t0'] * FPS), round(beat['t1'] * FPS)), face, scenes, overlay,
                       wipes, plan.get('face_center', [450, 800]), seg)
        segments.append(seg)

    cues = [(c['t'], c['id']) for b in timeline for c in b.get('sfx', [])]
    for b in timeline:
        if b.get('transition_in') == 'T2' and not any(abs(t - b['t0']) < 0.2 and n == 'slab_swipe' for t, n in cues):
            cues.append((b['t0'] - 0.13, 'slab_swipe'))
    end = timeline[-1]['t0']
    if not any(abs(t - end) < 0.2 and n == 'stamp_hit' for t, n in cues):
        cues.append((end, 'stamp_hit'))

    bgm = f'{ep}/BGM.mp3'
    if a.use_bgm.lower() != 'true':
        bgm = None
    elif not os.path.isfile(bgm):
        print('WARNING BGM.mp3 not found, rendering without music')
        bgm = None
    audio = master_audio(f'{work}/voice_tight.wav', cues, total, bgm, work)

    inputs = [x for s in segments for x in ('-i', s)]
    n = len(segments)
    graph = ''.join(f'[{i}:v]' for i in range(n)) + f'concat=n={n}:v=1:a=0[v]'
    final = f'{out}/{a.slug}.mp4'
    ff(*inputs, '-i', audio, '-filter_complex', graph, '-map', '[v]', '-map', f'{n}:a',
       '-c:v', 'libx264', '-preset', 'medium', '-b:v', '10M', '-maxrate', '12M', '-bufsize', '20M',
       '-pix_fmt', 'yuv420p', '-r', '30', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
       '-movflags', '+faststart', final)

    plan.update(cutmap=cutmap, total=total, subtitles='subs.json')
    json.dump(plan, open(f'{out}/edit-plan.json', 'w'), indent=2)
    print(f'wrote {final}')


if __name__ == '__main__':
    main()
