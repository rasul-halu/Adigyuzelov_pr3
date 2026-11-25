#!/usr/bin/env sh
# Запуск ассемблера или интерпретатора УВМ.
#   ./run.sh asm programs/spec_test.json out/spec.bin --test
#   ./run.sh vm out/spec.bin out/dump.csv 0-15
set -e
cd "$(dirname "$0")"
tool="$1"
shift || true
case "$tool" in
  asm) PYTHONPATH=src exec python3 -m uvm.assembler "$@" ;;
  vm) PYTHONPATH=src exec python3 -m uvm.interpreter "$@" ;;
  *) echo "Использование: ./run.sh asm|vm <аргументы>" >&2; exit 2 ;;
esac
