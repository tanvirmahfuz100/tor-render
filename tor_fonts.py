"""Font paths. Order: env var, then a file in the episode folder, then a DejaVu stand-in."""
import os

_DV = '/usr/share/fonts/truetype/dejavu/'
FONTS = {
    'black':    ('TOR_FONT_BLACK',    'display-black.otf', 'DejaVuSerif-Bold.ttf'),
    'bold':     ('TOR_FONT_BOLD',     'display-bold.otf',  'DejaVuSerif-Bold.ttf'),
    'subtitle': ('TOR_FONT_SUBTITLE', 'subtitle.ttf',      'DejaVuSans-Bold.ttf'),
    'italic':   ('TOR_FONT_ITALIC',   'serif-italic.ttf',  'DejaVuSerif-Italic.ttf'),
}


def resolve(episode_dir):
    paths, standins = {}, []
    for role, (env, local, fallback) in FONTS.items():
        chosen = os.environ.get(env)
        if chosen and not os.path.isfile(chosen):
            raise SystemExit(f'{env} points to a missing file: {chosen}')
        if not chosen and os.path.isfile(os.path.join(episode_dir, local)):
            chosen = os.path.join(episode_dir, local)
        if not chosen:
            chosen = _DV + fallback
            standins.append(f'{role} -> {fallback}')
        paths[role] = chosen
    return paths, standins
