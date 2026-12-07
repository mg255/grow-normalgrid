# Numbers in README.md and their sources

Every number in `README.md`, in the order it appears, with the file it is taken from. Result values are copied, not
recomputed; `W − O` is the value written in the source.

## Results (table "Result at both seeds")

| README | value | source |
|---|---:|---|
| s009 seed x / y / z | 4580 / 6984 / 4812 | `results/with_grid_s009window.json` `seed_meta`; `traces/with_grid/meta.json` `seed` |
| s009 `R` | 0.9378 | `results/clean_sheets_s009.json` `on_sheet`; `prereg/s011.md` §7 |
| s009 `W` | 0.9387 | `results/with_grid_s009window.json` `on_sheet`; `prereg/s011.md` §7 |
| s009 `O` | 0.2043 | `results/without_grid_s009window.json` `on_sheet`; `prereg/s011.md` §7 |
| s009 `W − O` | 0.734 | `prereg/s011.md` §7 |
| s009 bar | 0.918 | `prereg/s011.md` §7 |
| s011 seed x / y / z | 5066 / 6630 / 4732 | `results/s011_with_grid.json` `seed_meta`; `prereg/s011.md` §2 |
| s011 `R` | 0.8771 | `results/published_s011.json` `on_sheet`; `results/s011_ausgang.json` `R`; `prereg/s011.md` §2, §8 |
| s011 `W` | 0.8815 | `results/s011_with_grid.json` `on_sheet`; `results/s011_ausgang.json` `W`; `prereg/s011.md` §8 |
| s011 `O` | 0.1941 | `results/s011_without_grid.json` `on_sheet`; `results/s011_ausgang.json` `O`; `prereg/s011.md` §8 |
| s011 `W − O` | 0.6874 | `results/s011_ausgang.json` `W-O`; `prereg/s011.md` §8 |
| s011 bar | 0.8571 | `results/s011_ausgang.json` `reasons`; `prereg/s011.md` §7, §8 |
| outcome s009 / s011 | target met / target met | `prereg/s011.md` §7 (s009), `results/s011_ausgang.json` `outcome` (s011) |
| rule `W ≥ R − 0.02`, `O ≤ 0.30` | 0.02, 0.30 | `prereg/s011.md` §7 |
| 2 of 2 seeds | 2 | `prereg/s011.md` §7, §8 |
| first, fixed bar | 0.90 | `prereg/s011.md` §5, §6 |
| on sheet threshold | 128 | `prereg/s011.md` §4; `scripts/measure_m7.py` header |

## Reproduce

| README | value | source |
|---|---:|---|
| s011 crop | 34 150 18 96 | `results/s011_with_grid.json` `crop_rows_cols_half_open`; `prereg/s011.md` §4, §8 |
| s009 crop | 12 147 53 148 | `results/with_grid_s009window.json` `crop_rows_cols_half_open` |
| expected `on_sheet` in step 4 | 0.8815 | `results/s011_with_grid.json` `on_sheet` |
| download in step 4, about 57 MB | 56,782,302 bytes | `results/s011_with_grid.json` `m7_chunks.bytes_downloaded` |
| box seed ± 2,000 voxels | 2000 | `prereg/s011.md` §3; `scripts/fetch_box.py` `--margin` default |
| voxel size | 8.64 | `params/params.recipe.json` `voxelsize`; `traces/*/meta.json` |
| `grow.sh` exit code without grid line | 8 | `scripts/grow.sh` line 34 |

## Parameters

| README | value | source |
|---|---:|---|
| ten keys | 10 | `params/params.recipe.json` |
| `cache_size`, `generations`, `min_area_cm`, `snapshot-interval`, `thread_limit`, `voxelsize` | 3e9, 75, 0.3, 10, 1, 8.64 | `params/params.recipe.json` |

## Not results (references)

Commit ids (`de78c8b1`, `3d56d06e`, `1e3f4c021`), the image digest prefix `bad516f6`, villa issue and pull request
numbers (#2080, #2081), the clean-sheets source lines (`drive269.py` line 124, `build_data.py` line 104) and the count
of six published `vc_gsfs_params` keys are references to the cited projects, not results of this repository. They are
unchanged from the README of the s009 recipe in this repository's history.
