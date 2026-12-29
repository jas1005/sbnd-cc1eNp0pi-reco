#!/usr/bin/env python3
"""ngprec.py : hit-level NuGraph2 semantic recall / precision + filter keep fractions,
from ICARUSNuGraphAnalyzer (nugraphana) output. Quick terminal check of a new model before
opening the notebooks: if every class sits near 0.2 recall, the scores are scrambled
(see the "Scores at chance level?" note in ../README.md).

usage: python3 ngprec.py LABEL="glob" [LABEL2="glob" ...] [--max-files N] [--cryoE]
e.g.   python3 ngprec.py old="/path/to/old_model/nugraphana/*/*.root" new="/path/to/new_model/nugraphana/*/*.root" --max-files 50"""
import sys, glob
import numpy as np
import uproot

CLS = ["MIP", "HIP", "shower", "michel", "diffuse"]
BR = ["truth_semantic", "truth_isnu", "has_ng_output", "x_filter"] + CLS


def load(pattern, maxf, dirs):
    files = sorted(glob.glob(pattern))
    if not files:
        sys.exit(f"no files: {pattern}")
    if maxf:
        files = files[:maxf]
    parts = {b: [] for b in BR}
    nbad = 0
    for fn in files:
        try:
            with uproot.open(fn) as f:
                for d in dirs:
                    k = f"{d}/NuGraphHitOutput"
                    if k in f:
                        a = f[k].arrays(BR, library="np")
                        for b in BR:
                            parts[b].append(a[b])
        except Exception:
            nbad += 1
    return {b: np.concatenate(v) for b, v in parts.items()}, len(files), nbad


def stats(a):
    ok = a["has_ng_output"] == 1
    t = a["truth_semantic"]
    lab = ok & (t >= 0) & (t < 5)
    pred = np.stack([a[c] for c in CLS], 1).argmax(1)
    tl, pl = t[lab], pred[lab]
    cm = np.zeros((5, 5), int)
    np.add.at(cm, (tl, pl), 1)
    rec = np.array([cm[k, k] / cm[k].sum() if cm[k].sum() else np.nan for k in range(5)])
    pre = np.array([cm[k, k] / cm[:, k].sum() if cm[:, k].sum() else np.nan for k in range(5)])
    nu, non = ok & (a["truth_isnu"] == 1), ok & (a["truth_isnu"] != 1)
    keep = a["x_filter"] > 0.5
    return dict(n=int(ok.sum()), nlab=int(lab.sum()), cm=cm, rec=rec, pre=pre,
                acc=(tl == pl).mean() if len(tl) else np.nan,
                keep_nu=keep[nu].mean() if nu.any() else np.nan,
                keep_non=keep[non].mean() if non.any() else np.nan,
                frac_nu_after=(keep & nu).sum() / max((keep & ok).sum(), 1),
                frac_nu_before=nu.sum() / max(ok.sum(), 1))


def main():
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    maxf = 0
    if "--max-files" in sys.argv:
        maxf = int(sys.argv[sys.argv.index("--max-files") + 1])
        args = [x for x in args if x != str(maxf)]
    dirs = ("NuGraphAnaCryoE",) if "--cryoE" in sys.argv else ("NuGraphAnaCryoE", "NuGraphAnaCryoW")
    if not args:
        sys.exit(__doc__)
    R = {}
    for arg in args:
        lab, pat = arg.split("=", 1)
        a, nf, nbad = load(pat, maxf, dirs)
        R[lab] = stats(a)
        print(f"{lab:<10} {nf} file(s){f' ({nbad} unreadable)' if nbad else ''}  "
              f"{R[lab]['n']:,} hits with NG output, {R[lab]['nlab']:,} labelled")
    L, w = list(R), 18
    print("\n=== semantic recall / precision (labelled hits)")
    print(f"{'class':<9}" + "".join(f"{l + ' rec':>{w}}{l + ' prec':>{w}}" for l in L))
    for k, c in enumerate(CLS):
        print(f"{c:<9}" + "".join(f"{R[l]['rec'][k]:>{w}.3f}{R[l]['pre'][k]:>{w}.3f}" for l in L))
    print(f"{'accuracy':<9}" + "".join(f"{R[l]['acc']:>{w}.3f}{'':>{w}}" for l in L))
    print("\n=== filter (x_filter > 0.5)")
    for name, key in [("kept, neutrino hits", "keep_nu"), ("kept, non-neutrino hits", "keep_non"),
                      ("neutrino fraction before filter", "frac_nu_before"),
                      ("neutrino fraction after filter", "frac_nu_after")]:
        print(f"{name:<33}" + "".join(f"{R[l][key]:>{w}.3f}" for l in L))
    for l in L:
        cm = R[l]["cm"]
        print(f"\n=== {l}: confusion matrix, rows = true, cols = predicted (row-normalised)")
        print(f"{'':>9}" + "".join(f"{c[:7]:>9}" for c in CLS))
        for k, c in enumerate(CLS):
            row = cm[k] / cm[k].sum() if cm[k].sum() else np.full(5, np.nan)
            print(f"{c:>9}" + "".join(f"{v:>9.3f}" for v in row) + f"   (N={cm[k].sum()})")


if __name__ == "__main__":
    main()
