#!/usr/bin/env bash
# Rebuilds stl/ and renders/ from case.scad. Needs OpenSCAD and uv.
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

make_stl() { # output file, then OpenSCAD settings
  local out=$1
  shift
  openscad --export-format binstl "$@" -o "$out" case.scad 2>"$tmp/log" || { cat "$tmp/log" >&2; exit 1; }
  [[ -s $out ]] || { echo "$out is empty" >&2; exit 1; }
}

mkdir -p stl renders
make_stl stl/shell.stl -D 'part="shell_print"'
make_stl stl/plate.stl -D 'part="plate"'
make_stl stl/fit-test.stl -D 'part="fit_test"'

for part in shell plate screws; do make_stl "$tmp/$part.stl" -D "part=\"$part\""; done
for part in board mic; do
  for piece in pcb metal black; do
    make_stl "$tmp/$part-$piece.stl" -D "part=\"$part\"" -D "piece=\"$piece\""
  done
done
uv run --quiet render.py "$tmp" renders
