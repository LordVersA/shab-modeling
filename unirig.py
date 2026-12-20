"""Drive upstream UniRig's two-stage predictor in its own CUDA environment."""
import argparse
import json
from pathlib import Path
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory


def read_glb(path):
    with path.open('rb') as f:
        magic, version, length, size, kind = struct.unpack('<4sIII4s', f.read(20))
        if (magic,version,kind) != (b'glTF',2,b'JSON') or length != path.stat().st_size or size > length-20:
            raise ValueError(f'Invalid GLB: {path}')
        return json.loads(f.read(size))


def check_skin(path):
    data = read_glb(path)
    for node in data['nodes']:
        if 'skin' in node and 'mesh' in node and data['skins'][node['skin']]['joints']:
            primitives = data['meshes'][node['mesh']]['primitives']
            if primitives and all({'JOINTS_0','WEIGHTS_0'} <= p['attributes'].keys() for p in primitives):
                return
    raise ValueError('No weighted mesh in UniRig output')


def predict(asset, dest, repo, seed):
    data = read_glb(asset)
    if not data.get('meshes') or data.get('skins'):
        raise ValueError('Supply an unrigged GLB')
    if any('uri' in item and not item['uri'].startswith('data:')
           for key in ('buffers','images') for item in data.get(key,[])):
        raise ValueError('Embed all textures and buffers before rigging')
    if not (repo/'launch/inference/generate_skin.sh').is_file():
        raise FileNotFoundError('Install UniRig first or specify --repo')
    subprocess.run(['python','-c',
        'import torch, spconv, flash_attn, bpy; assert torch.cuda.is_available(), "UniRig needs CUDA"'],
        cwd=repo,check=True)
    dest.mkdir(parents=True,exist_ok=False)
    # The upstream shell launchers use eval and join paths to a cache root.
    # Only give them generated relative names, never user-supplied paths.
    with TemporaryDirectory(prefix='shab_',dir=repo) as tmp:
        job = Path(tmp).name
        source = f'{job}/input.glb'
        skeleton = f'{job}/skeleton.fbx'
        skin = f'{job}/skin.fbx'
        result = f'{job}/asset.glb'
        shutil.copyfile(asset,repo/source)
        cache = repo/'tmp'/job
        try:
            for stage, args, output in (
                ('generate_skeleton',['--input',source,'--seed',str(seed)],skeleton),
                ('generate_skin',['--input',skeleton,'--seed',str(seed)],skin),
                ('merge',['--source',skin,'--target',source],result)):
                subprocess.run(['bash',f'launch/inference/{stage}.sh',*args,'--output',output],
                               cwd=repo,check=True)
                file = repo/output
                if not file.is_file() or file.stat().st_size < 32:
                    raise RuntimeError(f'{stage} produced no usable output')
                if output == result:
                    check_skin(file)
                shutil.copyfile(file,dest/file.name)
        finally:
            if cache.is_dir() and not cache.is_symlink():
                shutil.rmtree(cache)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('asset',type=Path)
    parser.add_argument('dest',type=Path)
    parser.add_argument('--repo',type=Path,default=Path(__file__).parent/'.deps/UniRig')
    parser.add_argument('--seed',type=int,default=42)
    args = parser.parse_args()
    predict(args.asset,args.dest,args.repo.resolve(),args.seed)
