#!/bin/sh
# grow.sh - one clean-sheets-style trace, without Docker.
#
#   sh grow.sh VC_GROW_SEG_FROM_SEED MIRROR OUT X Y Z [VOXELSIZE]
#   e.g. sh grow.sh ~/villa/build/bin/vc_grow_seg_from_seed mirror-s009 out-s009 4580 6984 4812 8.64
#
# VC_GROW_SEG_FROM_SEED  the binary built from ScrollPrize/villa at 3d56d06e (any build of that commit)
# MIRROR                 the folder written by fetch_box.py (MIRROR/pred.zarr and MIRROR/ngrid)
# OUT                    new folder; params.json, grow.log and the trace (OUT/gp/<name>/) go there
# X Y Z                  seed in level-0 voxels, in this order (vc_grow_seg_from_seed --seed is x y z)
# VOXELSIZE              micrometres per voxel of the scan, default 8.64 (PHerc0175A)
#
# params.json gets the ten keys of params/params.recipe.json with the three paths filled in: the nine values clean-sheets used
# (drive269.py line 124 at de78c8b1) plus "snapshot-interval": 10, which only saves intermediate copies of the trace.
# The one key that matters is normal_grid_path.  Without it the tracer reads nothing from the volume (villa #2080).
# MIT licence.
set -eu
VC=$1; MIRROR=$2; OUT=$3; SX=$4; SY=$5; SZ=$6; VS=${7:-8.64}
[ -x "$VC" ] || { echo "not executable: $VC"; exit 2; }
[ -f "$MIRROR/pred.zarr/0/.zarray" ] || { echo "no $MIRROR/pred.zarr/0/.zarray - run fetch_box.py first"; exit 2; }
[ -f "$MIRROR/ngrid/normal-grids-remote.json" ] || [ -f "$MIRROR/ngrid/metadata.json" ] || { echo "no normal grids in $MIRROR/ngrid"; exit 2; }
[ -e "$OUT" ] && { echo "$OUT exists"; exit 1; }
mkdir -p "$OUT/gp" "$OUT/cache"
python3 - "$MIRROR" "$OUT" "$VS" "$(dirname "$0")/../params/params.recipe.json" <<'EOF'
import json, os, sys
mirror, out, vs, tmpl = sys.argv[1:]
p = json.load(open(tmpl))
p["cache_root"] = os.path.abspath(os.path.join(out, "cache"))
p["normal_grid_path"] = os.path.abspath(os.path.join(mirror, "ngrid"))
p["voxelsize"] = float(vs)
json.dump(p, open(os.path.join(out, "params.json"), "x"), indent=1, sort_keys=True)
EOF
OMP_NUM_THREADS=1 "$VC" -v "$MIRROR/pred.zarr" -t "$OUT/gp" -p "$OUT/params.json" -s "$SX" "$SY" "$SZ" > "$OUT/grow.log" 2>&1
grep -q "Loaded normal grid" "$OUT/grow.log" || { echo "WARNING: grow.log has no 'Loaded normal grid' line - the trace did not use the grids"; exit 8; }
echo "done: $(ls "$OUT/gp")"
