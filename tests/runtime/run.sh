#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "$0")/../.." && pwd)"
out="$(mktemp -d)"
trap 'rm -rf -- "$out"' EXIT

cd "$root"
for component in nand hfs lwvm vsvfl yaftl; do
  "${CC:-cc}" -m32 -std=gnu17 -O1 -g -ffreestanding -fshort-enums \
    -ffunction-sections -fdata-sections -fsanitize=undefined -fno-sanitize-recover=all \
    -Iincludes -Iarch-arm/includes -Iplat-a4/includes \
    -Ivfl-vsvfl/includes -Iftl-yaftl/includes \
    "tests/runtime/$component.c" -Wl,--gc-sections -o "$out/$component"
  "$out/$component"
  printf '%s: PASS\n' "$component"
done
