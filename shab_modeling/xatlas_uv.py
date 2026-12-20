"""Use xatlas-python's native chart generator without splitting Blender vertices."""
from pathlib import Path
import sys
import bmesh
import numpy as np


def pack(objects, size, padding):
    env = Path(__file__).resolve().parents[1]/'.deps/env/lib'
    sys.path.append(str(env/f'python{sys.version_info.major}.{sys.version_info.minor}/site-packages'))
    try:
        import xatlas
    finally:
        sys.path.pop()
    atlas = xatlas.Atlas()
    faces = []
    for obj in objects:
        mesh = obj.data
        if mesh.shape_keys or obj.modifiers:
            raise ValueError("Pack before rigging or adding shape keys")
        # A seam can cross an n-gon. Store a UV per triangle corner.
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            bm.to_mesh(mesh)
            mesh.update()
        finally:
            bm.free()
        points = np.array([obj.matrix_world @ v.co for v in mesh.vertices],dtype=np.float32)
        indices = np.array([p.vertices[:] for p in mesh.polygons],dtype=np.uint32)
        atlas.add_mesh(points,indices)
        faces.append(indices)
    options = xatlas.PackOptions()
    options.resolution = size
    options.padding = padding
    atlas.generate(pack_options=options)
    if atlas.atlas_count != 1:
        raise ValueError("Expected one atlas, increase size or reduce padding")
    for i, obj in enumerate(objects):
        mapping, indices, uv = atlas[i]
        if not np.array_equal(mapping[indices],faces[i]) or not np.isfinite(uv).all():
            raise ValueError(f"{obj.name}: invalid xatlas corner correspondence")
        layer = obj.data.uv_layers['Atlas']
        layer.data.foreach_set("uv",np.ascontiguousarray(uv[indices].ravel(),dtype=np.float32))
        obj.data.update()
