#!/usr/bin/env python3
"""TOR Visual Illustration & Referenced Cutout Engine (tor_draw.py).

Replaces generic labeled boxes with:
1. render_svg() / render_svg_layers(): Pure-Python SVG -> crisp transparent RGBA
   sprites (supports <path>, <rect>, <circle>, <ellipse>, <polygon>, <polyline>,
   <line>, <g>, transforms, viewBox, and optional hand-drawn ink jitter).
2. draw_sprite(): Composites rendered SVG sprites with optional hard shadow,
   tilt, scale, and fade.
3. draw_referenced_cutout(): Frames real reference photos/screenshots as Vox
   paper cutouts (4px charcoal border, 8px hard shadow, optional halftone) with
   a built-in educational/fair-use source attribution strip.
"""
import math
import os
import re
import xml.etree.ElementTree as ET
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path
import matplotlib.patches as patches
from matplotlib.transforms import Affine2D
from PIL import Image, ImageDraw, ImageFont, ImageOps

# Brand defaults
CHAR = (0x1A, 0x1A, 0x1A)
PAPER = (0xFF, 0xFD, 0xF7)
YELLOW = (0xFF, 0xD4, 0x00)
GREY = (0x5A, 0x5A, 0x5A)

DEFAULT_ITALIC_FONT = os.environ.get('TOR_FONT_ITALIC') or '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf'


def _parse_len(val, default=0.0):
    if val is None:
        return default
    s = str(val).strip()
    m = re.match(r'^([+-]?\d*\.?\d+(?:[eE][+-]?\d+)?)', s)
    return float(m.group(1)) if m else default


def _parse_style(elem, inherited):
    style = dict(inherited)
    for k in ('fill', 'stroke', 'stroke-width', 'opacity', 'fill-opacity',
              'stroke-opacity', 'stroke-linecap', 'stroke-linejoin', 'stroke-dasharray'):
        if k in elem.attrib:
            style[k] = elem.attrib[k].strip()
    if 'style' in elem.attrib:
        for part in elem.attrib['style'].split(';'):
            if ':' in part:
                k, v = part.split(':', 1)
                style[k.strip()] = v.strip()
    return style


def _parse_transform(t_str):
    mat = Affine2D()
    if not t_str:
        return mat
    for fn, args_s in re.findall(r'([a-zA-Z]+)\s*\(([^)]*)\)', t_str):
        nums = [float(x) for x in re.findall(r'[+-]?\d*\.?\d+(?:[eE][+-]?\d+)?', args_s)]
        if fn == 'translate' and len(nums) >= 1:
            tx = nums[0]
            ty = nums[1] if len(nums) > 1 else 0.0
            mat = Affine2D().translate(tx, ty) + mat
        elif fn == 'scale' and len(nums) >= 1:
            sx = nums[0]
            sy = nums[1] if len(nums) > 1 else sx
            mat = Affine2D().scale(sx, sy) + mat
        elif fn == 'rotate' and len(nums) >= 1:
            ang = nums[0]
            if len(nums) >= 3:
                cx, cy = nums[1], nums[2]
                mat = Affine2D().translate(-cx, -cy).rotate_deg(ang).translate(cx, cy) + mat
            else:
                mat = Affine2D().rotate_deg(ang) + mat
    return mat


def _tokenize_path(d):
    return re.findall(r'[MmLlHhVvCcSsQqTtAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?', d)


