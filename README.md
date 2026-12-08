# Growing clean-sheets traces from source, with the normal grids

## Question

[Ahggggg/first-letters-clean-sheets](https://github.com/Ahggggg/first-letters-clean-sheets) (commit `de78c8b1`)
published surface traces of PHerc0175A grown with villa's `vc_grow_seg_from_seed` on the public m7 surface prediction.
Can a `vc_grow_seg_from_seed` built from [ScrollPrize/villa](https://github.com/ScrollPrize/villa) source, without
Docker, reproduce those traces? And which parameter decides whether such a trace follows the scroll at all?

Short answer: yes, at both seeds we tried, **if `normal_grid_path` is set**. Without it the tracer exits 0, reports a
normal-looking area, prints no warning, and grows a flat surface that crosses the sheets at random.

## Recipe

### Build

Check out villa at [`3d56d06e`](https://github.com/ScrollPrize/villa/commit/3d56d06ecd45564e3bc777f9279ab41385a60905)
and build `volume-cartographer` as villa's own documentation describes. All runs below used one binary from this commit.
The clean-sheets runs used the Docker image `ghcr.io/scrollprize/villa/volume-cartographer:main` (digest
`sha256:bad516f6…`, villa commit `1e3f4c021`). If you want that exact binary, pull the image by digest; this repository
is for the case where you build villa yourself.

### Parameters

`params/params.recipe.json`, ten keys. `scripts/grow.sh` fills in the two paths and the voxel size.

| Key | Value | Note |
|---|---|---|
| `cache_root` | a local folder | filled in by `grow.sh` |
| `cache_size` | `3e9` | as clean-sheets |
| `generations` | `75` | as clean-sheets |
| `min_area_cm` | `0.3` | as clean-sheets |
| `mode` | `"seed"` | as clean-sheets |
| `normal_grid_path` | `MIRROR/ngrid` | **the one that matters**; filled in by `grow.sh` |
| `snapshot-interval` | `10` | ours; saves the trace every 10 generations, the growth itself is unchanged |
| `thread_limit` | `1` | as clean-sheets |
| `use_cuda` | `false` | as clean-sheets |
| `voxelsize` | `8.64` for PHerc0175A | µm per voxel of the scan |

The nine clean-sheets values are those of `recipe/as_run_tracing/drive269.py` line 124 in clean-sheets. Their
`cache_root` and `normal_grid_path` are container paths (`/tmp/cache`, `/data/ngrid`) and are replaced by local folders.

### `normal_grid_path`

Without `normal_grid_path`, `vc_grow_seg_from_seed` does not read the volume while it grows. With default params the
only loss that looks at the data is the normal loss, and it adds nothing unless normal grids (or patch normals) are
present. The remaining terms keep the mesh evenly spaced and smooth, so the surface spreads out flat from its seed
tile. This is villa issue [#2080](https://github.com/ScrollPrize/villa/issues/2080); a pull request that adds a warning
([#2081](https://github.com/ScrollPrize/villa/pull/2081)) was closed without being merged.

**The trap.** The clean-sheets traces were grown *with* `normal_grid_path` (`drive269.py` line 124 writes it into the
params). But the published `meta.json` of every patch lists only six keys under `vc_gsfs_params` (`generations`,
`min_area_cm`, `mode`, `thread_limit`, `use_cuda`, `voxelsize`), because `code/as_run/build_data.py` line 104 copies
exactly these six. Whoever re-runs a patch from its `meta.json` grows without grids and gets a plausible-looking trace
that ignores the scan.

At villa `3d56d06e`, a `normal_grid_path` folder that holds only `normal-grids-remote.json` is enough: the tracer
fetches `metadata.json` and the grid slices it needs from the URL in that file
(`core/include/vc/core/util/NormalGridVolume.hpp`, `kNormalGridsRemoteMarker`; `core/src/NormalGridVolume.cpp`).
Our runs used a complete local copy of the `.normal-grids` store instead.

## Result at both seeds

Two published clean-sheets patches, one run with and one without `normal_grid_path` per seed, same binary, same
prediction, same params otherwise. Measure: **on sheet** = share of trace vertices (every second row and column)
where the m7 prediction is ≥ 128 at the nearest voxel (the measure of villa #2080), inside the `clean_patch` window of
the published patch. `R` = the published patch, `W` = our trace with grids, `O` = our trace without grids.
The rule was preregistered before the s011 run (`prereg/s011.md` §7): **target met** if `W ≥ R − 0.02` and `O ≤ 0.30`.

| Seed (x / y / z) | R | W | O | W − O | Outcome |
|---|---:|---:|---:|---:|---|
| `PHerc0175A_t275_s009` (4580 / 6984 / 4812) | 0.9378 | 0.9387 | 0.2043 | 0.734 | **target met** (bar 0.918) |
| `PHerc0175A_t275_s011` (5066 / 6630 / 4732) | 0.8771 | 0.8815 | 0.1941 | 0.6874 | **target met** (bar 0.8571) |

Target met at **2 of 2** seeds. Sources: `results/*.json` and `prereg/s011.md` §7/§8; every number in this README is
listed with its source in `NUMBERS.md`.

Pictures, one pair per seed (`scripts/figures.py`, from the traces in `traces/` and the public prediction):

- `figures/s0XX_cross_section.png`: the prediction on the plane x = seed x, with the line where each trace cuts that
  plane. Orange = without grids: it stays in the z plane of its seed and crosses sheets. Blue = with grids: it follows
  one sheet.
- `figures/s0XX_overview.png`: both trace grids coloured by "on sheet", and the on-sheet profile along the normal.
  The trace without grids is flat at every offset; the trace with grids peaks at the vertex.

| | s009 | s011 |
|---|---|---|
| cross section | ![s009 cross section](figures/s009_cross_section.png) | ![s011 cross section](figures/s011_cross_section.png) |
| overview | ![s009 overview](figures/s009_overview.png) | ![s011 overview](figures/s011_overview.png) |

## Limits

- Two seeds, both on PHerc0175A and both from one published set. Nothing here says how the recipe behaves on other
  scrolls or on seeds without a published reference.
- Not reproduced: bit equality with the published patches. clean-sheets itself reports that two runs of one seed
  differ, and its binary is a different villa commit.
- The s011 reference `R` (0.8771) lies below the first, fixed bar of 0.90. That bar was replaced by `R − 0.02` before
  any run at s011 (`prereg/s011.md` §6–§7); s009 meets the target under both bars.
- The s009 measurements in `results/` were read from a local mirror of the prediction; the s011 ones over https from
  the public store. `scripts/grow.sh` itself was not run: it runs the same command line as our traces.
- Grow times are not comparable between our runs and the clean-sheets runs (different machines and settings).

## Reproduce

Python needs `numpy`, `tifffile`, `numcodecs` and, for the pictures, `Pillow`. Steps 1–3 need the tracer; step 4
alone needs no tracer and no GPU and checks a number of the table above from the traces in this repository.

1. **Build the tracer** (see Recipe).
2. **Fetch the prediction around the seed** (public bucket, no account):
   ```
   python scripts/fetch_box.py PHerc0175A 20250521115057 --seed 5066 6630 4732 --margin 2000 --out mirror-s011
   ```
   This writes the box seed ± 2,000 voxels of the level-0 prediction to `mirror-s011/pred.zarr` and
   `mirror-s011/ngrid/normal-grids-remote.json`. With `--grid local` it also downloads the grid slices inside the box;
   `--dry-run` only lists the box.
3. **Grow:**
   ```
   sh scripts/grow.sh /path/to/vc_grow_seg_from_seed mirror-s011 out-s011 5066 6630 4732 8.64
   ```
   Check that `out-s011/grow.log` contains `Loaded normal grid level 0`. Without that line the trace did not use the
   grids, and `grow.sh` exits 8.
4. **Measure** (no tracer, no GPU; `--m7` takes a local mirror or the https URL, in which case only the chunks the
   surface touches are downloaded, about 57 MB here):
   ```
   python scripts/measure_m7.py traces/s011_with_grid \
     --m7 https://vesuvius-challenge-open-data.s3.amazonaws.com/PHerc0175A/representations/predictions/surfaces/20250521115057-surface-20260413222639-surface-m7-L0-th0.2.zarr \
     --crop 34 150 18 96 --out s011_with_grid.json
   ```
   `on_sheet` must read **0.8815** (`results/s011_with_grid.json`). For your own trace from step 3, pass
   `out-s011/gp/<name>` instead. For s009 use seed `4580 6984 4812` and `--crop 12 147 53 148`.
5. **Pictures:** `scripts/figures.py` (see its header).

## Credits

Scan data and the m7 surface prediction: Vesuvius Challenge open data (CC BY-NC 4.0). Tracer: ScrollPrize/villa (MIT).
The clean-sheets project (MIT, data CC BY-NC 4.0) is cited, not copied: no code or text from it is included. The
measure "on sheet" follows villa issue #2080.

## Licence

Code and README under the **MIT licence** (`LICENSE`). The data in `traces/`, `results/` and `figures/` under
**CC BY 4.0** (`LICENSE-DATA`). They are derived from Vesuvius Challenge open data (scan data and the m7
prediction); that source keeps its own licence, CC BY-NC 4.0, see Credits.
