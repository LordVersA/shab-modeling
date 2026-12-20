"""Offline checks for generated UVs, actual camera renders and UniRig command wiring."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
from unirig import read_glb, check_skin, predict

base = Path(__file__).resolve().parent
sample = base/'out/native/asset.glb'
for folder in [sample.parent, sample.parent/'lod1', sample.parent/'lod2']:
    doc = read_glb(folder/'asset.glb')
    assert all(m['pbrMetallicRoughness']['baseColorTexture']['texCoord']==1 for m in doc['materials'])
    assert all('TEXCOORD_1' in p['attributes'] for m in doc['meshes'] for p in m['primitives'])
views = base/'out/proc-cpu'
poses = json.loads((views/'cameras.json').read_text())['cam_to_world']
assert len(poses) == len({p.read_bytes() for p in views.glob('rgb_*.png')}) == 4
rig = base/'out/giraffe/asset.glb'
check_skin(rig)
assert len(read_glb(rig)['skins'][0]['joints']) == 30
try:
    check_skin(sample)
except ValueError:
    pass
else:
    raise AssertionError('Accepted unweighted mesh')
# Simulate only the CUDA process boundary. Real GLB fixtures exercise output validation.
calls = []
def simulate(args,cwd,check):
    if args[0]=='python':
        return
    calls.append(Path(args[1]).stem)
    target = cwd / args[-1]
    src = cwd / args[args.index('--source' if calls[-1]=='merge' else '--input')+1]
    assert check and src.is_file()
    target.write_bytes(rig.read_bytes() if target.suffix=='.glb' else b'x'*64)

with TemporaryDirectory() as tmp, patch('unirig.subprocess.run',side_effect=simulate):
    dest = Path(tmp)/"spaces & punctuation"
    predict(sample,dest,base/'.deps/UniRig',42)
    assert calls == ['generate_skeleton','generate_skin','merge']
    check_skin(dest/'asset.glb')
print('PASS xatlas, BlenderProc, local binding and simulated GPU stage handoff')
