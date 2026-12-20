"""Run with blender -b --factory-startup --python-exit-code 1 -P test_geometry.py"""
import sys
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from shab_modeling import joint, material, part, export

root = joint("Assembly")
m = material("Test", "#226644")
with part("Details", root) as g:
    g.panel(lambda x,y,z: (x,y,z), 0,0,1,.6,.1,0,.1,m,.02)
    g.bar((0,0,1), (1,1,2), .1,.12,m)
    g.prism(g.rect(0,0,.5,.5), lambda x,y,z:(x,y,z), 3,4,m)
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)/"test"
    try:
        export(root,path,budget=1)
    except ValueError as e:
        assert 'triangles exceed' in str(e)
    else:
        raise AssertionError("Budget ignored")
    assert not path.exists()
    assert export(root,path)['meshes'] == 1
    try:
        export(root,path)
    except FileExistsError:
        pass
    else:
        raise AssertionError("Output overwritten")
print("PASS geometry, budget and overwrite protection")
