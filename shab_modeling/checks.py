"""What must hold at rest and in every frame of a model's motion. Runs on whatever is in the scene: rigid parts, skins and face shapes as drawn."""
import bpy
from mathutils.bvhtree import BVHTree

DEEPER = .003     # metres two parts that touch at rest may press further into each other
NEAR = .004       # metres between two pieces that still look attached
FLUSH = .0005     # metres between two faces that flicker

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
    edges = [(points[i], points[j]) for i, j in (e.vertices for e in mesh.edges)]
    ev.to_mesh_clear()
    return points, tree, [min(c) for c in zip(*points)], [max(c) for c in zip(*points)], edges


def _depth(a, b):
    """How far a's corners and edges are inside b, or b's inside a."""
    worst = 0
    for (points, _, _, _, edges), (_, tree, lo, hi, _) in ((a, b), (b, a)):
        for p in [*points, *_crossings(edges, tree, lo, hi)]:
            if _inside(p, tree, lo, hi):
                worst = max(worst, tree.find_nearest(p)[3])
    return worst


def _inside(p, tree, lo, hi):
    if not all(l < c < h for l, c, h in zip(lo, p, hi)):
        return False
    near, normal, _, _ = tree.find_nearest(p)
    return near is not None and (p-near).dot(normal) < 0


def _crossings(edges, tree, lo, hi):
    """The middle of every stretch between two places where an edge meets the surface: a long edge can pass through with both ends outside."""
    for p, q in edges:
        if any(max(x, y) < l or min(x, y) > h for x, y, l, h in zip(p, q, lo, hi)):
            continue
        way, long, cuts = (q-p).normalized(), (q-p).length, [0]
        while cuts[-1] < long:
            hit = tree.ray_cast(p+way*cuts[-1], way, long-cuts[-1])
            if hit[0] is None:
                break
            cuts.append(cuts[-1]+hit[3]+1e-5)
        if len(cuts) > 1:
            for s, e in zip(cuts, [*cuts[1:], long]):
                yield p+way*((s+e)/2)


def _pieces(meshes):
    """Every closed solid of every part: (part, triangles with their material, points, tree, low, high)."""
    out = []
    deps = bpy.context.evaluated_depsgraph_get()
    for obj in sorted(meshes, key=lambda o: o.name):
        ev = obj.evaluated_get(deps)
        mesh = ev.to_mesh()
        mesh.calc_loop_triangles()
        points = [ev.matrix_world @ v.co for v in mesh.vertices]
        keys = [tuple(round(c*1e5) for c in p) for p in points]     # a GLB splits corners at UV seams: join them by place
        up = {k: k for k in keys}
        for p in mesh.polygons:
            for v in p.vertices[1:]:
                up[_top(up, keys[v])] = _top(up, keys[p.vertices[0]])
        solids = {}
        for t in mesh.loop_triangles:
            mat = mesh.materials[t.material_index] if mesh.materials else None
            solids.setdefault(_top(up, keys[t.vertices[0]]), []).append(([points[i] for i in t.vertices], mat and mat.name))
        ev.to_mesh_clear()
        for tris in solids.values():
            ps = [p for t, _ in tris for p in t]
            tree = BVHTree.FromPolygons(ps, [(i, i+1, i+2) for i in range(0, len(ps), 3)])
            out.append((obj.name, tris, list({tuple(p): p for p in ps}.values()), tree, [min(c) for c in zip(*ps)], [max(c) for c in zip(*ps)]))
    return out


def _top(up, k):
    while up[k] != k:
        up[k] = up[up[k]]
        k = up[k]
    return k


def _attached(a, b):
    if any(l > h+NEAR or m > i+NEAR for l, h, m, i in zip(a[4], b[5], b[4], a[5])):
        return False
    return bool(a[3].overlap(b[3])) or any(d[3].find_nearest(p, NEAR)[0] is not None for s, d in ((a, b), (b, a)) for p in s[2]) \
        or any(_inside(s[2][0], *d[3:]) for s, d in ((a, b), (b, a)))


def rest_faults(meshes):
    """The pose in the scene now: (groups of whole parts that touch nothing else, places where two materials share a plane, faults in words)."""
    pieces = _pieces(meshes)
    up = {i: i for i in range(len(pieces))}
    for i, a in enumerate(pieces):
        for j in range(i):
            if _top(up, i) != _top(up, j) and _attached(a, pieces[j]):
                up[_top(up, j)] = _top(up, i)
    groups = {}
    for i in up:
        groups.setdefault(_top(up, i), []).append(i)
    groups = sorted(groups.values(), key=lambda g: -sum(len(pieces[i][1]) for i in g))
    home = {}      # a part is where most of it is; the rest of it, if it is elsewhere, hangs in the air
    for k, g in enumerate(groups):
        for i in g:
            home.setdefault(pieces[i][0], k)
    said, loose = [], []
    for k, g in enumerate(groups):
        names = sorted({pieces[i][0] for i in g})
        if k and all(home[n] != k for n in names):
            at = [round((min(pieces[i][4][c] for i in g)+max(pieces[i][5][c] for i in g))/2, 3) for c in range(3)]
            said.append(f"a piece of {' and '.join(names)} hangs in the air at {at}")
        elif k:
            loose.append(names)
    return loose, _same_plane(pieces), said


def _same_plane(pieces):
    floor = min(p[4][2] for p in pieces)
    corners = [p for piece in pieces for t, _ in piece[1] for p in t]
    owner = [(i, mat) for i, piece in enumerate(pieces) for _, mat in piece[1]]
    tree = BVHTree.FromPolygons(corners, [(i, i+1, i+2) for i in range(0, len(corners), 3)])
    found = {}
    for k, (i, mat) in enumerate(owner):
        a, b, c = corners[3*k:3*k+3]
        normal = (b-a).cross(c-a)
        area = normal.length/2
        normal.normalize()
        middle = (a+b+c)/3
        for p in (middle, *((middle+q)/2 for q in (a, b, c))):
            if normal.z < -.99 and p.z < floor+.002:      # it stands on this
                continue
            for _, other, n, _ in tree.find_nearest_range(p, FLUSH):
                j, second = owner[n]
                if j != i and second != mat and other.dot(normal) > .9999 and not any(_inside(p+normal*.002, *q[3:]) for q in pieces):
                    row = found.setdefault(tuple(sorted(((pieces[i][0], mat or ''), (pieces[j][0], second or '')))), [0, p])     # the smaller face finds what the larger one's samples miss
                    row[0] += area/4
                    break
    return [f"{a} ({m}) and {b} ({n}) at {[round(x, 3) for x in p]}" for ((a, m), (b, n)), (area, p) in found.items() if area > 1e-4]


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
                (_, _, lo, hi, _), (_, _, low, high, _) = (shapes[bpy.data.objects[n]] for n in args[:2])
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