def _svg_path_to_mpl(d):
    tokens = _tokenize_path(d)
    verts, codes = [], []
    i = 0
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    last_ctrl = None
    last_cmd = ''
    cmd = ''

    def is_num(tok):
        return tok not in 'MmLlHhVvCcSsQqTtAaZz'

    while i < len(tokens):
        if not is_num(tokens[i]):
            cmd = tokens[i]
            i += 1
            if cmd in ('Z', 'z'):
                verts.append((sx, sy))
                codes.append(Path.CLOSEPOLY)
                cx, cy = sx, sy
                last_ctrl = None
                last_cmd = cmd
                continue
        elif cmd == '':
            i += 1
            continue

        rel = cmd.islower()
        uc = cmd.upper()

        if uc == 'M':
            x, y = float(tokens[i]), float(tokens[i + 1]); i += 2
            if rel: x += cx; y += cy
            verts.append((x, y)); codes.append(Path.MOVETO)
            cx, cy = x, y
            sx, sy = x, y
            cmd = 'l' if rel else 'L'
            last_ctrl = None
        elif uc == 'L':
            x, y = float(tokens[i]), float(tokens[i + 1]); i += 2
            if rel: x += cx; y += cy
            verts.append((x, y)); codes.append(Path.LINETO)
            cx, cy = x, y
            last_ctrl = None
        elif uc == 'H':
            x = float(tokens[i]); i += 1
            if rel: x += cx
            verts.append((x, cy)); codes.append(Path.LINETO)
            cx = x
            last_ctrl = None
        elif uc == 'V':
            y = float(tokens[i]); i += 1
            if rel: y += cy
            verts.append((cx, y)); codes.append(Path.LINETO)
            cy = y
            last_ctrl = None
        elif uc == 'C':
            x1, y1, x2, y2, x, y = [float(tokens[i + k]) for k in range(6)]; i += 6
            if rel:
                x1 += cx; y1 += cy; x2 += cx; y2 += cy; x += cx; y += cy
            verts.extend([(x1, y1), (x2, y2), (x, y)])
            codes.extend([Path.CURVE4, Path.CURVE4, Path.CURVE4])
            last_ctrl = (x2, y2)
            cx, cy = x, y
        elif uc == 'S':
            x2, y2, x, y = [float(tokens[i + k]) for k in range(4)]; i += 4
            if rel:
                x2 += cx; y2 += cy; x += cx; y += cy
            if last_cmd.upper() in ('C', 'S') and last_ctrl is not None:
                x1, y1 = 2 * cx - last_ctrl[0], 2 * cy - last_ctrl[1]
            else:
                x1, y1 = cx, cy
            verts.extend([(x1, y1), (x2, y2), (x, y)])
            codes.extend([Path.CURVE4, Path.CURVE4, Path.CURVE4])
            last_ctrl = (x2, y2)
            cx, cy = x, y
        elif uc == 'Q':
            x1, y1, x, y = [float(tokens[i + k]) for k in range(4)]; i += 4
            if rel:
                x1 += cx; y1 += cy; x += cx; y += cy
            verts.extend([(x1, y1), (x, y)])
            codes.extend([Path.CURVE3, Path.CURVE3])
            last_ctrl = (x1, y1)
            cx, cy = x, y
        elif uc == 'T':
            x, y = float(tokens[i]), float(tokens[i + 1]); i += 2
            if rel:
                x += cx; y += cy
            if last_cmd.upper() in ('Q', 'T') and last_ctrl is not None:
                x1, y1 = 2 * cx - last_ctrl[0], 2 * cy - last_ctrl[1]
            else:
                x1, y1 = cx, cy
            verts.extend([(x1, y1), (x, y)])
            codes.extend([Path.CURVE3, Path.CURVE3])
            last_ctrl = (x1, y1)
            cx, cy = x, y
        elif uc == 'A':
            # Approximate arc endpoints cleanly with a line/curve fallback if needed
            rx, ry, rot, laf, sf, x, y = [float(tokens[i + k]) for k in range(7)]; i += 7
            if rel: x += cx; y += cy
            mx, my = (cx + x) / 2, (cy + y) / 2
            verts.extend([(mx, my), (x, y)])
            codes.extend([Path.CURVE3, Path.CURVE3])
            cx, cy = x, y
            last_ctrl = None
        last_cmd = cmd

    if not verts:
        return None
    return Path(verts, codes)


