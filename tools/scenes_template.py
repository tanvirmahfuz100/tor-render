"""TOR graphic beats, new for each episode. Keys = beat ids in edit-plan.json.
SCENES: text cards. CUSTOM: own drawing per beat, fn(im, d, age, fonts).
Element: (kind, text, y, at)  at = seconds after the beat starts.
kinds: kicker, hero, card, plate (yellow), wrong (red)."""
from PIL import Image, ImageDraw, ImageFont

CREAM, INK, YELLOW = (245, 243, 238), (26, 26, 26), (255, 212, 0)
RED, PAPER = (227, 18, 11), (255, 253, 247)

SCENES = {
    2: [('kicker', 'LOGIC', 350, 0.0), ('card', 'ALL MEN ARE MORTAL', 560, 0.4),
        ('card', 'SOCRATES IS A MAN', 760, 2.2), ('plate', 'THEREFORE', 990, 4.0)],
}
CUSTOM = {}
STYLE = {'kicker': ('bold', 44), 'hero': ('black', 130), 'card': ('black', 58),
         'plate': ('black', 76), 'wrong': ('black', 76)}


def draw_graphic(t, beat, fonts):
    im = Image.new('RGB', (1080, 1920), CREAM)
    d = ImageDraw.Draw(im)
    for x in range(0, 1080, 80):
        d.line([(x, 0), (x, 1920)], fill=(230, 228, 223), width=2)
    for y in range(0, 1920, 80):
        d.line([(0, y), (1080, y)], fill=(230, 228, 223), width=2)
    cards = SCENES.get(beat.get('id'), [])
    if not cards and beat.get('id') not in CUSTOM:  # a plan written elsewhere, e.g. by Gemini
        cards = [('kicker', beat.get('kicker', ''), 350, 0.0), ('plate', beat.get('hero', ''), 760, 0.3)]
    for kind, text, y, at in cards:
        age = t - beat['t0'] - at
        if age < 0:
            continue
        rise = int(24 * (1 - min(1, age / 0.3)) ** 3)
        role, size = STYLE[kind]
        font = ImageFont.truetype(fonts[role], size)
        while size > 28 and d.textlength(text, font=font) > 760:
            size -= 2
            font = ImageFont.truetype(fonts[role], size)
        cy = y + rise
        half_w, half_h = d.textlength(text, font=font) / 2 + 36, size / 2 + 34
        if kind in ('card', 'plate', 'wrong'):
            box = [510 - half_w, cy - half_h, 510 + half_w, cy + half_h]
            d.rectangle([v + 8 for v in box], fill=INK)
            d.rectangle(box, fill={'card': PAPER, 'plate': YELLOW, 'wrong': RED}[kind], outline=INK, width=4)
        d.text((510, cy), text, font=font, fill=PAPER if kind == 'wrong' else INK, anchor='mm')
        if kind == 'kicker':
            d.rectangle([440, cy + 36, 580, cy + 48], fill=YELLOW)
    if beat.get('id') in CUSTOM:
        CUSTOM[beat['id']](im, d, t - beat['t0'], fonts)
    return im
