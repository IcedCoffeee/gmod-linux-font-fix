#!/usr/bin/env bash
# Install, check or roll back the Linux font fix for Garry's Mod.
#
#   ./install.sh /path/to/GarrysMod            patch it
#   ./install.sh --check /path/to/GarrysMod    report patched / not patched
#   ./install.sh --restore /path/to/GarrysMod  put the newest backup back
#
# GMOD_DIR may be used instead of the positional path.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

die() { echo "error: $*" >&2; exit 1; }

usage() {
    sed -n '2,9p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

mode=install
case "${1:-}" in
    --restore) mode=restore; shift ;;
    --check)   mode=check;   shift ;;
    -h|--help) usage; exit 0 ;;
esac

dir="${1:-${GMOD_DIR:-}}"
[ -n "$dir" ] || { usage; die "no Garry's Mod directory given"; }
[ -d "$dir" ] || die "not a directory: $dir"

lib="$dir/bin/linux64/vguimatsurface_client.so"
[ -f "$lib" ] || die "module not found: $lib"

is_patched() {
    grep -a -q 'gmod-fontfix-v2' "$1" 2>/dev/null
}

is_old_patch() {
    grep -a -q 'FcPatternGetInteger' "$1" 2>/dev/null && ! is_patched "$1"
}

case "$mode" in
check)
    if is_patched "$lib"; then echo "patched (v2)"; exit 0; fi
    if is_old_patch "$lib"; then
        echo "patched with an older version; restore the backup and install again"
        exit 1
    fi
    echo "not patched"; exit 1
    ;;
restore)
    backup=$(ls -1t "$lib".stock-* 2>/dev/null | head -n 1 || true)
    [ -n "$backup" ] || die "no backup matching $lib.stock-*"
    cp -p "$backup" "$lib"
    echo "restored: $lib"
    echo "from:     $backup"
    exit 0
    ;;
esac

if is_patched "$lib"; then
    echo "already patched (v2): $lib"
    exit 0
fi

if is_old_patch "$lib"; then
    die "an older font fix is installed; run '$0 --restore \"$dir\"' first"
fi

if pgrep -x hl2_linux >/dev/null 2>&1 || pgrep -x gmod >/dev/null 2>&1; then
    echo "warning: Garry's Mod looks like it is running; close the game first"
fi

backup="$lib.stock-$(date +%Y%m%d-%H%M%S)"
tmp="$lib.fontfix.$$"
trap 'rm -f "$tmp"' EXIT

python3 "$here/patch_gmod_fonts.py" "$lib" -o "$tmp" \
    || die "this build is not compatible (nothing was changed)"

cp -p "$lib" "$backup"
chmod 755 "$tmp"
mv -f "$tmp" "$lib"

echo "patched:  $lib"
echo "backup:   $backup"
echo "revert:   $0 --restore \"$dir\""