def _elem_to_paths(elem, style, transform, scale_lw):
    tag = elem.tag.split('}')[-1].lower()
    st = _parse_style(elem, style)
    tf = _parse_transform(elem.attrib.get('transform', '')) + transform
    out = []

    def add_patch_from_path(mpl_path):
        if mpl_path is None:
            return
        fill = st.get('fill', '#1A1A1A')
        stroke = st.get('stroke', 'none')
        op = float(st.get('opacity', 1.0))
        fop = float(st.get('fill-opacity', 1.0)) * op
        sop = float(st.get('stroke-opacity', 1.0)) * op
        lw = _parse_len(st.get('stroke-width', 1.0), 1.0) * scale_lw

        fc = 'none' if fill in ('none', 'transparent', '') else fill
        ec = 'none' if stroke in ('none', 'transparent', '') else stroke
        if fc == 'none' and ec == 'none':
            return

        t_path = tf.transform_path(mpl_path)
        ls = '-'
        if st.get('stroke-dasharray', 'none') not in ('none', ''):
            ls = '--'
        cap = st.get('stroke-linecap', 'round')
        join = st.get('stroke-linejoin', 'round')
        if cap == 'square': cap = 'projecting'

        patch = patches.PathPatch(
            t_path,
            facecolor=fc if fc == 'none' else fc,
            edgecolor=ec if ec == 'none' else ec,
            linewidth=lw if ec != 'none' else 0.0,
            linestyle=ls,
            capstyle=cap,
            joinstyle=join,
            alpha=None,
        )
        if fc != 'none':
            patch.set_facecolor(matplotlib.colors.to_rgba(fc, fop))
        if ec != 'none':
            patch.set_edgecolor(matplotlib.colors.to_rgba(ec, sop))
        out.append(patch)

    if tag == 'path':
        d = elem.attrib.get('d', '')
        if d:
            add_patch_from_path(_svg_path_to_mpl(d))
    elif tag == 'rect':
        x = _parse_len(elem.attrib.get('x'), 0.0)
        y = _parse_len(elem.attrib.get('y'), 0.0)
        w = _parse_len(elem.attrib.get('width'), 0.0)
        h = _parse_len(elem.attrib.get('height'), 0.0)
        rx = _parse_len(elem.attrib.get('rx'), 0.0)
        if w > 0 and h > 0:
            if rx > 0:
                r = min(rx, w / 2, h / 2)
                d = (f"M {x+r} {y} L {x+w-r} {y} Q {x+w} {y} {x+w} {y+r} "
                     f"L {x+w} {y+h-r} Q {x+w} {y+h} {x+w-r} {y+h} "
                     f"L {x+r} {y+h} Q {x} {y+h} {x} {y+h-r} "
                     f"L {x} {y+r} Q {x} {y} {x+r} {y} Z")
            else:
                d = f"M {x} {y} L {x+w} {y} L {x+w} {y+h} L {x} {y+h} Z"
            add_patch_from_path(_svg_path_to_mpl(d))
    elif tag == 'circle':
        cx = _parse_len(elem.attrib.get('cx'), 0.0)
        cy = _parse_len(elem.attrib.get('cy'), 0.0)
        r = _parse_len(elem.attrib.get('r'), 0.0)
        if r > 0:
            p = Path.circle((cx, cy), radius=r)
            add_patch_from_path(p)
    elif tag == 'ellipse':
        cx = _parse_len(elem.attrib.get('cx'), 0.0)
        cy = _parse_len(elem.attrib.get('cy'), 0.0)
        rx = _parse_len(elem.attrib.get('rx'), 0.0)
        ry = _parse_len(elem.attrib.get('ry'), 0.0)
        if rx > 0 and ry > 0:
            p = Path.unit_circle()
            p = Affine2D().scale(rx, ry).translate(cx, cy).transform_path(p)
            add_patch_from_path(p)
    elif tag in ('polygon', 'polyline'):
        pts = [float(v) for v in re.findall(r'[+-]?\d*\.?\d+(?:[eE][+-]?\d+)?', elem.attrib.get('points', ''))]
        if len(pts) >= 4:
            pairs = [(pts[k], pts[k + 1]) for k in range(0, len(pts) - 1, 2)]
            verts = list(pairs)
            codes = [Path.MOVETO] + [Path.LINETO] * (len(pairs) - 1)
            if tag == 'polygon':
                verts.append(pairs[0])
                codes.append(Path.CLOSEPOLY)
            add_patch_from_path(Path(verts, codes))
    elif tag == 'line':
        x1 = _parse_len(elem.attrib.get('x1'), 0.0)
        y1 = _parse_len(elem.attrib.get('y1'), 0.0)
        x2 = _parse_len(elem.attrib.get('x2'), 0.0)
        y2 = _parse_len(elem.attrib.get('y2'), 0.0)
        st.setdefault('fill', 'none')
        add_patch_from_path(Path([(x1, y1), (x2, y2)], [Path.MOVETO, Path.LINETO]))
    elif tag in ('g', 'svg'):
        for child in elem:
            out.extend(_elem_to_paths(child, st, tf, scale_lw))
    return out


