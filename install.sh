#!/usr/bin/env bash
# Install, check or roll back the Linux font fix.
#
#   ./install.sh /path/to/GarrysMod
#   ./install.sh --check /path/to/GarrysMod
#   ./install.sh --restore /path/to/GarrysMod
#
# GMOD_DIR may be used instead of the positional path.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

die() { echo "error: $*" >&2; exit 1; }

usage() {
    cat <<'EOF'
usage: install.sh [-h] [--check | --restore] GARRYS_MOD_DIR

  (no option)  back up and patch vguimatsurface_client.so
  --check      report whether the module is patched
  --restore    restore the newest .stock-* backup

The game directory defaults to GMOD_DIR when set.
EOF
}

mode=install
case "${1:-}" in
    --restore) mode=restore; shift ;;
    --check)   mode=check;   shift ;;
    -h|--help) usage; exit 0 ;;
esac

dir="${1:-${GMOD_DIR:-}}"
[ -n "$dir" ] || { usage >&2; die "no Garry's Mod directory given"; }
[ -d "$dir" ] || die "not a directory: $dir"

lib="$dir/bin/linux64/vguimatsurface_client.so"
[ -f "$lib" ] || die "module not found: $lib"

is_patched() {
    grep -a -q 'gmod-fontfix' "$1" 2>/dev/null
}

case "$mode" in
check)
    if is_patched "$lib"; then echo "patched"; exit 0; fi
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
    echo "already patched: $lib"
    echo "to replace it: $0 --restore \"$dir\" && $0 \"$dir\""
    exit 0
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
