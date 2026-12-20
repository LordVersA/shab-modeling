"""Run only in a fresh background Blender process with a trusted recipe."""
import bpy
import sys
import runpy
from pathlib import Path

if not bpy.app.background:
    raise RuntimeError("Run via blender --background")
recipe, directory = sys.argv[sys.argv.index('--')+1:]
sys.path.insert(0, str(Path(__file__).resolve().parent))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
scene.frame_start = 0
scene.frame_end = 60
runpy.run_path(recipe)['build'](directory)
