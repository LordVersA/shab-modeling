"""Rest bones are supplied in armature space. Bind before posing."""
from mathutils import Vector
import bpy
from . import check_name, select


def skeleton(parent, name, bones):
    if not bones:
        raise ValueError("Provide ordered bones")
    for label in (name, *(b[0] for b in bones)):
        check_name(label)
    data = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(rig)
    rig.parent = parent
    select([rig])
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        for label, ancestor, head, tail in bones:
            if label in data.edit_bones or (Vector(head)-Vector(tail)).length < 1e-5:
                raise ValueError(label)
            bone = data.edit_bones.new(label)
            bone.head, bone.tail = head, tail
            if ancestor:
                bone.parent = data.edit_bones[ancestor]
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    return rig


def bind(mesh, rig, *, bones=None, softness=.055):
    """Normalized distance weights with at most four influences, in rest pose."""
    if mesh.vertex_groups or mesh.modifiers or softness <= 0 or bones == []:
        raise ValueError("Expected unbound mesh, positive softness and deform bones")
    bpy.context.view_layer.update()
    world = mesh.matrix_world.copy()
    local = rig.matrix_world.inverted() @ world
    segments = []
    for name in bones if bones is not None else rig.data.bones.keys():
        b = rig.data.bones[name]
        direction = b.tail_local-b.head_local
        segments.append((b.head_local, direction, mesh.vertex_groups.new(name=name)))
    for v in mesh.data.vertices:
        p = local @ v.co
        scores = []
        for a, d, group in segments:
            t = min(1,max(0,(p-a).dot(d)/d.length_squared))
            scores.append((1/((p-a-d*t).length_squared+softness**2)**2,group))
        best = sorted(scores,key=lambda item:-item[0])[:4]
        total = sum(w for w,_ in best)
        for w,group in best:
            group.add([v.index],w/total,'REPLACE')
    mesh.parent = rig
    mesh.matrix_world = world
    mesh.modifiers.new('Skin','ARMATURE').object = rig


def expression(mesh, name, offset, keys=()):
    """Offset each basis vertex in mesh space, with optional (frame, weight) pairs."""
    if not mesh.data.shape_keys:
        mesh.shape_key_add(name="Basis")
    if name in mesh.data.shape_keys.key_blocks:
        raise ValueError(name)
    key = mesh.shape_key_add(name=name, from_mix=False)
    for vertex in key.data:
        vertex.co += Vector(offset(vertex.co.copy()))
    for frame, amount in keys:
        if not 0 <= amount <= 1:
            raise ValueError("Shape weight outside 0..1")
        key.value = amount
        key.keyframe_insert(data_path="value",frame=frame)
    return key
