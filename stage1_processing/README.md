# 🧩 Stage-1 Processing: NuGraph2 Models and Hit-Level Studies

The CAF-level selection in the main repo tells you *what* gets selected. This folder is for the steps before that:

- **running stage 1 with your own NuGraph2 model** (swap the model in, check it, send it to the grid, make CAFs), and
- **running `ICARUSNuGraphAnalyzer`** on the stage-1 files to see, hit by hit, what NuGraph2 kept, what class it gave each hit, and what the truth actually was.

---

## 🗺️ The chain

```
stage0 --> stage1 (NuGraph2 filter + Pandora) --+--> caf --> CAF-level selection (main repo)
                                                |
                                                +--> ICARUSNuGraphAnalyzer --> hist_*.root --> notebooks/ (this folder)
```

In the NuGraph2 stage-1 FCL (`stage1_run2_icarus_overlay_NuGraphReco.fcl`), the flow is:

1. Pandora runs once (`pandoraGausCryoE/W`) to make slices
2. **`NGMultiSliceCryoE/W`** scores the hits of the not-clear-cosmic slices (`NCCSlicesCryoE/W`) and writes the hits that pass the filter (`ngfilteredhitsCryoE/W`)
3. Pandora runs **again from scratch**, slicing included (`pandoraGausNuGraphRecoCryoE/W`), on those filtered hits, and that's what the CAFs are made from

The analyzer reads step 2: the scores, the slices they belong to, and the first-pass Pandora hits.

> 💡 `NGMultiSliceCryoE` is defined as `@local::NuGraphCryoE`, so it inherits the model and the normalisation from `NuGraphCryoE` unless you override them. The single-slice `NuGraphCryoE/W` modules aren't scheduled themselves.

---

## 📁 What's here

| Path | What it is |
|---|---|
| `fcl/stage1_run2_icarus_overlay_NuGraphReco_mymodel.fcl` | **Template** for stage 1 with your own model: sets the model file and its normalisation on `NGMultiSliceCryoE/W` |
| `fcl/nugraph_analyser_wtruth_v3.fcl` | **The analyzer FCL to use.** Truth-inclusive, both cryostats, overlay-safe truth matching |
| `fcl/nugraph_analyser_wtruth_v2.fcl` | Same, CryoE only (older; kept because the notebooks were first run on its output) |
| `fcl/nugraph_analyser.fcl` | Predictions only, no truth. Used by the event viewer |
| `xml/BNB_NuGraph_v10_06_00_04p04_mymodel.xml` | **Template** grid XML: stage1 + caf for your model |
| `xml/BNB_NuGraph_v10_06_00_04p04_mymodel_nugraphana.xml` | **Template** grid XML: the truth analyzer over existing stage-1 files |
| `xml/BNB_NuGraph_v10_06_00_04p04_test.xml`, `..._NG2Stage1Analyser.xml` | The XMLs from the first (Giulia model) production, for reference |
| `analyzer/ICARUSNuGraphAnalyzer_module.cc` | **Reference copy** of the analyzer. See the note below |
| `tools/ngprec.py` | Terminal check of analyzer output: per-class recall / precision, confusion matrix, filter keep fractions. Compares models side by side |
| `notebooks/` | Event viewer and truth checks (table further down) |

