#!/bin/sh
set -eu
cd "$(dirname "$0")"
dest=${1:-out/check}
mkdir -p "$(dirname "$dest")"
mkdir "$dest"
run_blender() {
  blender -b --factory-startup --python-exit-code 1 -P "$@"
}
run_blender test_geometry.py
run_blender test_motion.py
run_blender test_rest.py
for asset in chest jar puppet block atlas; do
  run_blender build.py -- "examples/$asset.py" "$dest/$asset"
done
run_blender verify.py -- --root "$dest" --preview
