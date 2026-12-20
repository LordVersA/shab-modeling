"""Planted mistakes in a still model, and depth that corners alone miss.  blender -b --factory-startup --python-exit-code 1 -P test_rest.py"""
import sys
from pathlib import Path
import bpy
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shab_modeling import animate, joint, material, part
from shab_modeling.checks import motion_faults, rest_faults


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.fps, s.frame_start, s.frame_end = 30, 0, 60
    return joint('Root'), material('A', '#888888'), material('B', '#333333')


def rest():
    bpy.context.view_layer.update()
    return rest_faults([o for o in bpy.context.scene.objects if o.type == 'MESH'])


# a knob 1 mm, then 2 cm off its board; as a part of its own it is only listed
for gap, own in ((.001, 0), (.02, 0), (.02, 1)):
    root, a, b = scene()
    with part('Board', root) as g:
        g.box((0, 0, .5), (1, .1, 1), a)
        if not own:
            g.box((0, -.1-gap, .5), (.1, .1, .1), b)
    if own:
        with part('Knob', root) as g:
            g.box((0, -.1-gap, .5), (.1, .1, .1), b)
    loose, flicker, said = rest()
    assert not flicker and loose == ([['Knob']] if own else []), (loose, flicker)
    assert len(said) == (gap > .01 and not own) and all('Board hangs' in x for x in said), said

# a solid wholly inside another is attached
root, a, b = scene()
with part('Core', root) as g:
    g.box((0, 0, .5), (1, 1, 1), a)
    g.box((0, 0, .5), (.1, .1, .1), b)
assert rest() == ([], [], []), rest()

# two fronts in one plane: seen, 2 mm apart, one material, under a cover, under the floor side
for step, second, cover, count in ((0, 1, 0, 1), (.002, 1, 0, 0), (0, 0, 0, 0), (0, 1, 1, 0)):
    root, a, b = scene()
    with part('Wall', root) as g:
        g.box((0, 0, .5), (1, .1, 1), a, 0)
        g.box((0, -step, .5), (.3, .1, .3), b if second else a, 0)
        if cover:
            for y in (-.1, .1):
                g.box((0, y, .5), (.5, .12, .5), a, 0)
    loose, flicker, said = rest()
    assert not loose and not said and len(flicker) == count, (step, second, cover, flicker)
# a narrow edge in the plane of a wide board, whichever is made first
for order in (1, -1):
    root, a, b = scene()
    with part('Back', root) as g:
        for size, mat in (((2, .02, 2), a), ((.03, .3, 1.7), b))[::order]:
            g.box((.31, -size[1]/2, 1), size, mat, 0)
    assert len(rest()[1]) == 1, (order, rest())
root, a, b = scene()
with part('Feet', root) as g:
    g.box((0, 0, .1), (1, 1, .2), a, 0)
    g.box((0, 0, .05), (.4, .4, .1), b, 0)
assert not rest()[1], rest()

# a plate driven onto a long thin rail: no corner of either is ever inside the other
root, a, b = scene()
with part('Rail', root) as g:
    g.box((0, 0, 0), (2, .02, .2), a, 0)
with part('Plate', root, (0, 0, .149)) as g:
    g.box((0, 0, 0), (.5, .5, .1), b, 0)
animate(bpy.data.objects['Plate'], 'location', [(0, (0, 0, .149)), (60, (0, 0, .12))])
touching, said = motion_faults([o for o in bpy.context.scene.objects if o.type == 'MESH'])
assert touching == [('Plate', 'Rail')] and len(said) == 1 and 'deeper' in said[0], (touching, said)
print('PASS planted mistakes at rest, depth along edges')
