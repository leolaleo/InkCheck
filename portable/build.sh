#!/bin/sh
set -eu
cd "$(dirname "$0")"
: "${ZIG:=zig}"
"$ZIG" cc -target wasm32-freestanding -O3 -ffast-math -msimd128 -fno-builtin -nostdlib -c reader.c -o reader.o
"$ZIG" wasm-ld --no-entry --allow-undefined --export-memory --strip-all reader.o -o reader.wasm
rm reader.o
