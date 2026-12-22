#!/usr/bin/env python3
"""TOR subtitle chunker.
Input : phrase-timestamp text, SRT/VTT, or word-level JSON (see templates/script-format.md)
Output: subs.json  -> [[start, end, "text"], ...]   (same shape as SUBS in the scene files)
        subs.srt   -> for external players
Rules (VIDEO-GENERATION-GUIDE.md §7): 2-5 words, <=26 chars, 0.5-2.6 s, single line.
Usage : chunk_subtitles.py script.txt --out subs.json [--end 60.0] [--map cutmap.json]
"""
import re, sys, json, argparse

MAXC, MAXW, MINH, MAXH = 26, 5, 0.5, 2.6
WEAK = {'a','an','the','of','to','in','on','at','for','and','or','but','how','is','are','was','with','that','it','its','your','my','our','their','this','these','those','by','as','from','than','then','so','if','when','while','every','one'}

def ts(s):
    s = s.strip().strip('[]').replace(',', '.')
    p = s.split(':')
    return sum(float(x) * 60 ** i for i, x in enumerate(reversed(p)))

def parse(path):
    raw = open(path, encoding='utf-8').read()
    if path.endswith('.json'):
        d = json.loads(raw)
        return [(w['word'], float(w['start']), float(w['end'])) for w in d], True
    phr = []
    if '-->' in raw:  # srt / vtt
        for blk in re.split(r'\n\s*\n', raw):
            m = re.search(r'([\d:.,]+)\s*-->\s*([\d:.,]+)\s*\n(.+)', blk, re.S)
            if m:
                phr.append((ts(m.group(1)), ts(m.group(2)), ' '.join(m.group(3).split())))
        return phr, False
    for ln in raw.splitlines():
        m = re.match(r'\s*\[?(\d+(?::\d+){0,2}(?:[.,]\d+)?)\]?\s+(.+)', ln)
        if m:
            phr.append([ts(m.group(1)), None, m.group(2).strip()])
    return phr, False

def apply_map(t, cmap):
    for a, b, f in cmap:
        if a <= t <= b:
            return f + (t - a)
    return None  # removed by a cut

def words_from_phrases(phr, end):
    out = []
    for i, (s, e, txt) in enumerate(phr):
        e = e if e is not None else (phr[i + 1][0] if i + 1 < len(phr) else end)
        ws = txt.split()
        tot = sum(len(w) + 1 for w in ws)
        t = s
        for w in ws:
            d = (e - s) * (len(w) + 1) / tot
            out.append((w, t, t + d)); t += d
    return out

def chunk(words):
    chunks, cur = [], []
    def flush():
        if cur:
            chunks.append([cur[0][1], cur[-1][2], ' '.join(w[0] for w in cur)])
            cur.clear()
    for w in words:
        text = ' '.join(x[0] for x in cur + [w])
        dur = w[2] - (cur[0][1] if cur else w[1])
        if cur and (len(text) > MAXC or len(cur) >= MAXW or dur > MAXH):
            carry = []
            while len(cur) > 1 and cur[-1][0].lower().strip(".,?!;:'\"") in WEAK:
                carry.insert(0, cur.pop())
            flush()
            cur.extend(carry)
        cur.append(w)
        if re.search(r'[.?!]$', w[0]):
            flush()
        elif re.search(r',$', w[0]) and len(cur) >= 3:
            flush()
    flush()
    # merge orphans (single short word) into previous when it fits
    i = 1
    while i < len(chunks):
        if len(chunks[i][2].split()) == 1 and len(chunks[i][2]) < 6 and \
           len(chunks[i - 1][2]) + 1 + len(chunks[i][2]) <= MAXC and len(chunks[i-1][2].split()) < MAXW:
            chunks[i - 1][1] = chunks[i][1]; chunks[i - 1][2] += ' ' + chunks[i][2]; del chunks[i]
        else:
            i += 1
    # timing: min hold, no overlaps, tiny tail
    for i, c in enumerate(chunks):
        nxt = chunks[i + 1][0] if i + 1 < len(chunks) else None
        c[1] = min(c[1] + 0.08, nxt) if nxt else c[1] + 0.08
        if c[1] - c[0] < MINH:
            c[1] = min(c[0] + MINH, nxt) if nxt else c[0] + MINH
    return [[round(a, 2), round(b, 2), t] for a, b, t in chunks]

def srt(chunks):
    def f(t):
        h, r = divmod(t, 3600); m, s = divmod(r, 60)
        return ('%02d:%02d:%06.3f' % (h, m, s)).replace('.', ',')
    return '\n'.join('%d\n%s --> %s\n%s\n' % (i + 1, f(a), f(b), t) for i, (a, b, t) in enumerate(chunks))

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('script'); ap.add_argument('--out', default='subs.json')
    ap.add_argument('--end', type=float, default=None); ap.add_argument('--map')
    a = ap.parse_args()
    data, is_words = parse(a.script)
    if is_words:
        words = data
    else:
        end = a.end if a.end else (max(p[0] for p in data) + 2.0 if data else 2.0)
        if data and isinstance(data[0], tuple):  # srt/vtt with explicit ends
            data = [[s, e, t] for s, e, t in data]
        words = words_from_phrases(data, end)
        print('NOTE: phrase-level timing -> word times interpolated by character count.', file=sys.stderr)
    if a.map:
        cm = json.load(open(a.map)); mapped = []
        for w, s, e in words:
            ms, me = apply_map(s, cm), apply_map(e, cm)
            if ms is not None and me is not None:
                mapped.append((w, ms, me))
        words = mapped
    ch = chunk(words)
    json.dump(ch, open(a.out, 'w'), ensure_ascii=False)
    open(a.out.rsplit('.', 1)[0] + '.srt', 'w', encoding='utf-8').write(srt(ch))
    bad = [c for c in ch if len(c[2]) > MAXC]
    print('%d chunks -> %s%s' % (len(ch), a.out, '' if not bad else '  WARNING over-length: %s' % bad))
