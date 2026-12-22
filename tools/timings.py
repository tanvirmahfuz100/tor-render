#!/usr/bin/env python3
"""timings.py VOICE SCRIPT REPO : print speech length and each phrase's POST-CUT start."""
import os, sys, tempfile
voice, script, repo = sys.argv[1:4]
sys.path[:0] = [os.path.abspath(repo), os.path.abspath(repo) + '/scripts']
import tor_pipeline as tp
from chunk_subtitles import parse

cutmap, speech = tp.tighten_audio(voice, tempfile.mkdtemp())
for s, _, text in parse(script)[0]:
    post = next((f + max(0, s - a) for a, b, f in cutmap if s <= b), speech)
    print(f'{post:6.2f} (source {s:.2f})  {text}')
print(f'speech ends {speech:.2f}: end card must start at or after this')
