"""Light cloth: a hanging sheet with pleats, moved by a small grid of bones that a fixed-step simulation places and bakes.
No randomness: the same recipe gives the same motion. For curtains, awnings' edges, flags on a rail, towels. Not for clothes on a body."""
from math import pi, sin
import bpy
from mathutils import Matrix, Vector
from . import part
from .rig import skeleton
from .shape import uneven

STEPS, SWEEPS, SETTLE = 8, 6, 90     # steps per frame, constraint sweeps per step, frames it hangs before the first


def curtain(parent, name, at, width, height, mat, *, pleats=4, depth=.02, thick=.01, cols=6, rows=5):
    """Hangs from its top edge, down from `at` (top centre). Returns the rig for sway(). depth: of the pleats, each way.
    A rail through the pleats goes a few centimetres below the top, at the same y."""
    if pleats < 1 or cols < 2 or rows < 2 or thick <= 0:
        raise ValueError("Too few pleats, columns or rows")
    grid = [(c, r) for r in range(rows) for c in range(cols)]
    spot = lambda c, r: Vector((width*(c/(cols-1)-.5), 0, -height*r/(rows-1)))
    rig = skeleton(parent, name+'_Rig', [(f'{name}_{r}_{c}', None, spot(c, r), spot(c, r)+Vector((0, 0, .03))) for c, r in grid])
    rig.location = at
    rig['cloth'] = [cols, rows, width, height]
    across, down, deep = pleats*8, 3*(rows-1), uneven(pleats)
    sections = []
    for j in range(down+1):
        v = j/down
        wave = [depth*(.75+.4*v)*deep[min(int(i/8), pleats-1)]*sin(2*pi*i/8) for i in range(across+1)]
        xs = [width*(i/across-.5) for i in range(across+1)]
        sections.append([(x, y-thick/2, -height*v) for x, y in zip(xs, wave)] + [(x, y+thick/2, -height*v) for x, y in reversed(list(zip(xs, wave)))])
    with part(name, rig, smooth_angle=1) as g:
        g.loft(sections, mat)
    mesh = bpy.data.objects[name]
    groups = {(c, r): mesh.vertex_groups.new(name=f'{name}_{r}_{c}') for c, r in grid}
    for p in mesh.data.vertices:
        u = min(1, max(0, p.co.x/width+.5))*(cols-1)
        v = min(1, max(0, -p.co.z/height))*(rows-1)
        c, r = min(int(u), cols-2), min(int(v), rows-2)
        for i, a in ((c, 1-u+c), (c+1, u-c)):
            for k, b in ((r, 1-v+r), (r+1, v-r)):
                if a*b > 1e-5:
                    groups[i, k].add([p.index], a*b, 'REPLACE')
    mesh.modifiers.new('Skin', 'ARMATURE').object = rig
    return rig


def _at(keys, frame):
    """Eased value of (frame, value) pairs; the ends hold."""
    if frame <= keys[0][0]:
        return keys[0][1]
    for (a, p), (b, q) in zip(keys, keys[1:]):
        if frame <= b:
            u = (frame-a)/(b-a)
            return p+(q-p)*u*u*(3-2*u)
    return keys[-1][1]


