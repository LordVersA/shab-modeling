"""Static inspection views of a GLB in the dedicated BlenderProc environment."""
import argparse
import os
import sys
import json
from pathlib import Path
from tempfile import TemporaryDirectory

deps = Path(__file__).resolve().parent/'.deps'
os.environ['USE_EXTERNAL_BPY_MODULE'] = '1'
os.environ.setdefault('MPLCONFIGDIR', str(deps/'mpl'))
# BlenderProc removes its own parent from sys.path during initialization.
sys.path.insert(0,str(deps/'BlenderProc'))
import blenderproc as bproc
import bpy
import numpy as np
from mathutils import Vector

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('asset',type=Path)
parser.add_argument('output',type=Path)
parser.add_argument('--views',type=int,default=4,choices=range(1,33))
args = parser.parse_args()
source = args.asset.resolve(strict=True)
dest = args.output.resolve()
if source.suffix.lower() != '.glb':
    parser.error('Use a GLB file')
with TemporaryDirectory() as tmp:
    bproc.init(temp_dir=tmp)
    scene = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=str(source),disable_bone_shape=True)
    for obj in list(scene.objects):
        if obj.type in {'LIGHT','CAMERA'} and obj != scene.camera:
            bpy.data.objects.remove(obj,do_unlink=True)
        elif obj.type == 'MESH' and obj.data.shape_keys:
            obj.data.shape_keys.animation_data_clear()
        obj.animation_data_clear()
    scene.frame_start = scene.frame_end = 0
    bpy.context.view_layer.update()
    corners = np.array([obj.matrix_world @ Vector(v) for obj in scene.objects
                        if obj.type=='MESH' for v in obj.bound_box])
    center = (corners.min(0)+corners.max(0))/2
    radius = np.linalg.norm(corners-center,axis=1).max()
    if not np.isfinite(radius) or radius <= 0:
        raise ValueError('Invalid bounds')
    bproc.camera.set_resolution(512,512)
    bproc.camera.set_intrinsics_from_blender_params(lens=45,clip_start=radius*.01,clip_end=radius*20)
    poses = []
    for angle in np.linspace(.4,2*np.pi+.4,args.views,endpoint=False):
        pos = center+radius*3.1*np.array([np.sin(angle),-np.cos(angle),.42])
        rotation = bproc.camera.rotation_from_forward_vec(center-pos)
        pose = bproc.math.build_transformation_mat(pos,rotation)
        bproc.camera.add_camera_pose(pose)
        poses.append(pose.tolist())
    for delta,power in [((-2,-3,4),400),((2,2,3),350)]:
        light = bproc.types.Light()
        light.set_type("POINT")
        light.set_location(center+radius*np.array(delta))
        light.set_energy(float(power*radius**2))
    bproc.renderer.set_render_devices(use_only_cpu=True)
    bproc.renderer.set_max_amount_of_samples(8)
    bproc.renderer.set_output_format('PNG')
    dest.mkdir(parents=True,exist_ok=False)
    bproc.renderer.render(output_dir=str(dest),return_data=False,verbose=True)
    if len(list(dest.glob('rgb_*.png'))) != args.views:
        raise RuntimeError("Missing rendered views")
    (dest/'cameras.json').write_text(json.dumps(dict(cam_to_world=poses,
        K=bproc.camera.get_intrinsics_as_K_matrix().tolist()),indent=2))
