"""Painted wear for realistic models: pictures made with numpy, hung on a material, and UVs in metres.
Arrays are [up, along], 0 to 1, as seen on screen. Only the grain comes from a seeded generator, so every build is the same."""
from pathlib import Path
import bpy
import numpy as np
from . import texture

QUALITY = 90     # JPEG; a recipe with many pictures sets paint.QUALITY lower


def rgb(hex_):
    return np.array([int(hex_[i:i+2], 16)/255 for i in (1, 3, 5)])


def step(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def mix(a, b, k):
    return a+(b-a)*k[..., None]


def grain(rng, h, w, up, along, octaves=4, rough=.55):
    """Soft noise around .5 that repeats at the edges; up, along: blobs across the picture."""
    fy, fx = np.fft.fftfreq(h, 1/h)[:, None], np.fft.rfftfreq(w, 1/w)[None]
    out = np.zeros((h, w))
    for k in range(octaves):
        keep = np.exp(-(fy/(.5*up*2**k))**2-(fx/(.5*along*2**k))**2)
        keep[0, 0] = 0
        layer = np.fft.irfft2(np.fft.rfft2(rng.random((h, w)))*keep, (h, w))
        out += rough**k*layer/max(layer.std(), 1e-12)
    return .5+.13*out/max(out.std(), 1e-12)


def bumps(height):
    """A normal map of a height picture, heights in pixels."""
    dx = (np.roll(height, -1, 1)-np.roll(height, 1, 1))/2
    dy = (np.roll(height, -1, 0)-np.roll(height, 1, 0))/2
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    return n/np.linalg.norm(n, axis=-1, keepdims=True)*.5+.5


def put(folder, mat, color, height=None, rough=None):
    """Save as JPEG and hang on the material."""
    files = {}
    for kind, a in (('color', color), ('normal', None if height is None else bumps(height)), ('roughness', rough)):
        if a is None:
            continue
        if a.ndim == 2:
            a = np.repeat(a[..., None], 3, 2)
        h, w = a.shape[:2]
        img = bpy.data.images.new(f'{mat.name}_{kind}', w, h)
        img.pixels.foreach_set(np.dstack([np.clip(a, 0, 1), np.ones((h, w))]).astype(np.float32).ravel())
        img.file_format = 'JPEG'
        if not np.isfinite(a).all():
            raise ValueError(f'{mat.name} {kind}: not a picture')
        files[kind] = str(Path(folder)/f'{mat.name}_{kind}.jpg')
        img.save(filepath=files[kind], quality=QUALITY)
        bpy.data.images.remove(img)
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (1, 1, 1, 1)
    texture(mat, **files)


def crack(h, w, dots, wide, rng):
    """1 on a thin line through dots (up, along) in pixels that wanders between them; the line must climb."""
    ups, alongs = zip(*sorted(dots))
    y = np.arange(h)
    x = np.interp(y, ups, alongs)+(grain(rng, h, 1, max(4, h//60), 1, 4)[:, 0]-.5)*28
    inside = (y >= ups[0]) & (y <= ups[-1])
    return np.clip(1-np.abs(np.arange(w)[None]-x[:, None])/wide, 0, 1)*inside[:, None]


def paint_simple(folder, mat, seed, base, worn, dirt, size=512, bump=1, streak=1):
    """Paint, wood or stone, a little worn and dirty. Three colours; streak: longer along the grain."""
    rng = np.random.default_rng(seed)
    soft, mid, fine = grain(rng, size, size, 4, 4*streak, 4), grain(rng, size, size, 25*streak, 25, 4), grain(rng, size, size, 200, 200, 2)
    color = mix(np.broadcast_to(rgb(base), (size, size, 3)), rgb(worn), step(.55, .75, mid*.6+fine*.4))*(.92+.16*soft)[..., None]
    color = mix(color, rgb(dirt), step(.6, .8, soft)*.4)
    put(folder, mat, color, (fine*1.2+mid)*bump)


def project(name, place=lambda x, z, middle: (x, z)):
    """UVs in metres along the wall and up it; `place` turns them into a picture's own. Sides and tops go round the corner."""
    mesh = bpy.data.objects[name].data
    layer = mesh.uv_layers.new(name='UVMap')
    for p in mesh.polygons:
        n = [abs(c) for c in p.normal]
        a, b, c = p.normal
        # the sign that never folds a slanted face flat
        side_way, top_way = -1 if a*b > 0 else 1, -1 if b*c > 0 else 1
        axis = 1 if n[1] > max(n[0], n[2]) else 0 if n[0] >= n[2] else 2
        side, top = axis == 0, axis == 2
        for i in p.loop_indices:
            x, y, z = mesh.vertices[mesh.loops[i].vertex_index].co
            layer.data[i].uv = place(x+y*side*side_way, z+y*top*top_way, p.center)