> 📌 **About the analyzer copy.** The module only builds inside icaruscode, so the copy here is for reading. The version that builds lives in [`sparshitadey/icaruscode`](https://github.com/sparshitadey/icaruscode), branch `feature/sdey_NuGraph2_TruthAnalyzer_v04p04`, commit `617e12ef`. It's a modified version of the original analyzer by Riccardo Triozzi and Giuseppe Cerati.

---

## 🧠 Running stage 1 with your own NuGraph2 model

Everything below is for icaruscode `v10_06_00_04p04` on BNB MC + overlay. Other versions should work the same way, but the FCL names may move.

### 0. Two shells

| What | Where | Setup |
|---|---|---|
| `lar`, `mrb`, tarballs, `cafe` | SL7 container (gpvm / build node) | `sh /exp/$(id -ng)/data/users/vito/podman/start_SL7dev_jsl.sh` then `source /cvmfs/icarus.opensciencegrid.org/products/icarus/setup_icarus.sh` |
| `project.py` (submit / check) | bare EL9 host, **not** the container | `source /exp/$(id -ng)/data/users/vito/podman/setup_larbatch_el9.sh`, `export EXPERIMENT=icarus SAM_EXPERIMENT=icarus`, `kinit`, `htgettoken -a htvaultprod.fnal.gov -i icarus` |

> ⚠️ If the container start fails with a glibc/apptainer error, it can quietly wipe your bearer token. Run `htgettoken` again.

### 1. Put the model in

- Copy your `.pt` to `localProducts*/icaruscode/v10_06_00_04p04/scripts/`. `scripts/` is on `FW_SEARCH_PATH`, `job/` isn't.
- Copy `fcl/stage1_run2_icarus_overlay_NuGraphReco_mymodel.fcl`, rename it after your model, and fill in the model file name and the `avgs_*` / `devs_*`.
- The normalisation rows are `[wire, time, integral, rms]`, one per plane (u, v, y). They belong to the model, so get them from whoever trained it. Wrong constants don't crash anything; the scores are just quietly bad.

(The other way to do it is to edit `nugraph_icarus.fcl` directly. That works too, but then you have to keep the `job/` and `build_slf7` copies in sync, so the wrapper is less fiddly.)

### 2. Check it before going to the grid

```bash
lar -c <your_stage1>.fcl -s <one stage0 file> -n 2 -o check.root 2>&1 | tee check.log
grep -A8 "not assigned" check.log | grep -c NGMultiSlice    # must be 0
config_dumper -P check.root | grep -A3 avgs_u                # your constants, not the defaults
md5sum localProducts*/icaruscode/v10_06_00_04p04/scripts/<my_model>.pt
```

> ⚠️ **Scores at chance level?** If the per-class recall comes out flat (around 1/5 for every class) even though the model looked fine in training, check that the semantic output tensor is contiguous. A model exported from Python can return a non-contiguous `x_semantic`, and the C++ read-out in `ICARUSNuGraphInference_module.cc` then reads the scores in the wrong order. Call `.contiguous()` on the output before returning it in the export, or on the output tensor in the module before it's read. Also check the input features aren't normalised twice (once in the export wrapper and once from the FCL constants).

### 3. Tarball

Make the `<local>` tarball of your mrb area the way you normally do for `project.py`, then check the model actually made it in:

```bash
tar -tzf <tarball> | grep '\.pt'     # must be under .../scripts/
```

Keep the master copy in `/pnfs/icarus/persistent/...` and the one the XML points at in `/pnfs/icarus/resilient/...` (resilient gets swept now and then). pnfs never overwrites, so delete the old file first.

### 4. Grid

Fill in the entities at the top of `xml/BNB_NuGraph_v10_06_00_04p04_mymodel.xml` (user, tarball, stage-0 list, name). **Run a 10-job version first** (`njobs` = 10 and a different `name`).

```bash
project.py --xml <xml> --stage stage1 --submit
project.py --xml <xml> --stage stage1 --check      # writes files.list for the caf stage
project.py --xml <xml> --stage caf --submit
```

`--check` is slow on thousands of jobs. You can also build the stage-1 list yourself from the output files that exist (`find <outdir> -name '*.root'`) and point the caf `<inputlist>` at it.

The flat CAFs then go into the CAF-level selection in the main repo (`../src/`), in Pandora or NuGraph mode.

> ⚠️ Stage-1 files live on `/pnfs/.../scratch`, which gets purged. If you want the hit-level truth study, run the analyzer (next section) before they disappear.

---

## 🔧 The truth-inclusive analyzer

What it adds to the original:

- **Reco fixes**: uninitialised cluster/PFP indices, an empty `NuGraphEventOutput`, and scores leaking from one hit to the next
- **Truth semantic labels**: `BuildSemanticLabels()`, ported from pynuml (`labels/standard.py` + `simple.py`), so truth uses the same class definitions as training
- **Overlay-safe truth matching**: reads the precomputed `Hit <-> MCParticle` associations (`HitTruthAssnsLabel: "mcassociationsGausCryoE/W"`) instead of live backtracking
- **Extra trees**: `NuGraphEdepOutput`, `NuGraphSliceOutput`, `NuGraphPFPOutput`, alongside `NuGraphHitOutput` and `NuGraphEventOutput`

Truth sentinels in `truth_semantic`:

| Value | Meaning |
|---|---|
| `0-4` | MIP, HIP, Shower, Michel, Diffuse |
| `-1` | no truth match (on overlay samples this is most hits: they're real cosmic data) |
| `-2` | broken particle chain, should be ~0 |
| `5` | invisible particle, should be small |

> 💡 **Overlay samples and truth.** Live `BackTrackerService` returns **0% truth match** on BNB + overlay stage-1 files, with no error or warning. The `mcassociationsGaus*` route fixes this. On overlay, ~10% of hits being truth-matched is expected (they're the simulated neutrino), not a bug. `notebooks/bnb_overlay_truth_analysis.ipynb` explains this in its intro.

### Running it

**Build** the analyzer in an icaruscode v10_06_00_04p04 mrb area with the branch above checked out.

**Locally**, on a handful of files:

```bash
lar -c fcl/nugraph_analyser_wtruth_v3.fcl -S my_stage1_files.list -T hist_nugraph_analyser_truth_mysample.root
```

**On the grid**, fill in `xml/BNB_NuGraph_v10_06_00_04p04_mymodel_nugraphana.xml` (tarball of the area with the analyzer, stage-1 file list) and submit the `nugraphana` stage.

For a quick look before the notebooks: `python3 tools/ngprec.py mymodel="/path/to/nugraphana/*/*.root" --max-files 50`.

> ⚠️ Read the scores with `ICARUSNuGraphAnalyzer`, not with a gallery/ROOT macro that re-joins hits from separate collections. Re-joining by channel and time mixes up which score belongs to which hit, so the plots look plausible but are wrong.

---

## 📓 Notebooks

| Notebook | Reads | Shows |
|---|---|---|
| `nugraph_event_viewer.ipynb` | `nugraph_analyser.fcl` output | Event and slice overview, predicted class per hit, filter score (signal vs noise). Set `PRED_FILE` at the top |
| `bnb_overlay_truth_analysis.ipynb` | `nugraph_analyser_wtruth_v2/v3.fcl` output, BNB + overlay | Truth-match checks, label distributions, recall / precision matrices, 68% event-level bootstrap intervals |

Point each notebook at your own output by editing the input path near the top.
