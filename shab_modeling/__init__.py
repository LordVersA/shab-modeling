"""Small, Blender-native modeling toolkit. Positions are parent-local metres."""
from contextlib import contextmanager
from math import isfinite, pi
from pathlib import Path
import json

import bmesh
import bpy
from mathutils import Vector
from .astra import Geometry, material
from .checks import check_list


def texture(mat, *, color=None, roughness=None, normal=None):
    """Attach glTF-friendly external images to an Astra material."""
    tree = mat.node_tree
    shader = tree.nodes["Principled BSDF"]
    for row, (socket, path) in enumerate(zip(("Base Color", "Roughness", "Normal"),
                                              (color, roughness, normal))):
        if not path:
            continue
        image = bpy.data.images.load(str(Path(path).resolve()), check_existing=False)
        image.colorspace_settings.name = "sRGB" if row == 0 else "Non-Color"
        image.pack()
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        node.location = (-900, 400 - row * 340)
        if socket == "Normal":
            convert = tree.nodes.new("ShaderNodeNormalMap")
            convert.location = (-560, -280)
            tree.links.new(node.outputs["Color"], convert.inputs["Color"])
            node = convert
        tree.links.new(node.outputs[0], shader.inputs[socket])
    return mat


def check_name(name):
    """three.js rewrites these characters on load, so lookups by name would fail."""
    if not name or any(c.isspace() or c in '[].:/' for c in name):
        raise ValueError(f"Use letters, digits, _ or - in node name {name!r}")
    if name in bpy.data.objects:
        raise ValueError(f"Duplicate node {name}")


def joint(name, parent=None, at=(0, 0, 0)):
    check_name(name)
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = at
    obj.empty_display_size = 0.04
    return obj


@contextmanager
def part(name, parent, at=(0, 0, 0), *, segments=2, unwrap=True, smooth_angle=None):
    """Batch solids with one motion into one mesh. Geometry is pivot-local."""
    check_name(name)
    g = Geometry(segments)
    try:
        yield g
        bm = g.work
        if not bm.faces or any(not e.is_manifold for e in bm.edges):
            raise ValueError(f"{name}: expected closed solids")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        if any(f.calc_area() <= 1e-12 for f in bm.faces):
            raise ValueError(f"{name}: degenerate face")
        if smooth_angle is not None:
            if not 0 < smooth_angle <= pi:
                raise ValueError("Smoothing cutoff is in radians")
            bm.normal_update()
            for f in bm.faces:
                f.smooth = True
            for edge in bm.edges:
                edge.smooth = edge.calc_face_angle() < smooth_angle
        mesh = bpy.data.meshes.new(name)
        for mat in g.slots:
            mesh.materials.append(mat)
        bm.to_mesh(mesh)
        mesh.update()
    finally:
        g.work.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = at
    if unwrap:
        select([obj])
        bpy.ops.object.mode_set(mode='EDIT')
        try:
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.smart_project(angle_limit=pi/3, island_margin=0.008,
                                     margin_method='FRACTION', scale_to_bounds=True)
        finally:
            bpy.ops.object.mode_set(mode='OBJECT')


def select(nodes):
    bpy.ops.object.select_all(action='DESELECT')
    for o in nodes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = nodes[0]


def lathe(g, profile, mat, sides=24):
    """Revolve (radius, z) rings about Z with flat end caps."""
    from math import cos, sin, tau
    if sides < 3 or any(r <= 0 for r, z in profile):
        raise ValueError("Use positive radii and at least three sides")
    g.loft([[(r*cos(tau*i/sides), r*sin(tau*i/sides), z)
             for i in range(sides)] for r, z in profile], mat)


def animate(node, channel, keys):
    if channel not in ('rotation_euler', 'location', 'scale'):
        raise ValueError(channel)
    for frame, value in keys:
        setattr(node, channel, value)
        node.keyframe_insert(data_path=channel, frame=frame)


def export(root, directory, *, budget=50000, animated=False, checks=(), jpeg=False):
    """Export a root subtree into a fresh output folder, leaving other objects out. jpeg: roughness pictures too, a quarter of the bytes."""
    nodes = [root, *root.children_recursive]
    check_list(checks, {o.name for o in nodes})
    scene = bpy.context.scene
    scene.frame_set(scene.frame_start)
    meshes = [o for o in nodes if o.type == 'MESH']
    if not meshes:
        raise ValueError("Empty asset")
    tris = 0
    bounds = []
    sizes = {}
    for o in meshes:
        if any(mod.type != 'ARMATURE' or mod.object not in nodes for mod in o.modifiers):
            raise ValueError(f"{o.name}: apply modifiers before checking triangle budget")
        m = o.data
        uv = m.uv_layers.active
        if not uv or not all(isfinite(x) for p in uv.data for x in p.uv):
            raise ValueError(f"{o.name}: invalid UVs")
        coords = [Vector(p.uv) for p in uv.data]
        for t in m.loop_triangles:
            a, b, c = (coords[i] for i in t.loops)
            if t.area <= 1e-12 or abs((b-a).cross(c-a)) < 1e-12:
                raise ValueError(f"{o.name}: degenerate triangle or UV")
        tris += len(m.loop_triangles)
        box = [o.matrix_world @ Vector(v) for v in o.bound_box]
        bounds.extend(box)
        sizes[o.name] = [len(m.loop_triangles), *(round(f(v), 4) for f in (min, max) for v in zip(*box))]
    if tris > budget:
        raise ValueError(f"{tris} triangles exceed budget {budget}")
    report = dict(triangles=tris, meshes=len(meshes), materials=len({m.name for o in meshes for m in o.data.materials}),
                  dimensions_m=[max(v)-min(v) for v in zip(*bounds)],
                  parents={o.name: o.parent.name if o.parent else None for o in nodes}, checks=checks, parts=sizes)
    dest = Path(directory).resolve()
    dest.mkdir(parents=True, exist_ok=False)
    select(nodes)
    path = dest/'asset.glb'
    result = bpy.ops.export_scene.gltf(filepath=str(path), use_selection=True,
        export_format='GLB', export_image_format='JPEG' if jpeg else 'AUTO', export_extras=True, export_animations=animated,
        export_animation_mode='SCENE', export_anim_scene_split_object=False, export_frame_range=True)
    if 'FINISHED' not in result or not path.is_file():
        raise RuntimeError("GLB export failed")
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(dest/'source.blend'), copy=True):
        raise RuntimeError('Blend save failed')
    report['bytes'] = path.stat().st_size
    (dest/'report.json').write_text(json.dumps(report, indent=2))
    print(report)
    return report
