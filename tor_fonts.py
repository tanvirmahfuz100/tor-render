"""Font paths. Order: env var, episode folder, repo assets/, then a DejaVu stand-in."""
import os

_DV = '/usr/share/fonts/truetype/dejavu/'
_ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')

FONTS = {
    'black':    ('TOR_FONT_BLACK',    ['display-black.otf', 'DentonTest-Black-900.otf'], 'DejaVuSerif-Bold.ttf'),
    'bold':     ('TOR_FONT_BOLD',     ['display-bold.otf',  'DentonTest-Bold-700.otf'],  'DejaVuSerif-Bold.ttf'),
    'subtitle': ('TOR_FONT_SUBTITLE', ['subtitle.ttf'],                                   'DejaVuSans-Bold.ttf'),
    'italic':   ('TOR_FONT_ITALIC',   ['serif-italic.ttf'],                               'DejaVuSerif-Italic.ttf'),
}


def _find_in_dir(directory, candidates):
    for name in candidates:
        path = os.path.join(directory, name)
        if os.path.isfile(path):
            return path
    return None


def resolve(episode_dir):
    paths, standins = {}, []
    for role, (env, locals_, fallback) in FONTS.items():
        chosen = os.environ.get(env)
        if chosen and not os.path.isfile(chosen):
            raise SystemExit(f'{env} points to a missing file: {chosen}')
        if not chosen:
            chosen = _find_in_dir(episode_dir, locals_)
        if not chosen and os.path.isdir(_ASSETS):
            chosen = _find_in_dir(_ASSETS, locals_)
        if not chosen:
            chosen = _DV + fallback
            standins.append(f'{role} -> {fallback}')
        paths[role] = chosen
    return paths, standins
