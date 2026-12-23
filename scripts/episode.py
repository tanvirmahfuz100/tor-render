#!/usr/bin/env python3
"""Episode steps before rendering.

merge --folder-id ID --slug NAME           join the raw clips' audio into output/merge.mp3
plan  --folder-id ID --slug NAME [--notes] ask Gemini for edits, write edit-plan.json + subs.json
"""
import argparse, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, 'scripts')]

import drive_sync
import tor_pipeline as tp
from chunk_subtitles import chunk, words_from_phrases

VIDEO = ('.mp4', '.mov', '.m4v', '.mkv', '.webm')
AUDIO = ('.wav', '.mp3', '.m4a', '.aac', '.flac')


def clip_names(names, slug):
    """Raw clips in natural order (clip2 before clip10), leaving out rendered reels."""
    clips = [n for n in names if n.lower().endswith(VIDEO)
             and os.path.splitext(n)[0] != slug and not n.upper().startswith('TOR-')]
    return sorted(clips, key=lambda n: [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', n)])


def duration(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of',
                        'default=nw=1:nk=1', path], capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def merge_audio(paths, work, out_mp3):
    """Give every clip's audio exactly the length the renderer gives its video, then join."""
    parts = []
    for i, src in enumerate(paths):
        log = subprocess.run(['ffmpeg', '-hide_banner', '-i', src, '-an', '-vf', 'fps=30,setpts=PTS-STARTPTS',
                              '-f', 'null', '-'], capture_output=True, text=True, check=True).stderr
        frames = int(re.findall(r'frame=\s*(\d+)', log)[-1])
        part = f'{work}/a_{i:03d}.wav'
        tp.ff('-i', src, '-vn', '-af', f'aresample=48000:async=1:first_pts=0,apad,atrim=end_sample={frames * 1600}',
              '-ac', '1', part)
        parts.append(part)
        print(f'{i + 1}. {os.path.basename(src)}  {frames / 30:.2f}s')
    with open(f'{work}/list.txt', 'w') as fh:
        fh.writelines(f"file '{p}'\n" for p in parts)
    tp.ff('-f', 'concat', '-safe', '0', '-i', f'{work}/list.txt', '-c:a', 'libmp3lame', '-b:a', '192k', out_mp3)


PROMPT = """You are editing a vertical Theory of Readability reel. Listen to the voice track.
It is {speech:.2f} seconds long. Return JSON only:
{{"phrases": [{{"start": 0.0, "text": "exact words spoken"}}],
  "beats": [{{"start": 0.0, "type": "face", "framing": "100%"}},
            {{"start": 4.2, "type": "graphic", "kicker": "TOPIC", "hero": "up to 6 words"}}]}}
Rules: times are seconds. phrases cover all speech in order, in the language spoken, never translated.
The first beat is a face beat at 0. Face beats last at most 8 s, framing is 100% or 112%.
The first graphic starts between 2.5 and 6 s. Do not add an end card.
Extra notes from the editor: {notes}"""


def build_plan(answer, speech, clips, voice):
    """Turn Gemini's answer into a plan and subtitles the renderer will accept."""
    q = tp.q30
    phrases = sorted((float(p['start']), p['text'].strip()) for p in answer['phrases']
                     if p.get('text', '').strip() and 0 <= float(p['start']) < speech)
    if not phrases:
        raise SystemExit('Gemini returned no usable phrases')
    subs = chunk(words_from_phrases([(s, None, t) for s, t in phrases], speech))

    beats = {}
    for b in answer['beats']:
        t = q(float(b['start']))
        if b.get('type') in ('face', 'graphic') and 0 <= t < speech - 0.5:
            beats[t] = b
    starts = sorted(beats)
    if not starts or starts[0] > 0.5:
        beats[0.0] = {'type': 'face'}
    elif starts[0] > 0:
        beats[0.0] = beats.pop(starts[0])
    starts = sorted(beats)

    end = q(speech + 0.2)
    timeline = []
    for i, t0 in enumerate(starts):
        b = beats[t0]
        item = {'id': i + 1, 'type': b['type'], 't0': t0, 't1': starts[i + 1] if i + 1 < len(starts) else end}
        if b['type'] == 'face':
            item['framing'] = b.get('framing') if b.get('framing') in ('100%', '112%') else '100%'
        else:
            item.update(kicker=str(b.get('kicker', '')), hero=str(b.get('hero', '')), transition_in='T2')
        timeline.append(item)
    timeline.append({'id': 99, 'type': 'endcard', 't0': end, 't1': q(end + 2.5), 'transition_in': 'T2'})
    tp.validate(timeline, speech)
    return {'inputs': {'clips': clips, 'voice': voice}, 'timeline': timeline}, subs


def ask_gemini(audio, speech, notes):
    from google import genai
    if not os.environ.get('GEMINI_API_KEY'):
        sys.exit('GEMINI_API_KEY is not set')
    client = genai.Client()
    f = client.files.upload(file=audio)
    try:
        while f.state and f.state.name == 'PROCESSING':
            time.sleep(3)
            f = client.files.get(name=f.name)
        r = client.models.generate_content(
            model=os.environ.get('GEMINI_MODEL') or 'gemini-3.8-flash',
            contents=[PROMPT.format(speech=speech, notes=notes or 'none'), f],
            config={'response_mime_type': 'application/json'})
        return json.loads(r.text)
    finally:
        client.files.delete(name=f.name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['merge', 'plan'])
    ap.add_argument('--folder-id', required=True, type=drive_sync.parse_folder_id)
    ap.add_argument('--slug', required=True)
    ap.add_argument('--notes', default='')
    a = ap.parse_args()
    src, out, work = (os.path.abspath(d) for d in ('episode', 'output', 'output/work'))
    for d in (src, work):
        os.makedirs(d, exist_ok=True)
    svc = drive_sync.service()
    files = drive_sync.listing(svc, a.folder_id)
    clips = clip_names(files, a.slug)
    if not clips:
        sys.exit('no video clips found in the folder')

    if a.cmd == 'merge':
        for n in clips:
            drive_sync.download(svc, files[n], src)
        merge_audio([f'{src}/{n}' for n in clips], work, f'{out}/merge.mp3')
        return

    # listing is newest first, so this takes the latest upload
    voice = next((n for n in files if 'enhanced' in n.lower() and n.lower().endswith(AUDIO)), None)
    if not voice:
        sys.exit('upload the Adobe Podcast file first; its name must contain "enhanced"')
    drive_sync.download(svc, files[voice], src)
    if 'merge.mp3' in files:
        drive_sync.download(svc, files['merge.mp3'], src)
        if os.path.getsize(f'{src}/merge.mp3'):
            gap = duration(f'{src}/{voice}') - duration(f'{src}/merge.mp3')
            if abs(gap) > 0.3:
                sys.exit(f'{voice} differs from merge.mp3 by {gap:+.2f}s, so lips would drift. Re-export it.')
    # Gemini hears the audio with pauses already cut, so its times match the final reel.
    _, speech = tp.tighten_audio(f'{src}/{voice}', work)
    answer = ask_gemini(f'{work}/voice_tight.wav', speech, a.notes)
    plan, subs = build_plan(answer, speech, clips, voice)
    json.dump(plan, open(f'{out}/edit-plan.json', 'w'), indent=2, ensure_ascii=False)
    json.dump(subs, open(f'{out}/subs.json', 'w'), ensure_ascii=False)
    print(f'{len(plan["timeline"])} beats, {len(subs)} subtitles, voice={voice}')


if __name__ == '__main__':
    main()
