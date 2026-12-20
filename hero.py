"""The standard picture of a finished model, the same studio for every one: hero.jpg, 2048 x 2048, seen from the front right at its first frame.
blender -b --factory-startup --python-exit-code 1 -P hero.py -- model.glb folder     a model without motion also gets motion.mp4, one turn. Needs ffmpeg."""
import subprocess
import sys
from math import cos, radians, sin, tau
from pathlib import Path
from tempfile import TemporaryDirectory
import bpy
from mathutils import Vector

SIZE, TURN, SECONDS = 2048, 720, 4
YAW, ELEV, AIR = radians(30), radians(17), 1.1     # camera: to the right, up, room around the model
PAPER = '0xd8d3ca'

model, dest = sys.argv[sys.argv.index('--')+1:]
dest = Path(dest).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
bpy.ops.import_scene.gltf(disable_bone_shape=True, filepath=str(Path(model).resolve()))
moves = bool(bpy.data.actions)
scene.frame_set(0)
deps = bpy.context.evaluated_depsgraph_get()
points = [o.evaluated_get(deps).matrix_world @ v.co for o in scene.objects if o.type == 'MESH' for v in o.evaluated_get(deps).data.vertices]
low, high = (Vector(f(c) for c in zip(*points)) for f in (min, max))
mid, R = (low+high)/2, (high-low).length/2

turn = bpy.data.objects.new('Turn', None)
scene.collection.objects.link(turn)
turn.location = mid
bpy.context.view_layer.update()
for o in [o for o in scene.objects if o.parent is None and o is not turn]:
    o.parent, o.matrix_parent_inverse = turn, turn.matrix_world.inverted()

bpy.ops.mesh.primitive_plane_add(size=R*60, location=(mid.x, mid.y, low.z-R*.001))
bpy.context.object.is_shadow_catcher = True
for at, power, size in (((1.6, -2.2, 2.6), 150, 1.2), ((-2.6, -1.8, 1.2), 45, 3), ((-.8, 2.4, 2.6), 70, 1.5)):
    bpy.ops.object.light_add(type='AREA', location=mid+Vector(at)*R)
    lamp = bpy.context.object
    lamp.data.energy, lamp.data.size = power*R*R, size*R
    lamp.rotation_euler = (mid-lamp.location).to_track_quat('-Z', 'Y').to_euler()
scene.world = bpy.data.worlds.new('Studio')
scene.world.color = (.42, .43, .45)

bpy.ops.object.camera_add()
cam = scene.camera = bpy.context.object
cam.data.lens, cam.data.clip_start, cam.data.clip_end = 70, R*.01, R*100
out = Vector((sin(YAW)*cos(ELEV), -cos(YAW)*cos(ELEV), sin(ELEV)))
cam.rotation_euler = out.to_track_quat('Z', 'Y').to_euler()
r = scene.render
r.engine, r.film_transparent, r.image_settings.file_format = 'CYCLES', True, 'PNG'
r.image_settings.color_mode = 'RGBA'
scene.view_settings.view_transform = 'Standard'
scene.cycles.use_denoising = True
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type != 'CPU'
    scene.cycles.device = 'GPU'
except TypeError:
    pass     # no Metal here: the processor gives the same picture


def frame(around):
    """Stand where everything in `around` is in the picture."""
    bpy.context.view_layer.update()
    at, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), [c for p in around for c in p])
    cam.location = mid+(at-mid)*AIR


def ffmpeg(size, *args):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color={PAPER}:s={size}x{size}:r=30', *map(str, args)], check=True)


with TemporaryDirectory() as tmp:
    r.resolution_x = r.resolution_y = SIZE
    scene.cycles.samples = 192
    frame(points)
    r.filepath = f'{tmp}/hero.png'
    bpy.ops.render.render(write_still=True)
    ffmpeg(SIZE, '-i', r.filepath, '-filter_complex', '[0][1]overlay=format=rgb', '-frames:v', 1, '-q:v', 2, '-pix_fmt', 'yuvj444p', dest/'hero.jpg')
    if not moves:
        r.resolution_x = r.resolution_y = TURN
        scene.cycles.samples = 24
        wide = max(Vector((p.x-mid.x, p.y-mid.y)).length for p in points)
        frame([Vector((mid.x+wide*cos(a*tau/24), mid.y+wide*sin(a*tau/24), z)) for a in range(24) for z in (low.z, high.z)])
        frames = SECONDS*30
        for i in range(frames):
            turn.rotation_euler.z = tau*i/frames
            r.filepath = f'{tmp}/{i:04d}.png'
            bpy.ops.render.render(write_still=True)
        ffmpeg(TURN, '-framerate', 30, '-i', f'{tmp}/%04d.png', '-filter_complex', '[0][1]overlay=shortest=1:format=rgb,format=yuv420p', '-crf', 18, dest/'motion.mp4')
print('HERO', dest/'hero.jpg')
