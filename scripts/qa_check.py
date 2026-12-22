#!/usr/bin/env python3
"""TOR QA gate. Usage: qa_check.py final.mp4 [--sheet sheet.jpg]
Checks format, loudness, true peak, black frames, frozen stretches; builds a contact sheet.
Exit code 1 if any hard check fails."""
import subprocess, json, re, sys, argparse

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)

ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('--sheet', default='qa_sheet.jpg')
a = ap.parse_args(); v = a.video
fails, warns = [], []

p = json.loads(run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', v]).stdout)
vs = next(s for s in p['streams'] if s['codec_type'] == 'video')
au = next((s for s in p['streams'] if s['codec_type'] == 'audio'), None)
num, den = map(int, vs['r_frame_rate'].split('/')); fps = num / den
dur = float(p['format']['duration']); mbps = int(p['format'].get('bit_rate', 0)) / 1e6

def chk(ok, msg, hard=True):
    (fails if hard else warns).append(msg) if not ok else None

chk((vs['width'], vs['height']) == (1080, 1920), 'size %sx%s (need 1080x1920)' % (vs['width'], vs['height']))
chk(abs(fps - 30) < 0.01, 'fps %.2f (need 30)' % fps)
chk(vs['codec_name'] == 'h264', 'codec %s (need h264)' % vs['codec_name'])
chk(vs.get('pix_fmt') == 'yuv420p', 'pix_fmt %s (need yuv420p)' % vs.get('pix_fmt'))
chk(mbps >= 8, 'bitrate %.1f Mbps (target >= 8)' % mbps, hard=False)
chk(30 <= dur <= 95, 'duration %.1fs (target 30-90s)' % dur, hard=False)
chk(au is not None, 'no audio stream')

lufs = tp = None
if au:
    out = run(['ffmpeg', '-hide_banner', '-nostats', '-i', v, '-af', 'ebur128=peak=true', '-f', 'null', '-']).stderr
    m = re.search(r'Integrated loudness:\s*I:\s*(-?[\d.]+) LUFS', out); lufs = float(m.group(1)) if m else None
    m = re.search(r'True peak:\s*Peak:\s*(-?[\d.]+) dBFS', out); tp = float(m.group(1)) if m else None
    if lufs is not None: chk(abs(lufs + 14) <= 1.5, 'loudness %.1f LUFS (target -14 +/-1.5)' % lufs)
    if tp is not None: chk(tp <= -1.0, 'true peak %.1f dBTP (need <= -1.0)' % tp)
    chk(int(au.get('sample_rate', 0)) == 48000, 'sample rate %s (target 48000)' % au.get('sample_rate'), hard=False)

# black frames
bl = run(['ffmpeg', '-hide_banner', '-i', v, '-vf', 'blackdetect=d=0.15:pix_th=0.04', '-an', '-f', 'null', '-']).stderr
blacks = re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', bl)
for s, e in blacks:
    warns.append('black frames %.2f-%.2fs' % (float(s), float(e)))
# frozen / static stretches > 3 s (law 5). Allow 4 s on payoff -> warn at 3, fail at 4.5
fz = run(['ffmpeg', '-hide_banner', '-i', v, '-vf', 'freezedetect=n=-55dB:d=3', '-an', '-f', 'null', '-']).stderr
starts = [float(x) for x in re.findall(r'freeze_start: ([\d.]+)', fz)]
durs = [float(x) for x in re.findall(r'freeze_duration: ([\d.]+)', fz)]
for s, d in zip(starts, durs):
    (fails if d > 4.5 else warns).append('static for %.1fs starting %.1fs (change something every 2.5s; payoff hold <= 4s)' % (d, s))

# contact sheet: first 8 s denser, then every 3 s
n = max(1, int(dur // 3))
cols = 6; rows = (n + cols - 1) // cols
run(['ffmpeg', '-v', 'error', '-y', '-i', v, '-vf', 'fps=1/3,scale=216:-1,tile=%dx%d' % (cols, rows), '-frames:v', '1', a.sheet])

print('FILE  %s' % v)
print('INFO  %dx%d  %.2f fps  %.1fs  %.1f Mbps  loudness %s LUFS  TP %s dBTP' %
      (vs['width'], vs['height'], fps, dur, mbps, lufs, tp))
for w in warns: print('WARN ', w)
for f in fails: print('FAIL ', f)
print('SHEET %s (1 frame / 3 s) -> check safe zones, text budget, face rhythm by eye' % a.sheet)
print('RESULT', 'FAIL' if fails else 'PASS')
sys.exit(1 if fails else 0)
