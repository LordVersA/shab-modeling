#!/bin/sh
# One model, start to finish: build, check, contact sheets in the real engine.  ./make.sh old_door
# The recipe is examples/<name>.py here, or models/<name>/recipe.py in a checkout of shab-models beside this folder.
# SHAPE=a ./make.sh old_door builds variant a of a recipe that has variants
set -eu
cd "$(dirname "$0")"
name=${1:?usage: ./make.sh <recipe name>}
recipe="examples/$name.py"
[ -f "$recipe" ] || recipe="../shab-models/models/$name/recipe.py"
[ -f "$recipe" ] || { echo "no recipe called $name" >&2; exit 1; }
dest="$PWD/out/make/$name/$(date +%m%d-%H%M%S)${SHAPE:+-$SHAPE}"
mkdir -p "$(dirname "$dest")"
run() {
  log="$dest.log"
  blender -b --factory-startup --python-exit-code 1 -P "$@" >"$log" 2>&1 || { tail -25 "$log" >&2; exit 1; }
  grep -E "^(\{'triangles|TOUCHING|LOOSE|FLICKER|CHANGED|PASS)" "$log" || true
}
run build.py -- "$recipe" "$dest"
run verify.py -- --model "$dest"
cd ../3d/future 2>/dev/null || { echo "no review stage here: the model is in $dest"; exit 0; }
node review/review.mjs "$dest/asset.glb" "$dest/review"
