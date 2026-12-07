#!/usr/bin/env python3
"""measure_m7.py - how much of a traced surface lies on the public m7 surface prediction.

  python measure_m7.py SURFACE_DIR --m7 M7_ZARR --out RESULT.json [--crop R0 R1 C0 C1] [--offsets 6]

SURFACE_DIR  a tifxyz folder (x.tif, y.tif, z.tif, meta.json), as written by vc_grow_seg_from_seed.
M7_ZARR      the m7 prediction, level 0 (zarr v2, uint8, blosc).  Either a local folder holding 0/.zarray and
             0/<cz>/<cy>/<cx>, or an https URL of the public store; with a URL, only the chunks the surface touches
             are downloaded and kept under --cache.
--crop       half-open row/column window of the trace grid, e.g. the clean_patch window from a published meta.json.

Measures (all on the trace grid as written, coordinates in level-0 voxels):
  on_sheet      share of vertices, every second row and column, where the prediction is >= 128 at the vertex
                (nearest voxel).  This is the measure used in ScrollPrize/villa issue #2080.  A missing chunk is the
                zarr fill value 0.
  profile       the same share with the vertex moved t voxels along its surface normal, t = -K..K.  A surface that runs
                along the middle of a predicted sheet peaks at t = 0; one that crosses sheets is flat.
  abs_nz_median median |n_z| of the unit surface normals.  The seed tile of vc_grow_seg_from_seed starts in the z plane,
                so a surface that never leaves its starting plane keeps |n_z| near 1.
  area_cm2      area_cm2 from meta.json (whole trace), and for --crop: vertices x (median edge x voxel size)^2.
Normals: central differences on the grid; vertices without four valid neighbours have no normal and are left out of
profile and |n_z|, but not out of on_sheet.  Writes one JSON file, prints a one-line summary.  MIT licence.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import tifffile


class M7:
    def __init__(self, src, cache):
        self.src, self.cache = src.rstrip("/"), cache
        self.remote = self.src.startswith("http")
        self.stats = {"chunks_read": 0, "chunks_missing_as_0": 0, "bytes_downloaded": 0}
        meta = json.loads(self._read("0/.zarray"))
        if meta.get("dtype") != "|u1" or meta.get("compressor", {}).get("id") != "blosc":
            sys.exit("unexpected .zarray: %s" % meta)
        from numcodecs import get_codec
        self.codec = get_codec(meta["compressor"])
        self.cs = np.array(meta["chunks"])
        self.shape = np.array(meta["shape"])
        self.sep = meta.get("dimension_separator", ".")

    def _read(self, rel):
        if not self.remote:
            p = os.path.join(self.src, rel)
            return open(p, "rb").read() if os.path.isfile(p) else None
        local = os.path.join(self.cache, rel)
        if os.path.isfile(local):
            return open(local, "rb").read()
        try:
            data = urllib.request.urlopen(self.src + "/" + rel, timeout=120).read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):        # the public bucket does not store all-zero chunks
                return None
            raise
        os.makedirs(os.path.dirname(local), exist_ok=True)
        with open(local + ".part", "wb") as f:
            f.write(data)
        os.replace(local + ".part", local)
        self.stats["bytes_downloaded"] += len(data)
        return data

    def sample(self, zyx):
        """zyx: (n, 3) int voxel indices -> (n,) uint8, 0 outside the volume or in a missing chunk.
        Each chunk is decoded once per call and released right after (a decoded chunk is 7 MB)."""
        out = np.zeros(len(zyx), np.uint8)
        inside = np.all((zyx >= 0) & (zyx < self.shape), axis=1)
        idx = np.where(inside)[0]
        ck = zyx[idx] // self.cs
        keys, inv = np.unique(ck, axis=0, return_inverse=True)
        inv = inv.ravel()
        order = np.argsort(inv, kind="stable")
        bounds = np.searchsorted(inv[order], np.arange(len(keys) + 1))

        def one(i):
            k = keys[i]
            raw = self._read("0/" + self.sep.join(str(int(v)) for v in k))
            sel = idx[order[bounds[i]:bounds[i + 1]]]
            if raw is None:
                return False
            a = np.frombuffer(self.codec.decode(raw), np.uint8).reshape(tuple(self.cs))
            loc = zyx[sel] - k * self.cs
            out[sel] = a[loc[:, 0], loc[:, 1], loc[:, 2]]
            return True

        with ThreadPoolExecutor(8 if self.remote else 2) as pool:
            for ok in pool.map(one, range(len(keys))):
                self.stats["chunks_read" if ok else "chunks_missing_as_0"] += 1
        return out


def read_surface(d):
    x, y, z = (tifffile.imread(os.path.join(d, a + ".tif")).astype(np.float64) for a in "xyz")
    P = np.stack([z, y, x], -1)                     # zyx, level-0 voxels
    valid = (x > 0) & (y > 0) & (z > 0)              # vc writes -1 for vertices it did not place
    return P, valid


def normals(P, valid):
    du = np.zeros(P.shape)
    dv = np.zeros(P.shape)
    du[:, 1:-1] = P[:, 2:] - P[:, :-2]
    dv[1:-1, :] = P[2:, :] - P[:-2, :]
    ok = valid.copy()
    ok[:, 1:-1] &= valid[:, 2:] & valid[:, :-2]
    ok[1:-1, :] &= valid[2:, :] & valid[:-2, :]
    ok[:, [0, -1]] = False
    ok[[0, -1], :] = False
    n = np.cross(du, dv)
    nn = np.linalg.norm(n, axis=-1)
    ok &= nn > 0
    return n / np.where(nn > 0, nn, 1)[..., None], ok


def median_edge(P, valid):
    e = []
    h = valid[:, 1:] & valid[:, :-1]
    v = valid[1:, :] & valid[:-1, :]
    e.append(np.linalg.norm(P[:, 1:] - P[:, :-1], axis=-1)[h])
    e.append(np.linalg.norm(P[1:, :] - P[:-1, :], axis=-1)[v])
    e = np.concatenate(e)
    return float(np.median(e)) if len(e) else None


def measure(d, m7, crop, K):
    P, valid = read_surface(d)
    meta = json.load(open(os.path.join(d, "meta.json")))
    n, has_n = normals(P, valid)
    if crop:
        r0, r1, c0, c1 = crop
        win = np.zeros(valid.shape, bool)
        win[r0:r1, c0:c1] = True
    else:
        win = np.ones(valid.shape, bool)
    sub = np.zeros(valid.shape, bool)
    sub[::2, ::2] = True                            # every second row and column, as in villa #2080
    pick = valid & win & sub
    pick_n = pick & has_n
    offsets = np.arange(-K, K + 1)
    pts = P[pick_n][:, None, :] + offsets[None, :, None] * n[pick_n][:, None, :]
    zyx = np.rint(np.concatenate([P[pick].reshape(-1, 3), pts.reshape(-1, 3)])).astype(np.int64)
    vals = m7.sample(zyx)
    v0 = vals[:pick.sum()]
    prof = (vals[pick.sum():].reshape(-1, len(offsets)) >= 128).mean(axis=0) if pick_n.any() else np.zeros(len(offsets))
    nz = np.abs(n[valid & win & has_n][:, 0])
    med_e = median_edge(np.where(win[..., None], P, 0), valid & win)
    vs = float(meta.get("voxelsize") or meta.get("voxel_size_um") or 8.64)
    res = {
        "surface": os.path.abspath(d),
        "grid_rows_cols": list(valid.shape),
        "crop_rows_cols_half_open": list(crop) if crop else None,
        "vertices_valid": int((valid & win).sum()),
        "vertices_sampled": int(pick.sum()),
        "on_sheet": round(float((v0 >= 128).mean()), 4) if pick.any() else None,
        "profile_offsets_vx": offsets.tolist(),
        "profile_on_sheet": [round(float(p), 4) for p in prof],
        "vertices_with_normal": int(pick_n.sum()),
        "abs_nz_median": round(float(np.median(nz)), 3) if len(nz) else None,
        "median_edge_vx": round(med_e, 3) if med_e else None,
        "area_cm2_meta": meta.get("area_cm2"),
        "area_cm2_window": round(int((valid & win).sum()) * (med_e * vs * 1e-4) ** 2, 4) if med_e else None,
        "elapsed_time_s_meta": meta.get("elapsed_time_s", meta.get("elapsed_time_s_whole_trace")),
        "seed_meta": meta.get("seed"),
        "normal_grid_path_in_meta": (meta.get("vc_gsfs_params") or {}).get("normal_grid_path"),
    }
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("surface")
    ap.add_argument("--m7", required=True)
    ap.add_argument("--cache", default="m7-cache")
    ap.add_argument("--out", required=True)
    ap.add_argument("--crop", nargs=4, type=int, metavar=("R0", "R1", "C0", "C1"))
    ap.add_argument("--offsets", type=int, default=6)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit("%s exists, not overwritten" % a.out)
    m7 = M7(a.m7, a.cache)
    res = measure(a.surface, m7, a.crop, a.offsets)
    res["m7"] = a.m7
    res["m7_chunks"] = m7.stats
    with open(a.out, "x") as f:
        json.dump(res, f, indent=1)
    print("on_sheet %s  |n_z| %s  area_meta %s  area_window %s  vertices %d  chunks %s"
          % (res["on_sheet"], res["abs_nz_median"], res["area_cm2_meta"], res["area_cm2_window"], res["vertices_sampled"], m7.stats))


if __name__ == "__main__":
    main()
