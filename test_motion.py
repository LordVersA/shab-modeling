"""Every planted mistake is found and nothing else.  blender -b --factory-startup --python-exit-code 1 -P test_motion.py"""
import sys
from math import radians
from pathlib import Path
import bpy
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shab_modeling import animate, joint, material, part
from shab_modeling.cloth import curtain, sway
from shab_modeling.checks import check_list, motion_faults
from shab_modeling.motion import dangle, glide
from shab_modeling.rig import bind, skeleton


def scene(end=60):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.fps, s.frame_start, s.frame_end = 30, 0, end
    return joint('Root'), material('M', '#888888')


def block(name, parent, at, size, mat):
    with part(name, parent, at) as g:
        g.box((0, 0, 0), size, mat)
    return bpy.data.objects[name]


def faults(checks=()):
    return motion_faults([o for o in bpy.context.scene.objects if o.type == 'MESH'], checks)


# a blow that lasts two frames, between frames 5 and 10
root, m = scene()
block('Wall', root, (0, 0, 0), (.1, .1, .1), m)
ball = block('Ball', root, (.3, 0, 0), (.1, .1, .1), m)
animate(ball, 'location', [(0, (.3, 0, 0)), (6, (.3, 0, 0)), (7, (.08, 0, 0)), (8, (.3, 0, 0))])
touching, said = faults()
assert not touching and len(said) == 1 and 'frame 7: ' in said[0] and 'clip' in said[0], said

# a pin that touches at rest and is then driven in; the same motion, declared
root, m = scene()
block('Plate', root, (0, 0, 0), (.2, .2, .1), m)
pin = block('Pin', root, (0, 0, .09), (.05, .05, .1), m)
animate(pin, 'location', [(0, (0, 0, .09)), (60, (0, 0, .06))])
touching, said = faults()
assert touching == [('Pin', 'Plate')] and len(said) == 1 and 'deeper' in said[0], (touching, said)
assert not faults([('meant', 'Pin', 'Plate')])[1]

# a drawer that stays in, and one pulled out of its frame
for out, wrong in ((.2, 0), (.38, 1)):
    root, m = scene()
    with part('Case', root) as g:
        for x in (-.2, .2):
            g.box((x, 0, 0), (.04, .4, .2), m)
    tray = block('Tray', root, (0, 0, 0), (.34, .36, .1), m)
    animate(tray, 'location', [(0, (0, 0, 0)), (60, (0, -out, 0))])
    said = faults([('engaged', 'Tray', 'Case', .08), ('moves', 'Tray', .15)])[1]
    assert len(said) == wrong and all('come apart' in x for x in said), said
    bpy.context.scene.frame_set(0)
    tray.animation_data_clear()
    tray.location = (0, 0, 0)
    assert 'moves 0.000' in faults([('moves', 'Tray', .15)])[1][0]

# a skin that bends into a wall: its object never moves
root, m = scene()
rig = skeleton(root, 'Rig', [('Low', None, (0, 0, 0), (0, 0, .5)), ('High', 'Low', (0, 0, .5), (0, 0, 1))])
with part('Arm', root) as g:
    g.loft([[(x, y, z/10) for x, y in ((-.05, -.05), (.05, -.05), (.05, .05), (-.05, .05))] for z in range(11)], m)
bind(bpy.data.objects['Arm'], rig)
block('Wall', root, (.4, 0, .8), (.1, .5, .5), m)
assert not faults()[1]
bone = rig.pose.bones['High']
bone.rotation_mode = 'XYZ'
animate(bone, 'rotation_euler', [(0, (0, 0, 0)), (60, (0, 0, -radians(70)))])
assert any('Arm and Wall clip' in x for x in faults()[1]), faults()

# a wrong name in a check stops the export
try:
    check_list([('meant', 'Arm', 'Wal')], {'Arm', 'Wall'})
except ValueError as e:
    assert 'no part Wal' in str(e)
else:
    raise AssertionError('Wrong name accepted')


# follow-through: overshoots, settles, hits its stops, and is the same every time
def swing():
    root, m = scene(100)
    hinge = joint('Hinge', root)
    glide(hinge, 'rotation_euler', (0, 0, 1.3), 5, 40)
    pin = joint('Pin', hinge, (.5, 0, 1))
    peak = dangle(pin, length=.1, limits=(-1, .1), gain=3)
    rows = []
    for f in range(101):
        bpy.context.scene.frame_set(f)
        rows.append((hinge.rotation_euler.z, pin.rotation_euler.x))
    return peak, rows


peak, rows = swing()
door, pin = zip(*rows)
assert door[0] == 0 and 1.31 < max(door) < 1.45 and abs(door[-1]-1.3) < .01, (max(door), door[-1])
assert min(door) >= 0 and peak > .05 and -1.001 <= min(pin) and max(pin) <= .101 and pin[-1] == 0 and abs(pin[-2]) < .01, (peak, min(pin), max(pin), pin[-1])
assert swing()[1] == rows


# cloth: hangs from its rail, does not stretch, blows forward, stays off the wall and inside its sides, is drawn aside, the same every time
def blow():
    root, m = scene(90)
    rig = curtain(root, 'Cloth', (0, 0, 1), .6, .8, m)
    hem = sway(rig, wind=[(5, 0), (15, 4), (40, 0)], draw=[(45, 1), (70, .4)], to=1, back=.01, aside=0)
    cloth, rows = bpy.data.objects['Cloth'], []
    for f in range(91):
        bpy.context.scene.frame_set(f)
        ev = cloth.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = ev.to_mesh()
        rows.append([tuple(ev.matrix_world @ v.co) for v in mesh.vertices])
        ev.to_mesh_clear()
    return hem, rows


hem, rows = blow()
low = lambda axis, f: min(p[axis] for p in rows[f])
high = lambda axis, f: max(p[axis] for p in rows[f])
assert hem > .05 and min(low(1, f) for f in range(45)) < -.1, (hem, min(low(1, f) for f in range(45)))
assert all(abs(high(2, f)-1) < .01 and low(2, f) > .2-.03 for f in range(91)), min(low(2, f) for f in range(91))
assert max(high(1, f) for f in range(91)) < .06 and all(-.32 < low(0, f) and high(0, f) < .32 for f in range(91))
assert high(0, 0)-low(0, 0) > .58 and high(0, 90)-low(0, 90) < .3, (low(0, 90), high(0, 90))
assert blow()[1] == rows
print('PASS planted motion mistakes, follow-through, cloth')
