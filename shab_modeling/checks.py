"""What must hold in every frame of a model's motion. Runs on whatever is in the scene: rigid parts, skins and face shapes as drawn."""
import bpy
from mathutils.bvhtree import BVHTree

DEEPER = .003     # metres two parts that touch at rest may press further into each other

# Given to export(checks=[...]), stored in report.json, run by verify.py:
#   ('meant', a, b)            these two may press into each other while they move
#   ('engaged', a, b, metres)  a never leaves b: along every axis their extents share at least this much (a drawer in its frame)
#   ('moves', node, metres)    the node travels at least this far, so a lost animation is noticed
KINDS = {'meant': 2, 'engaged': 3, 'moves': 2}


def check_list(checks, names):
    for kind, *args in checks:
        if kind not in KINDS or len(args) != KINDS[kind]:
            raise ValueError(f"Unknown check {(kind, *args)}")
        for name in args[:2 if kind != 'moves' else 1]:
            if name not in names:
                raise ValueError(f"Check {kind}: no part {name}")


def _drawn(obj, deps):
    ev = obj.evaluated_get(deps)
    mesh = ev.to_mesh()
    points = [ev.matrix_world @ v.co for v in mesh.vertices]
    tree = BVHTree.FromPolygons(points, [p.vertices[:] for p in mesh.polygons])
    ev.to_mesh_clear()
    return points, tree, [min(c) for c in zip(*points)], [max(c) for c in zip(*points)]


def _depth(a, b):
    """How far a's corners are inside b, or b's inside a."""
    worst = 0
    for (points, *_), (_, tree, lo, hi) in ((a, b), (b, a)):
        for p in points:
            if all(l < c < h for l, c, h in zip(lo, p, hi)):
                near, normal, _, far = tree.find_nearest(p)
                if near and far > worst and (p-near).dot(normal) < 0:
                    worst = far
    return worst


def motion_faults(meshes, checks=(), frames=None):
    """(pairs that touch at the first frame, list of faults in words)."""
    scene = bpy.context.scene
    meshes = sorted(meshes, key=lambda o: o.name)
    frames = list(frames or range(scene.frame_start, scene.frame_end+1))
    meant = {frozenset(args) for kind, *args in checks if kind == 'meant'}
    pairs = [(a, b) for i, a in enumerate(meshes) for b in meshes[i+1:]]
    soft = {o for o in meshes if o.modifiers or o.data.shape_keys}
    touching, rest, faults, start = set(), {}, {}, {}
    travel = {args[0]: 0 for kind, *args in checks if kind == 'moves'}
    first = None
    for frame in frames:
        scene.frame_set(frame)
        deps = bpy.context.evaluated_depsgraph_get()
        shapes = {o: _drawn(o, deps) for o in meshes}
        for a, b in pairs:
            placed = a.matrix_world.inverted() @ b.matrix_world
            if first is None:
                start[a, b] = placed.copy()
            elif a not in soft and b not in soft and all(abs(x-y) < 1e-6 for r, s in zip(placed, start[a, b]) for x, y in zip(r, s)):
                continue     # they have not moved against each other
            hit = bool(shapes[a][1].overlap(shapes[b][1]))
            if first is None:
                if hit:
                    touching.add((a.name, b.name))
                    rest[a, b] = _depth(shapes[a], shapes[b])
            elif hit and frozenset((a.name, b.name)) not in meant:
                if (a, b) not in rest:
                    faults.setdefault((a.name, b.name, 'clip'), frame)
                elif _depth(shapes[a], shapes[b]) > rest[a, b]+DEEPER:
                    faults.setdefault((a.name, b.name, 'press deeper into each other'), frame)
        for kind, *args in checks:
            if kind == 'engaged':
                (_, _, lo, hi), (_, _, low, high) = (shapes[bpy.data.objects[n]] for n in args[:2])
                if min(min(h, i)-max(l, j) for l, h, j, i in zip(lo, hi, low, high)) < args[2]:
                    faults.setdefault((args[0], args[1], 'come apart'), frame)
            elif kind == 'moves':
                p = bpy.data.objects[args[0]].matrix_world.translation.copy()
                start.setdefault(args[0], p)
                travel[args[0]] = max(travel[args[0]], (p-start[args[0]]).length)
        first = frame
    said = [f"frame {f}: {a} and {b} {what}" for (a, b, what), f in faults.items()]
    said += [f"{args[0]} moves {travel[args[0]]:.3f} m, not {args[1]}" for kind, *args in checks if kind == 'moves' and travel[args[0]] < args[1]]
    return sorted(touching), said
