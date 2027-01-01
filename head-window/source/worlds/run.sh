#!/bin/sh
# run.sh name scene.blend : convert a Blender scene, with settings from name.json, into ../../models/name
set -e
cd "$(dirname "$0")"; W=$PWD/work/$1
[ -f rast.so ] || cc -O3 -shared -fPIC rast.c -o rast.so -lm
for stage in geo render tone; do python -I world.py "$2" "$W" "$PWD/$1.json" $stage; done
python -I pack.py "$W" "../../models/$1" 84
npx @gltf-transform/cli draco "$W/raw.glb" "../../models/$1/scene.glb" --quantize-position 16 --quantize-texcoord 14
