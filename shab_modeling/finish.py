"""Atlas baking and rigid mesh reduction for generated assets."""
from math import pi
import bpy
from . import select


def atlas(objects, size=1024, padding=4, *, backend="blender"):
    """Pack all objects together. Keep the original UVs active for source textures."""
    if backend not in ("blender","xatlas"):
        raise ValueError(backend)
    if not objects or padding < 1 or size < 128 or size > 8192 or padding*8 >= size:
        raise ValueError("Invalid atlas settings")
    for obj in objects:
        if obj.type != 'MESH' or obj.data.users != 1 or 'Atlas' in obj.data.uv_layers:
            raise ValueError(f"{obj.name}: need unique mesh without Atlas layer")
    for obj in objects:
        layers = obj.data.uv_layers
        old = layers.active
        layers.active = layers.new(name="Atlas")
        if old is not None:
            old.active_render = True
    select(objects)
    if backend == "xatlas":
        from .xatlas_uv import pack
        bpy.context.view_layer.update()
        return pack(objects,size,padding)
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=pi/3, island_margin=2*padding/size,
                                 margin_method='FRACTION', scale_to_bounds=True)
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.average_islands_scale()
        result = bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION',
                                         margin=padding/size, shape_method='AABB')
        if 'FINISHED' not in result:
            raise RuntimeError("Atlas packing failed")
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')


def bake_color(objects, size=1024, padding=4, *, backend="blender"):
    """Bake a shared sRGB base color, preserving per-material PBR settings."""
    mats = {m for obj in objects for m in obj.data.materials}
    if not mats or any(not m or not m.node_tree or 'Principled BSDF' not in m.node_tree.nodes for m in mats):
        raise ValueError("Expected Principled materials")
    if any(m.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value for m in mats):
        raise ValueError("Diffuse bake requires nonmetal surfaces")
    atlas(objects,size,padding,backend=backend)
    img = bpy.data.images.new("ColorAtlas",width=size,height=size,alpha=False)
    scene = bpy.context.scene
    previous = scene.render.engine, scene.cycles.samples
    targets = {}
    try:
        scene.render.engine = 'CYCLES'
        scene.cycles.samples = 1
        for m in mats:
            nodes = m.node_tree.nodes
            node = nodes.new('ShaderNodeTexImage')
            node.image = img
            nodes.active = node
            targets[m] = node
        result = bpy.ops.object.bake(type='DIFFUSE',pass_filter={'COLOR'},uv_layer='Atlas',
                                     margin=padding,margin_type='EXTEND',use_clear=True)
        if 'FINISHED' not in result:
            raise RuntimeError("Color bake failed")
    finally:
        scene.render.engine, scene.cycles.samples = previous
    img.pack()
    # Keep source materials usable by objects outside the atlas.
    replacements = {}
    for m, target in targets.items():
        m.node_tree.nodes.remove(target)
        copy = m.copy()
        tree = copy.node_tree
        uv = tree.nodes.new('ShaderNodeUVMap')
        uv.uv_map = 'Atlas'
        image = tree.nodes.new('ShaderNodeTexImage')
        image.image = img
        tree.links.new(uv.outputs['UV'],image.inputs['Vector'])
        tree.links.new(image.outputs['Color'],tree.nodes['Principled BSDF'].inputs['Base Color'])
        replacements[m] = copy
    for obj in objects:
        for slot in obj.material_slots:
            slot.material = replacements[slot.material]
    return img


def lods(root, directory, ratios=(.6,.3), *, animated=False):
    """Write independent GLBs from the full-resolution rest meshes."""
    from pathlib import Path
    from . import export
    meshes = [o for o in [root,*root.children_recursive] if o.type == 'MESH']
    if any(o.modifiers or o.data.shape_keys or o.vertex_groups for o in meshes):
        raise ValueError("LOD reduction is restricted to rigid, unmodified meshes")
    if not all(0 < r < 1 for r in ratios):
        raise ValueError("LOD ratios must be between zero and one")
    originals = {o:o.data for o in meshes}
    reports = []
    for level, ratio in enumerate(ratios,1):
        try:
            for obj, original in originals.items():
                if len(original.loop_triangles) < 80:
                    continue
                obj.data = original.copy()
                select([obj])
                mod = obj.modifiers.new("Reduce",'DECIMATE')
                mod.ratio = ratio
                mod.use_collapse_triangulate = True
                try:
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                finally:
                    if 'Reduce' in obj.modifiers:
                        obj.modifiers.remove(obj.modifiers['Reduce'])
                obj.data.set_sharp_from_angle(angle=pi/4)
                if not obj.data.polygons:
                    raise ValueError(f"{obj.name}: reduction removed the mesh")
            reports.append(export(root,Path(directory)/f"lod{level}",animated=animated))
        finally:
            for obj, original in originals.items():
                if obj.data != original:
                    temp = obj.data
                    obj.data = original
                    if not temp.users:
                        bpy.data.meshes.remove(temp)
    return reports
