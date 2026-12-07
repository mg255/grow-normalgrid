#!/usr/bin/env python3
"""figures.py - the two pictures of the README, from two traces of the same seed (without / with normal grids).

  python figures.py --m7 M7_ZARR --cache DIR --without SURF_A --with SURF_B --x X --y0 Y0 --y1 Y1 --z0 Z0 --z1 Z1
                    --res-without A.json --res-with B.json --out DIR [--seed-name s011]

1. cross_section.png  the m7 prediction on the plane x = X (level 0, y right, z down) with the line where each surface cuts
                      that plane: orange = without normal grids, blue = with normal grids.
2. overview.png       for both surfaces, the trace grid coloured by "prediction >= 128 at the vertex" (every second row
                      and column, as in measure_m7.py), and the on-sheet profile along the normal from the two result
                      JSON files of measure_m7.py.
Needs numpy, tifffile, numcodecs, Pillow.  MIT licence.
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from measure_m7 import M7, read_surface

ORANGE = (230, 120, 20)
BLUE = (30, 110, 220)
GREEN = (40, 160, 70)
GREY = (200, 200, 200)


def font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if os.path.isfile(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size=size)


def plane_cut(P, valid, x):
    """Points (y, z) where grid edges cross the plane x = const."""
    out = []
    for a, b, ok in ((P[:, :-1], P[:, 1:], valid[:, :-1] & valid[:, 1:]), (P[:-1, :], P[1:, :], valid[:-1, :] & valid[1:, :])):
        xa, xb = a[..., 2], b[..., 2]
        cross = ok & ((xa - x) * (xb - x) <= 0) & (xa != xb)
        t = (x - xa[cross]) / (xb[cross] - xa[cross])
        pa, pb = a[cross], b[cross]
        q = pa + t[:, None] * (pb - pa)
        out.append(q[:, [1, 0]])                     # (y, z)
    return np.concatenate(out) if out else np.zeros((0, 2))


def cross_section(m7, A, B, x, y0, y1, z0, z1, out, seed_name="s009"):
    zz, yy = np.mgrid[z0:z1, y0:y1]
    zyx = np.stack([zz.ravel(), yy.ravel(), np.full(zz.size, x)], 1).astype(np.int64)
    img = m7.sample(zyx).reshape(zz.shape)
    rgb = np.where(img[..., None] >= 128, np.array([90, 90, 90], np.uint8), np.array([245, 245, 245], np.uint8))
    im = Image.fromarray(rgb.astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    for (P, valid), col in ((A, ORANGE), (B, BLUE)):
        for py, pz in plane_cut(P, valid, x):
            u, v = py - y0, pz - z0
            if 0 <= u < im.width and 0 <= v < im.height:
                d.ellipse([u - 3, v - 3, u + 3, v + 3], fill=col)
    scale = 900 / max(im.size)
    im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    pad = 70
    can = Image.new("RGB", (im.width + 2 * pad, im.height + pad + 110), "white")
    can.paste(im, (pad, 90))
    d = ImageDraw.Draw(can)
    d.text((pad, 12), "PHerc0175A m7 prediction (th0.2, level 0), plane x = %d, seed of clean-sheets %s" % (x, seed_name), fill="black", font=font(20))
    d.text((pad, 44), "dark = prediction >= 128;  y %d..%d to the right, z %d..%d down" % (y0, y1, z0, z1), fill="black", font=font(16))
    y = 90 + im.height + 16
    d.rectangle([pad, y + 4, pad + 14, y + 18], fill=ORANGE)
    d.text((pad + 22, y), "without normal_grid_path: stays in the seed's z plane, cuts across sheets", fill="black", font=font(16))
    d.rectangle([pad, y + 34, pad + 14, y + 48], fill=BLUE)
    d.text((pad + 22, y + 30), "with normal_grid_path: follows a predicted sheet", fill="black", font=font(16))
    can.save(out, optimize=True)


def vertex_map(m7, P, valid, cell=4):
    sub = np.zeros(valid.shape, bool)
    sub[::2, ::2] = True
    pick = valid & sub
    vals = m7.sample(np.rint(P[pick]).astype(np.int64))
    rgb = np.full(valid.shape + (3,), 255, np.uint8)
    on = np.zeros(valid.shape, bool)
    on[pick] = vals >= 128
    rgb[pick] = GREY
    rgb[on] = GREEN
    rgb = rgb[::2, ::2]
    im = Image.fromarray(rgb, "RGB")
    return im.resize((im.width * cell, im.height * cell), Image.NEAREST)


def overview(m7, A, B, ra, rb, out):
    ma, mb = vertex_map(m7, *A, cell=5), vertex_map(m7, *B, cell=5)
    W = ma.width + mb.width + 3 * 70 + 460
    top = 110
    H = max(ma.height, mb.height) + top + 90
    can = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(can)
    d.text((70, 12), "Same seed, same binary, same prediction - only normal_grid_path differs", fill="black", font=font(20))
    x = 70
    for im, r, title, col in ((ma, ra, "without normal grids", ORANGE), (mb, rb, "with normal grids", BLUE)):
        can.paste(im, (x, top))
        d.text((x, 52), title, fill=col, font=font(17))
        d.text((x, 78), "on sheet %.3f   median |n_z| %.2f" % (r["on_sheet"], r["abs_nz_median"]), fill="black", font=font(15))
        x += im.width + 70
    yb = top + max(ma.height, mb.height) + 12
    d.text((70, yb), "Trace grid, every second row and column.  Green: prediction >= 128 at the vertex.", fill="black", font=font(14))
    d.text((70, yb + 22), "Grey: below 128.  White: no vertex.", fill="black", font=font(14))
    # profile chart
    gx0, gy0, gw, gh = x + 40, top + 20, 380, 300
    d.rectangle([gx0, gy0, gx0 + gw, gy0 + gh], outline="black")
    offs = ra["profile_offsets_vx"]
    k = max(abs(o) for o in offs)

    def px(o, s):
        return gx0 + (o + k) / (2 * k) * gw, gy0 + gh - s * gh

    for s in (0.25, 0.5, 0.75):
        d.line([px(-k, s), px(k, s)], fill=(225, 225, 225))
        d.text((gx0 - 38, px(-k, s)[1] - 8), "%.2f" % s, fill="black", font=font(12))
    for r, col in ((ra, ORANGE), (rb, BLUE)):
        pts = [px(o, s) for o, s in zip(offs, r["profile_on_sheet"])]
        d.line(pts, fill=col, width=3)
        for p in pts:
            d.ellipse([p[0] - 3, p[1] - 3, p[0] + 3, p[1] + 3], fill=col)
    for o in (-k, 0, k):
        d.text((px(o, 0)[0] - 8, gy0 + gh + 6), str(o), fill="black", font=font(12))
    d.text((gx0, gy0 - 28), "on-sheet share vs. offset along the normal", fill="black", font=font(14))
    d.text((gx0, gy0 + gh + 26), "offset (voxels)", fill="black", font=font(14))
    can.save(out, optimize=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--m7", required=True)
    ap.add_argument("--cache", default="m7-cache")
    ap.add_argument("--without", required=True)
    ap.add_argument("--with", dest="with_", required=True)
    ap.add_argument("--res-without", required=True)
    ap.add_argument("--res-with", required=True)
    ap.add_argument("--x", type=int, required=True)
    ap.add_argument("--y0", type=int, required=True)
    ap.add_argument("--y1", type=int, required=True)
    ap.add_argument("--z0", type=int, required=True)
    ap.add_argument("--z1", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed-name", default="s009", help="name of the published patch in the picture title")
    a = ap.parse_args()
    m7 = M7(a.m7, a.cache)
    A, B = read_surface(a.without), read_surface(a.with_)
    os.makedirs(a.out, exist_ok=True)
    cross_section(m7, A, B, a.x, a.y0, a.y1, a.z0, a.z1, os.path.join(a.out, "cross_section.png"), a.seed_name)
    overview(m7, A, B, json.load(open(a.res_without)), json.load(open(a.res_with)), os.path.join(a.out, "overview.png"))
    print("written", os.path.join(a.out, "cross_section.png"), os.path.join(a.out, "overview.png"), m7.stats)


if __name__ == "__main__":
    main()
