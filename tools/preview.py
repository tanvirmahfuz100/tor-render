#!/usr/bin/env python3
"""preview.py EPISODE_DIR REPO_DIR : check edit-plan.json, save preview.jpg of graphic beats."""
import importlib.util, json, os, sys
from PIL import Image

ep, repo = (os.path.abspath(p) for p in sys.argv[1:3])
sys.path[:0] = [ep, repo]
import tor_fonts

tl = json.load(open(f'{ep}/edit-plan.json'))['timeline']
bad, pos, run = [], 0, 0.0
for b in tl:
    if round(b['t0'] * 30) != pos or round(b['t1'] * 30) <= pos:
        bad.append(f"beat {b['id']}: not contiguous")
    pos = round(b['t1'] * 30)
    length = b['t1'] - b['t0']
    run = run + length if b['type'] == 'graphic' else 0
    if run > 25:
        bad.append(f"beat {b['id']}: over 25 s of graphics")
    if b['type'] == 'face' and length > 8:
        bad.append(f"beat {b['id']}: face beat over 8 s")
if tl[-1]['type'] != 'endcard':
    bad.append('last beat must be endcard')

shots = []
graphics = [b for b in tl if b['type'] == 'graphic']
if graphics:
    spec = importlib.util.spec_from_file_location('scenes', f'{ep}/scenes.py')
    scenes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scenes)
    fonts, standins = tor_fonts.resolve(ep)
    if standins:
        print('note: stand-in fonts, text widths may differ')
    for b in graphics:
        shots.append(scenes.draw_graphic(b['t1'] - 0.1, b, fonts).convert('RGB').resize((270, 480)))
if shots:
    cols = min(4, len(shots))
    sheet = Image.new('RGB', (cols * 280, ((len(shots) - 1) // cols + 1) * 490), 'black')
    for i, s in enumerate(shots):
        sheet.paste(s, (i % cols * 280, i // cols * 490))
    sheet.save(f'{ep}/preview.jpg', quality=80)
print('\n'.join(bad) or 'plan OK')
sys.exit(1 if bad else 0)
