"""Iranian yellow brick, its mortar and its cement skirting: sizes in metres and pictures. A wall that uses these joins any other that does."""
import numpy as np
from .paint import crack, grain, mix, put, rgb, step

BRICK, TALL, JOINT = .205, .055, .01
COURSE = TALL+JOINT
BRICK_ROWS, BRICK_COLS, DIRTY = 32, 8, 24      # bricks in the brick picture; the rows from DIRTY up are sooty and stained


def paint_bricks(folder, mat):
    rng = np.random.default_rng(21)
    h = w = 2048
    y, x = np.mgrid[0:h, 0:w]
    ph, pw = h//BRICK_ROWS, w//BRICK_COLS
    row, col = y//ph, x//pw
    tones = np.stack([rgb(c) for c in ('#c9a670', '#d3b482', '#bd965f', '#c8a883', '#cbab74', '#b5895a', '#d9bf92', '#c29f6c')])
    pick = rng.integers(0, 8, (BRICK_ROWS, BRICK_COLS))
    color = tones[pick][row, col]*(.95+.1*rng.random((BRICK_ROWS, BRICK_COLS)))[row, col][..., None]
    soft, fine, dots = grain(rng, h, w, 48, 24, 4), grain(rng, h, w, 340, 340, 3), grain(rng, h, w, 330, 330, 2)
    color = color*(.78+.26*soft+.18*fine)[..., None]
    pits = step(.76, .86, dots)
    edge = np.minimum(np.minimum(x % pw, pw-1-x % pw), np.minimum(y % ph, ph-1-y % ph))
    body = step(0, 8, edge-9*(grain(rng, h, w, 160, 160, 3)-.42))
    color = mix(mix(color, rgb('#b9ab92'), (1-body)*.7), color*.62, pits*.6)
    dirt = (row >= DIRTY)*step(.3, .62, grain(rng, h, w, 64, 60, 4))
    color = mix(color, rgb('#6f6150'), dirt*.55)
    salt = (row >= DIRTY+5)*step(.5, .65, grain(rng, h, w, 80, 40, 4))
    color = mix(color, rgb('#ddd5c4'), salt*.5)
    put(folder, mat, color, body*3.2+fine*1.6+soft*2-pits*2.2)


def paint_mortar(folder, mat):
    rng = np.random.default_rng(22)
    n = 1024
    soft, fine = grain(rng, n, n, 5, 5, 5), grain(rng, n, n, 190, 190, 2)
    trowel = grain(rng, n, n, 26, 7, 3)
    color = mix(np.broadcast_to(rgb('#8f8676'), (n, n, 3)), rgb('#b9ae9a'), step(.25, .75, soft))*(.86+.28*fine)[..., None]
    put(folder, mat, color, fine*1.8+trowel*5)


def paint_cement(folder, mat):
    """The skirting: 6 m by 0.75 m."""
    rng = np.random.default_rng(23)
    h, w = 512, 4096
    up = (np.arange(h)/h*.75)[:, None]
    soft, fine, mid = grain(rng, h, w, 3, 24, 5), grain(rng, h, w, 120, 960, 2), grain(rng, h, w, 14, 110, 4)
    color = mix(np.broadcast_to(rgb('#8b867b'), (h, w, 3)), rgb('#aaa496'), step(.25, .75, soft))*(.87+.26*fine)[..., None]
    line = .1+.3*grain(rng, 1, w, 1, 14, 4)+.05*(mid-.5)                 # how high the damp has climbed
    wet = 1-step(-.012, .03, up-line)
    color = mix(color, color*rgb('#8d8474'), wet*(.65+.35*mid))
    salt = np.exp(-((up-line-.012)/.013)**2)*step(.35, .7, mid)
    color = mix(color, rgb('#d8d2c4'), salt*.75)
    runs = step(.56, .78, grain(rng, h, w, 2, 330, 3))*step(.1, .5, up)
    color = mix(color, rgb('#5f584c'), runs*.4)
    dust = 1-step(.0, .085, up+.05*(mid-.5))
    color = mix(color, rgb('#b79f79'), dust*.8)
    px = w/6
    lines = sum(crack(h, w, [(0, (a+3)*px), (150, (b+3)*px), (345, (c+3)*px)], 1.7, rng)
                for a, b, c in ((-2.2, -2.16, -2.23), (-1.05, -1.1, -1.08), (1.12, 1.16, 1.1), (2.72, 2.69, 2.75)))
    holes = step(.79, .84, grain(rng, h, w, 48, 384, 3))
    color = color*(1-.65*np.clip(lines, 0, 1)-.3*holes)[..., None]
    put(folder, mat, color, fine*1.7+mid*5-lines*3-holes*2, .93-.3*wet*(1-dust))
