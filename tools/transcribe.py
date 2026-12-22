#!/usr/bin/env python3
"""transcribe.py AUDIO [OUT=script.txt] : English speech -> 'MM:SS.mmm phrase' lines (source times)."""
import os, subprocess, sys, tarfile, urllib.request
import numpy as np

try:
    import sherpa_onnx
except ImportError:
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'sherpa-onnx', '--break-system-packages'], check=True)
    import sherpa_onnx

NAME = 'sherpa-onnx-zipformer-gigaspeech-2023-12-12'
if not os.path.isdir(f'/tmp/{NAME}'):
    urllib.request.urlretrieve('https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/'
                               f'{NAME}.tar.bz2', '/tmp/asr.tar.bz2')
    with tarfile.open('/tmp/asr.tar.bz2') as t:
        t.extractall('/tmp')


def model(part):
    found = sorted(f for f in os.listdir(f'/tmp/{NAME}') if f.startswith(part) and f.endswith('.onnx'))
    return f'/tmp/{NAME}/' + next((f for f in found if 'int8' not in f), found[0])


rec = sherpa_onnx.OfflineRecognizer.from_transducer(
    encoder=model('encoder'), decoder=model('decoder'), joiner=model('joiner'),
    tokens=f'/tmp/{NAME}/tokens.txt', decoding_method='greedy_search')
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', sys.argv[1], '-ac', '1', '-ar', '16000', '-f', 's16le', '-'],
                     capture_output=True, check=True).stdout
audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768

words, start = [], 0  # [time, word]
while start < len(audio):
    end = min(len(audio), start + 25 * 16000)
    if end < len(audio):  # cut the window at the quietest point of its last 5 s
        tail = audio[end - 80000:end]
        end = end - 80000 + 1600 * int(np.argmin([np.abs(tail[i:i + 1600]).mean() for i in range(0, 80000, 1600)]))
    s = rec.create_stream()
    s.accept_waveform(16000, audio[start:end])
    rec.decode_stream(s)
    for tok, t in zip(s.result.tokens, s.result.timestamps):
        new = tok[:1] in (' ', '\u2581') or not words
        tok = tok.replace('\u2581', '').strip()
        if new:
            words.append([start / 16000 + t, tok])
        else:
            words[-1][1] += tok
    start = end

lines, cur = [], []
for i, (t, w) in enumerate(words):
    cur.append((t, w))
    if len(cur) >= 8 or i + 1 == len(words) or words[i + 1][0] - t > 0.7:
        t0 = cur[0][0]
        lines.append(f"{int(t0 // 60):02d}:{t0 % 60:06.3f} {' '.join(x[1] for x in cur).lower()}")
        cur = []
out = sys.argv[2] if len(sys.argv) > 2 else 'script.txt'
open(out, 'w').write('\n'.join(lines) + '\n')
print('\n'.join(lines))
