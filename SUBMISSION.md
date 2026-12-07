# Progress prize submission (December), draft

**Reproducible clean-sheets traces from villa source: the `normal_grid_path` trap**

Repository: <REPO-URL>

**What is new.** We show that the published clean-sheets traces of PHerc0175A can be regrown with a
`vc_grow_seg_from_seed` built from villa source, without Docker, and we name the one parameter that decides whether
such a trace follows the scroll: `normal_grid_path`. The published `meta.json` files list only six tracer parameters
and leave this key out, so anyone who re-runs a patch from its meta grows without grids. The tracer then exits 0,
prints no warning and grows a flat surface that crosses the sheets at random (villa #2080).

**Evidence.** Two published seeds, one run with and one without grids each, same binary and prediction. The rule was
preregistered before the second run. Share of the trace on the m7 sheet prediction, inside the published window:
s009 0.9387 with grids, 0.2043 without, published patch 0.9378; s011 0.8815 with, 0.1941 without, published 0.8771.
Target met at both seeds.

**Use for the community.**
- A ten-key params file and a grow script that refuses a run whose log shows no grids.
- A box-mirror script for the public prediction and grids, and a measurement script that needs no GPU and checks any
  trace against the public m7 prediction over https.
- Traces, results and pictures for both seeds, with every number traced to its file.

Code MIT, data CC BY-NC 4.0.
