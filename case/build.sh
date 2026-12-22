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
for piece in pcb metal gold yellow black brown white; do
  make_stl "$tmp/board-$piece.stl" -D 'part="board"' -D "piece=\"$piece\""
done
for piece in pcb metal solder gold yellow black white; do
  make_stl "$tmp/mic-$piece.stl" -D 'part="mic"' -D "piece=\"$piece\""
done
uv run --quiet render.py "$tmp" renders
