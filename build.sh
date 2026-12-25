#!/bin/sh
# Builds the shared library into the Python package. BLOOD names the compiler (default: blood).
set -eu
cd "$(dirname "$0")"
root=$PWD
: "${BLOOD_DB:=$root/db}"; export BLOOD_DB
case "$(uname -s)" in Darwin) ext=dylib ;; *) ext=so ;; esac
cd blood
"${BLOOD:-blood}" build unidec --emit cdylib --emit-header "$root/blood/unidec.h" -o "$root/unidecode_blood/libunidec.$ext" "$@"
