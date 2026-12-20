#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p .deps
checkout() {
    dir=".deps/${1##*/}"
    if [ ! -e "$dir" ]; then
        git init -q "$dir"
        git -C "$dir" remote add origin "https://github.com/$1.git"
        git -C "$dir" fetch --depth 1 origin "$2"
        git -C "$dir" checkout -q --detach FETCH_HEAD
    fi
    if [ "$(git -C "$dir" rev-parse HEAD)" != "$2" ]; then
        echo "Expected $dir at $2. Existing checkout left untouched." >&2
        exit 1
    fi
}
case "${1:-all}" in
    xatlas|blenderproc|unirig|all) ;;
    *) echo "Use xatlas, blenderproc, unirig or all" >&2; exit 2 ;;
esac
if [ "${1:-all}" = all ] || [ "$1" = xatlas ]; then
    [ -x .deps/env/bin/python ] || uv venv --python 3.13 .deps/env
    uv pip install --python .deps/env/bin/python xatlas==0.0.11
fi
if [ "${1:-all}" = all ] || [ "$1" = blenderproc ]; then
    checkout DLR-RM/BlenderProc 76bd8b82ee19489843578ff045298642197bf883
    [ -x .deps/proc/bin/python ] || uv venv --python 3.11 .deps/proc
    uv pip install --python .deps/proc/bin/python -r proc-requirements.txt
fi
if [ "${1:-all}" = all ] || [ "$1" = unirig ]; then
    checkout VAST-AI-Research/UniRig 6793c6640ff01c8fb389f3993434124bb43d2933
    echo "UniRig source ready. Prediction requires the separate upstream CUDA environment."
fi