def _apply_ink_jitter(im, amp=1.8, seed=1):
    """Subtle deterministic hand-drawn ink displacement on an RGBA sprite."""
    if amp <= 0:
        return im
    arr = np.asarray(im)
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = amp * np.sin(yy * 0.14 + seed * 1.7) * np.cos(xx * 0.09 - seed)
    dy = amp * np.cos(xx * 0.13 + seed * 2.3) * np.sin(yy * 0.11 + seed)
    nx = np.clip(np.round(xx + dx).astype(np.int32), 0, w - 1)
    ny = np.clip(np.round(yy + dy).astype(np.int32), 0, h - 1)
    return Image.fromarray(arr[ny, nx], 'RGBA')


def _render_patch_list(patch_list, vb_x, vb_y, vb_w, vb_h, width, height, ink_jitter=0.0, seed=1):
    dpi = 100.0
    fig = plt.figure(figsize=(width / dpi, height / dpi), dpi=dpi, facecolor='none')
    ax = fig.add_axes([0, 0, 1, 1], frameon=False)
    ax.set_xlim(vb_x, vb_x + vb_w)
    ax.set_ylim(vb_y + vb_h, vb_y)
    ax.axis('off')
    for p in patch_list:
        ax.add_patch(p)
    fig.canvas.draw()
    buf = np.asarray(fig.canvas.buffer_rgba()).copy()
    plt.close(fig)
    im = Image.fromarray(buf, 'RGBA')
    if im.size != (width, height):
        im = im.resize((width, height), Image.LANCZOS)
    if ink_jitter > 0:
        im = _apply_ink_jitter(im, amp=ink_jitter, seed=seed)
    return im


def _get_viewbox(root, width, height):
    vb = root.attrib.get('viewBox')
    if vb:
        nums = [float(x) for x in re.findall(r'[+-]?\d*\.?\d+', vb)]
        if len(nums) == 4:
            return nums[0], nums[1], nums[2], nums[3]
    w = _parse_len(root.attrib.get('width'), float(width))
    h = _parse_len(root.attrib.get('height'), float(height))
    return 0.0, 0.0, w, h


def render_svg(svg_str, width, height, ink_jitter=0.0, seed=1):
    """Render an SVG string into a transparent RGBA PIL.Image at (width, height)."""
    root = ET.fromstring(svg_str.strip())
    vx, vy, vw, vh = _get_viewbox(root, width, height)
    scale_lw = min(width / max(1.0, vw), height / max(1.0, vh)) * 0.72
    plist = _elem_to_paths(root, {}, Affine2D(), scale_lw)
    return _render_patch_list(plist, vx, vy, vw, vh, width, height, ink_jitter=ink_jitter, seed=seed)


def render_svg_layers(svg_str, width, height, ink_jitter=0.0, seed=1):
    """Render each top-level <g id='...'> in an SVG into its own transparent RGBA sprite."""
    root = ET.fromstring(svg_str.strip())
    vx, vy, vw, vh = _get_viewbox(root, width, height)
    scale_lw = min(width / max(1.0, vw), height / max(1.0, vh)) * 0.72
    root_style = _parse_style(root, {})
    layers = {}
    for idx, child in enumerate(root):
        tag = child.tag.split('}')[-1].lower()
        if tag in ('defs', 'title', 'desc', 'metadata'):
            continue
        lid = child.attrib.get('id', f'layer_{idx}')
        plist = _elem_to_paths(child, root_style, Affine2D(), scale_lw)
        if plist:
            layers[lid] = _render_patch_list(
                plist, vx, vy, vw, vh, width, height, ink_jitter=ink_jitter, seed=seed + idx
            )
    return layers


def draw_sprite(canvas, sprite_im, cx, cy, scale=1.0, tilt_deg=0.0, alpha=1.0, shadow=0):
    """Composite a transparent RGBA sprite centered at (cx, cy) with optional hard shadow."""
    if alpha <= 0.001 or scale <= 0.01:
        return
    im = sprite_im
    if abs(scale - 1.0) > 0.01:
        im = im.resize((max(4, int(im.width * scale)), max(4, int(im.height * scale))), Image.LANCZOS)
    if abs(tilt_deg) > 0.05:
        im = im.rotate(tilt_deg, resample=Image.BICUBIC, expand=True)
    if shadow > 0:
        r, g, b, a = im.split()
        sh_a = a.point(lambda p: int(p * 0.85 * alpha))
        sh_im = Image.merge('RGBA', (
            Image.new('L', im.size, CHAR[0]),
            Image.new('L', im.size, CHAR[1]),
            Image.new('L', im.size, CHAR[2]),
            sh_a,
        ))
        canvas.paste(sh_im, (int(cx - im.width / 2 + shadow), int(cy - im.height / 2 + shadow)), sh_im)
    if alpha < 0.999:
        r, g, b, a = im.split()
        a = a.point(lambda p: int(p * alpha))
        im = Image.merge('RGBA', (r, g, b, a))
    canvas.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)


