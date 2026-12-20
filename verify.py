"""Re-import demo GLBs. Optionally render the actual imported geometry. --model FOLDER checks one new model only."""
import sys
import json
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shab_modeling.checks import motion_faults, rest_faults



def changed(folder, parts):
    """Against the build before this one: what is new, gone, or has another place, size or triangle count."""
    shape = folder.name.split('-')[2:]
    old = [f for f in sorted(folder.parent.glob('*/report.json')) if f.parent.name < folder.name and f.parent.name.split('-')[2:] == shape]
    was = json.loads(old[-1].read_text()).get('parts') if old else None
    if was is not None:
        print(f"CHANGED since {old[-1].parent.name}:", "; ".join(
            f"{n} new" if n not in was else f"{n} gone" if n not in parts else f"{n} {was[n]} -> {parts[n]}"
            for n in sorted({*was, *parts}) if was.get(n) != parts.get(n)) or "nothing")


base = Path(__file__).parent / "out"
if "--root" in sys.argv:
    base = Path(sys.argv[sys.argv.index("--root")+1]).resolve()
names = ("chest", "jar", "puppet", "block", "atlas", "atlas/lod1", "atlas/lod2")
if "--model" in sys.argv:
    names = (str(Path(sys.argv[sys.argv.index("--model")+1]).resolve()),)
for name in names:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = base / name
    scene = bpy.context.scene
    scene.render.fps = 30
    bpy.ops.import_scene.gltf(disable_bone_shape=True, filepath=str(folder/'asset.glb'))
    objects = bpy.data.objects
    meshes = [o for o in objects if o.type == "MESH"]
    report = json.loads((folder/"report.json").read_text())
    print(name, [(o.name,len(o.data.loop_triangles)) for o in meshes],report["triangles"])
    assert sum(len(o.data.loop_triangles) for o in meshes) == report["triangles"]
    assert len(meshes) == report["meshes"] and all(o.data.uv_layers.active for o in meshes)
    scene.frame_set(0)
    loose, flicker, faults = rest_faults(meshes)
    if "--model" in sys.argv:
        changed(folder, report.get("parts", {}))
        print("LOOSE", loose)
        print("FLICKER", flicker)
    assert not faults, f"{name}: " + "; ".join(faults)
    if bpy.data.actions:
        last = max(a.frame_range[1] for a in bpy.data.actions)
        scene.frame_start, scene.frame_end = 0, round(last)
        touching, faults = motion_faults(meshes, report.get("checks", ()))
        if "--model" in sys.argv:
            print("TOUCHING AT FRAME 0", touching)
        assert not faults, f"{name}: " + "; ".join(faults)
    if name == "chest":
        lid, grip = objects["Hinge"], objects["Grip"]
        assert objects["Lid"].parent == grip.parent == lid
        def pose(frame):
            scene.frame_set(frame)
            return lid.matrix_world.translation.copy(), grip.matrix_world.translation.copy()
        p, a = pose(0)
        q, b = pose(30)
        r, c = pose(60)
        assert (p-q).length < 1e-5 and (p-r).length < 1e-5
        assert b.z > a.z + .08 and (a-c).length < .001
        assert abs((a-p).length - (b-q).length) < 1e-5
    elif name == "jar":
        assert objects["Cover"].parent == objects["Cap"]
        assert any(n.type == 'TEX_IMAGE' and n.image.size[0] == 128
                   for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes)
    elif name == "puppet":
        face = next(m for m in meshes if m.data.shape_keys).data.shape_keys.key_blocks
        body = objects['Body']
        assert body.find_armature()
        assert all(abs(sum(g.weight for g in v.groups)-1)<1e-4 for v in body.data.vertices)
        def top(frame):
            scene.frame_set(frame)
            obj = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
            return max(obj.data.vertices,key=lambda v:v.co.z).co.copy()
        straight = top(0)
        scene.frame_set(15)
        assert face["Blink"].value > .99
        assert (top(30)-straight).length > .01 and face["Smile"].value > .99
        assert (top(60)-straight).length < .001
    elif name == "block":
        scene.frame_set(0)
        grip = objects["Shop_Front_Grip"]
        start = grip.matrix_world.translation.copy()
        scene.frame_set(60)
        assert (grip.matrix_world.translation-start).length > .5
        assert objects["Display_Slide_2"].location.y < -.3
        assert objects["Cart_Front_L_Roll"].matrix_basis.to_quaternion().angle > 2
    elif name.startswith('atlas'):
        assert all(len(m.data.uv_layers)==2 for m in meshes)
        assert any(i.size[0]==512 for i in bpy.data.images)
        if name == 'atlas':
            assert report['triangles'] > 0
        else:
            assert report['triangles'] < previous
        previous = report['triangles']
    print("PASS", name)
    if "--preview" not in sys.argv:
        continue
    size, height, frames = {
        "chest": (1,.41,[0,30]), "jar": (.23,.105,[0]),
        "block": (6.6,1.65,[0,60]), "puppet": (1.12,.54,[0,15,30])
    }.get(name,(.48,.13,[0]))
    target = Vector((.7 if name == "block" else 0,1 if name == "block" else 0,height))
    bpy.ops.object.camera_add(location=Vector((1.3,-2.5,1.65))*size)
    cam = scene.camera = bpy.context.object
    cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = (1.65 if name == 'chest' else 1.34)*size
    cam.data.clip_start = .01
    bpy.ops.mesh.primitive_plane_add(size=50)
    for pos, power in [((-2,-3,4),380),((1,2,3),260),((3,-1,1),90)]:
        bpy.ops.object.light_add(type='AREA',location=Vector(pos)*size)
        lamp = bpy.context.object
        lamp.data.energy = power*size**2
        lamp.data.size = 2*size
        lamp.rotation_euler = (target-lamp.location).to_track_quat('-Z','Y').to_euler()
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.color = (.23,.24,.27)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 8
    scene.render.resolution_x = scene.render.resolution_y = 600
    scene.render.resolution_percentage = 100
    for frame in frames:
        scene.frame_set(frame)
        scene.render.filepath = str(folder/f"preview-{frame}.png")
        bpy.ops.render.render(write_still=True)
