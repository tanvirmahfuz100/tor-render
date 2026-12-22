"""Plain text card for graphic beats when the episode folder has no scenes.py."""
from PIL import Image, ImageDraw, ImageFont


def draw_graphic(t, beat, fonts):
    im = Image.new('RGB', (1080, 1920), (255, 255, 255))
    d = ImageDraw.Draw(im)
    d.text((540, 620), beat.get('kicker', '').upper(), font=ImageFont.truetype(fonts['bold'], 44),
           fill=(0x1A, 0x1A, 0x1A), anchor='mm')
    d.rectangle([470, 670, 610, 682], fill=(0xFF, 0xD4, 0x00))
    font = ImageFont.truetype(fonts['black'], 92)
    lines = ['']
    for word in beat.get('hero', '').split():
        test = f'{lines[-1]} {word}'.strip()
        if lines[-1] and d.textlength(test, font=font) > 860:
            lines.append(word)
        else:
            lines[-1] = test
    for i, line in enumerate(lines):
        d.text((540, 800 + i * 115), line, font=font, fill=(0x1A, 0x1A, 0x1A), anchor='mm')
    return im
