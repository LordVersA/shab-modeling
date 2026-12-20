"""Consume an upstream skeleton FBX with its own aligned geometry, without CUDA."""
from pathlib import Path
import sys
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from shab_modeling import joint, select, export
from shab_modeling.rig import bind

if not bpy.app.background:
    raise RuntimeError("Run in a fresh background process")
source, dest = sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(Path(source).resolve(strict=True)))
scene = bpy.context.scene
rig, = [o for o in scene.objects if o.type=='ARMATURE']
meshes = [o for o in scene.objects if o.type=='MESH']
root = joint("RigAsset")
if rig.parent:
    raise ValueError("Expected UniRig's unparented armature")
rig.parent = root
for obj in meshes:
    if not obj.data.uv_layers:
        select([obj])
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(island_margin=.002)
        bpy.ops.object.mode_set(mode='OBJECT')
    for modifier in list(obj.modifiers):
        if modifier.type == "ARMATURE" and modifier.object == rig and not obj.vertex_groups:
            obj.modifiers.remove(modifier)
    bind(obj,rig)
export(root,dest)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(Path(dest,'asset.glb').resolve()),disable_bone_shape=True)
for obj in bpy.context.scene.objects:
    if obj.type=='MESH':
        assert obj.find_armature() and all(abs(sum(g.weight for g in v.groups)-1)<.001 for v in obj.data.vertices)
        print("PASS",len(obj.find_armature().data.bones),"bones",len(obj.data.vertices),"weighted vertices")
