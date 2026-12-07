#!/usr/bin/env python3
"""fetch_box.py - local mirror of the public m7 surface prediction (level 0) around one seed, plus its normal grids.

  python fetch_box.py SCROLL VOLUME_ID --seed X Y Z [--margin 2000] --out MIRROR [--grid remote|local] [--dry-run]
  e.g. python fetch_box.py PHerc0175A 20250521115057 --seed 4580 6984 4812 --out mirror-s009

Writes
  MIRROR/pred.zarr/{.zgroup,.zattrs,metadata.json}   .zattrs with the multiscale list cut to level 0 (only level 0 is fetched)
  MIRROR/pred.zarr/0/.zarray, 0/<cz>/<cy>/<cx>       every chunk of level 0 that the bucket lists inside seed +- margin
  MIRROR/ngrid/normal-grids-remote.json              --grid remote (default): {"url": "<...>.normal-grids"}; the tracer
                                                     then fetches each grid slice it needs and caches it in MIRROR/ngrid
  MIRROR/ngrid/{metadata.json,xy|xz|yz/*.grid}        --grid local: the slices whose index falls inside the box, fetched now
  MIRROR/fetch_receipt.json                          box, counts, bytes, listing time

Chunks the bucket does not list are all-zero (zarr fill value 0) and are not written.  Every download is checked against the
size from the listing; files already present with the right size are kept, so an interrupted run can simply be restarted.
For the s009 seed and margin 2000: 8,875 chunks, about 3.2 GB (listing of 7 Dec 2026).
Source: Vesuvius Challenge open data bucket (public, no account; data licence CC BY-NC 4.0).  MIT licence.
"""
import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

S3 = "https://vesuvius-challenge-open-data.s3.amazonaws.com/"
PRED = "{scroll}/representations/predictions/surfaces/{vol}-surface-20260413222639-surface-m7-L0-th0.2"


def list_keys(prefix):
    keys, token = [], None
    while True:
        q = {"list-type": "2", "prefix": prefix, "max-keys": "1000"}
        if token:
            q["continuation-token"] = token
        root = ET.fromstring(urllib.request.urlopen(S3 + "?" + urllib.parse.urlencode(q), timeout=120).read())
        ns = {"s": root.tag.split("}")[0].strip("{")}
        for c in root.findall("s:Contents", ns):
            keys.append((c.find("s:Key", ns).text, int(c.find("s:Size", ns).text)))
        if root.findtext("s:IsTruncated", namespaces=ns) != "true":
            return keys
        token = root.findtext("s:NextContinuationToken", namespaces=ns)


def download(key, size, dest):
    if os.path.isfile(dest) and (size is None or os.path.getsize(dest) == size):
        return 0
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    data = urllib.request.urlopen(S3 + key, timeout=120).read()
    if size is not None and len(data) != size:
        raise OSError("%s: %d bytes, listing says %d" % (key, len(data), size))
    with open(dest + ".part", "wb") as f:
        f.write(data)
    os.replace(dest + ".part", dest)
    return len(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scroll")
    ap.add_argument("volume")
    ap.add_argument("--seed", nargs=3, type=int, required=True, metavar=("X", "Y", "Z"))
    ap.add_argument("--margin", type=int, default=2000)
    ap.add_argument("--out", required=True)
    ap.add_argument("--grid", choices=("remote", "local"), default="remote")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    base = PRED.format(scroll=a.scroll, vol=a.volume)
    za = json.loads(urllib.request.urlopen(S3 + base + ".zarr/0/.zarray", timeout=120).read())
    ch, shape = za["chunks"], za["shape"]                     # zyx
    sep = za.get("dimension_separator", ".")
    if sep != "/":
        sys.exit("expected dimension_separator '/', got %r" % sep)
    x, y, z = a.seed
    box = []                                                  # [(lo, hi)] in voxels, zyx, hi exclusive
    for c, n in ((z, shape[0]), (y, shape[1]), (x, shape[2])):
        box.append((max(0, c - a.margin), min(n, c + a.margin + 1)))
    cbox = [(lo // ch[i], (hi - 1) // ch[i]) for i, (lo, hi) in enumerate(box)]
    objs = []
    for cz in range(cbox[0][0], cbox[0][1] + 1):              # one listing per z row of chunks keeps the listing small
        pre = "%s.zarr/0/%d/" % (base, cz)
        for k, s in list_keys(pre):
            parts = k[len(pre):].split("/")
            if len(parts) != 2:
                continue
            cy, cx = int(parts[0]), int(parts[1])
            if cbox[1][0] <= cy <= cbox[1][1] and cbox[2][0] <= cx <= cbox[2][1]:
                objs.append((k, s, os.path.join(a.out, "pred.zarr", "0", str(cz), str(cy), str(cx))))
    n_chunks = len(objs)
    possible = 1
    for lo, hi in cbox:
        possible *= hi - lo + 1
    for rel in (".zgroup", "metadata.json", "0/.zarray"):       # fetched by name: listing .zarr/ would list every chunk
        objs.append((base + ".zarr/" + rel, None, os.path.join(a.out, "pred.zarr", *rel.split("/"))))
    grid_url = S3 + base + ".normal-grids"
    if a.grid == "local":
        rng = {"xy": box[0], "xz": box[1], "yz": box[2]}
        for k, s in list_keys(base + ".normal-grids/"):
            rel = k[len(base + ".normal-grids/"):]
            if rel == "metadata.json":
                objs.append((k, s, os.path.join(a.out, "ngrid", rel)))
            elif "/" in rel:
                plane, f = rel.split("/", 1)
                if plane in rng and f.split(".")[0].isdigit() and rng[plane][0] <= int(f.split(".")[0]) < rng[plane][1]:
                    objs.append((k, s, os.path.join(a.out, "ngrid", plane, f)))
    total = sum(s for _, s, _ in objs if s is not None)
    print("box zyx %s, %d of %d chunks listed, %d objects, %.2f GB, grid %s"
          % (box, n_chunks, possible, len(objs), total / 1e9, a.grid))
    if a.dry_run:
        return 0
    got = 0
    with ThreadPoolExecutor(8) as pool:
        for i, n in enumerate(pool.map(lambda o: download(*o), objs)):
            got += n
            if i % 1000 == 0:
                print("  %d/%d  %.1f s" % (i, len(objs), time.time() - t0), flush=True)
    attrs = json.loads(urllib.request.urlopen(S3 + base + ".zarr/.zattrs", timeout=120).read())
    for m in attrs.get("multiscales", []):
        m["datasets"] = m["datasets"][:1]
    with open(os.path.join(a.out, "pred.zarr", ".zattrs"), "w") as f:
        json.dump(attrs, f, indent=2)
    if a.grid == "remote":
        os.makedirs(os.path.join(a.out, "ngrid"), exist_ok=True)
        with open(os.path.join(a.out, "ngrid", "normal-grids-remote.json"), "w") as f:
            json.dump({"url": grid_url}, f)
    receipt = {"scroll": a.scroll, "volume": a.volume, "prediction": base + ".zarr", "seed_xyz": a.seed, "margin": a.margin,
               "box_zyx_half_open": box, "chunks_listed": n_chunks, "chunks_possible": possible, "objects": len(objs),
               "bytes_listed": total, "bytes_downloaded": got, "grid": a.grid, "grid_url": grid_url,
               "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "seconds": round(time.time() - t0, 1)}
    with open(os.path.join(a.out, "fetch_receipt.json"), "w") as f:
        json.dump(receipt, f, indent=1)
    print("done: %.2f GB downloaded in %.0f s" % (got / 1e9, time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