def apply_halftone(im, dot_step=8):
    """Subtle editorial newsprint halftone contrast effect."""
    rgb = im.convert('RGB')
    gray = ImageOps.grayscale(rgb)
    arr_g = np.asarray(gray, dtype=np.float32) / 255.0
    arr_c = np.asarray(rgb, dtype=np.float32)
    h, w = arr_g.shape
    yy, xx = np.mgrid[0:h, 0:w]
    screen = 0.5 + 0.5 * np.sin(2 * np.pi * xx / dot_step) * np.sin(2 * np.pi * yy / dot_step)
    mask = (arr_g * 0.85 + 0.15) > (screen * 0.45)
    out = np.where(mask[..., None], arr_c, arr_c * 0.65).astype(np.uint8)
    res = Image.fromarray(out, 'RGB').convert('RGBA')
    if im.mode == 'RGBA':
        res.putalpha(im.split()[3])
    return res


def draw_referenced_cutout(
    canvas,
    img_or_path,
    cx,
    cy,
    target_w=640,
    tilt_deg=-1.5,
    alpha=1.0,
    scale=1.0,
    dy=0.0,
    border=6,
    sh=8,
    source_ref=None,
    halftone=False,
    font_path=DEFAULT_ITALIC_FONT,
):
    """Frame a real reference image as a Vox paper cutout with optional fair-use source credit."""
    if alpha <= 0.001 or scale <= 0.01:
        return
    if isinstance(img_or_path, str):
        im = Image.open(img_or_path).convert('RGBA')
    else:
        im = img_or_path.convert('RGBA')

    th = max(10, int(im.height * target_w / max(1, im.width)))
    im = im.resize((target_w, th), Image.LANCZOS)
    if halftone:
        im = apply_halftone(im)

    pad = 12
    ref_h = 34 if source_ref else 0
    cw = target_w + pad * 2
    ch = th + pad * 2 + ref_h
    card = Image.new('RGBA', (cw + sh + 20, ch + sh + 20), (0, 0, 0, 0))
    dr = ImageDraw.Draw(card, 'RGBA')
    ox, oy = 10, 10
    dr.rectangle([ox + sh, oy + sh, ox + cw + sh, oy + ch + sh], fill=(*CHAR, 255))
    dr.rectangle([ox, oy, ox + cw, oy + ch], fill=(*PAPER, 255), outline=(*CHAR, 255), width=border)
    card.paste(im, (ox + pad, oy + pad), im)

    if source_ref:
        max_tw = cw - pad * 2
        f_sz = 20
        f = ImageFont.truetype(font_path, f_sz)
        while f_sz > 13 and (f.getbbox(source_ref)[2] - f.getbbox(source_ref)[0]) > max_tw:
            f_sz -= 1
            f = ImageFont.truetype(font_path, f_sz)
        txt_out = source_ref
        while len(txt_out) > 8 and (f.getbbox(txt_out)[2] - f.getbbox(txt_out)[0]) > max_tw:
            txt_out = txt_out[:-4] + '...'
        bb = f.getbbox(txt_out)
        tw = bb[2] - bb[0]
        tx = ox + cw - pad - tw - bb[0]
        ty = oy + pad + th + 6 - bb[1]
        dr.text((tx, ty), txt_out, font=f, fill=(*GREY, 255))

    if abs(scale - 1.0) > 0.01:
        card = card.resize((max(10, int(card.width * scale)), max(10, int(card.height * scale))), Image.BILINEAR)
    if abs(tilt_deg) > 0.05:
        card = card.rotate(tilt_deg, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999:
        r, g, b, a = card.split()
        a = a.point(lambda p: int(p * alpha))
        card = Image.merge('RGBA', (r, g, b, a))
    canvas.paste(card, (int(cx - card.width / 2), int(cy + dy - card.height / 2)), card)