def sway(rig, *, wind=((0, 0),), draw=((0, 1),), to=1, front=-9, back=9, aside=9, damp=1.2):
    """Bake the motion. Call it after whatever carries the curtain has its keys.
    wind: (frame, push in m/s2) pairs, towards the viewer when positive; 1 a breath, 4 a gust. draw: (frame, share of the width), pulled to the side `to` (-1 or 1).
    front, back: local y the middle of the cloth never passes, for a wall or shelf.
    aside: how far past its own hung width it may swing to either side. Returns how far the hem moved, metres."""
    cols, rows, width, height = (int(v) if i < 2 else v for i, v in enumerate(rig['cloth']))
    scene = bpy.context.scene
    fps, first = scene.render.fps, scene.frame_start
    if min(s for _, s in draw) < .2 or to not in (-1, 1) or not front <= 0 <= back or aside < 0:
        raise ValueError("Draw to .2 of the width or more, to -1 or 1, and leave the cloth room to hang")
    dt = 1/fps/STEPS
    wide, tall = width/(cols-1), height/(rows-1)
    rest = [[Vector((width*(c/(cols-1)-.5), 0, -tall*r)) for c in range(cols)] for r in range(rows)]

    def pins(share):
        return [Vector((to*width/2+(p.x-to*width/2)*share, 0, 0)) for p in rest[0]]

    def world(frame):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        return rig.matrix_world.copy()

    place = world(first)
    now = [[place @ p for p in row] for row in rest]
    old = [[p.copy() for p in row] for row in now]
    bones = [[rig.pose.bones[rig.data.bones[r*cols+c].name] for c in range(cols)] for r in range(rows)]
    for row in bones:
        for bone in row:
            bone.rotation_mode = 'QUATERNION'
    turn, hem, most = {}, None, 0
    for frame in range(first-SETTLE, scene.frame_end+1):
        before, place = place, world(max(frame, first))
        for s in range(1, STEPS+1):
            t = frame-1+s/STEPS
            share, push = _at(draw, t), _at(wind, t)
            carry = before.lerp(place, s/STEPS)
            level = carry.inverted()
            toward = carry.to_3x3() @ Vector((0, -1, 0))
            for c, p in enumerate(pins(share)):
                now[0][c] = carry @ p
            for r in range(1, rows):
                for c in range(cols):
                    # the push comes in slow waves that travel across the cloth
                    gust = push*(.6+.4*sin(5.1*t/fps-1.3*c+.5*r)+.25*sin(8.3*t/fps+.9*c))
                    p = now[r][c]
                    step = (p-old[r][c])*(1-damp*dt)+(toward*gust+Vector((0, 0, -9.81)))*dt*dt
                    old[r][c] = p
                    now[r][c] = p+step
            for _ in range(SWEEPS):
                for r in range(1, rows):
                    for c in range(cols):
                        link = now[r][c]-now[r-1][c]
                        off = link*(1-tall/link.length)
                        if r == 1:
                            now[r][c] = now[r][c]-off
                        else:
                            now[r][c], now[r-1][c] = now[r][c]-off*.5, now[r-1][c]+off*.5
                    for c in range(cols-1):
                        link = now[r][c+1]-now[r][c]
                        off = link*(.5-.5*wide*share/link.length)
                        now[r][c], now[r][c+1] = now[r][c]+off, now[r][c+1]-off
                    for c in range(cols):
                        p = level @ now[r][c]
                        x = min(width/2+aside, max(-width/2-aside, p.x))
                        y = min(back, max(front, p.y))
                        if (x, y) != (p.x, p.y):
                            p.x, p.y = x, y
                            now[r][c] = carry @ p
        if frame < first:
            continue
        level = place.inverted()
        local = [[level @ p for p in row] for row in now]
        hem = hem or [p.copy() for p in local[-1]]
        most = max(most, *((p-q).length for p, q in zip(local[-1], hem)))
        for r in range(rows):
            for c in range(cols):
                up = (local[max(r-1, 0)][c]-local[min(r+1, rows-1)][c]).normalized()
                side = local[r][min(c+1, cols-1)]-local[r][max(c-1, 0)]
                # drawn together, the pleats take up the difference in depth: the cloth does not turn by it
                side.x = max(side.x, wide*share)     # pressed against a side limit the columns meet, and would flip
                side.y *= share
                side.z *= share
                y = up.cross(side).normalized()
                facing = Matrix((y.cross(up), y, up)).transposed()
                bone = bones[r][c]
                home = bone.bone.matrix_local
                pose = home.inverted() @ Matrix.LocRotScale(local[r][c], facing, None) @ home.to_3x3().to_4x4()
                q = pose.to_quaternion()
                if (r, c) in turn:
                    q.make_compatible(turn[r, c])
                turn[r, c] = q
                bone.location, bone.rotation_quaternion = pose.to_translation(), q
                bone.keyframe_insert('location', frame=frame)
                bone.keyframe_insert('rotation_quaternion', frame=frame)
    scene.frame_set(first)
    return most
