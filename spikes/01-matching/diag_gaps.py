"""THROWAWAY SPIKE diagnostic: are the unmatched regions of the real Jhalak ->
Performance pair genuinely new material, or misses? Searches each new-mix region
against the whole old mix with a deliberately looser feature (chroma CENS, all 12
key shifts, speed 0.85-1.15) and compares with known matches and an unrelated song.
"""
import json
import sys
from pathlib import Path

import librosa
import numpy as np

import run
from engine import SR

HOP = 4096
TCC = HOP / SR


def cens(y):
    return librosa.feature.chroma_cens(y=y, sr=SR, hop_length=HOP).T  # frames x 12, L2-normed


def best_match(q, ref, ratios=np.arange(0.85, 1.151, 0.025)):
    """best mean diagonal similarity of query block q (n x 12) anywhere in ref, any key/speed"""
    best = -1
    for r in ratios:
        n = len(q)
        idx = np.round(np.arange(n) * r).astype(int)
        span = idx[-1] + 1
        if span >= len(ref):
            continue
        for k in range(12):
            qk = np.roll(q, k, axis=1)
            # sliding: mean over i of qk[i] . ref[s + idx[i]]
            S = qk @ ref.T                               # n x R
            acc = np.zeros(len(ref) - span)
            for i in range(n):
                acc += S[i, idx[i]:idx[i] + len(ref) - span]
            best = max(best, float(acc.max() / n))
    return best


def main():
    res = json.loads((run.OUT / "results.json").read_text())
    rj = next(r for r in res if r["case"] == "real_jhalak")
    y_old, y_new = run.load(run.OLD_REAL), run.load(run.P_WAV)
    neg = run.load(Path.home() / "Downloads" / "Flight's Booked.mp3")  # unrelated song: negative control
    C_old, C_new, C_neg = cens(y_old), cens(y_new), cens(neg)
    W = int(8 / TCC)  # 8 s query blocks
    def blocks(a, b):
        return [(t, t + 8) for t in np.arange(a, b - 8 + 1e-9, 8)]
    print("query block (new s) | best vs OLD | best vs unrelated song")
    rows = []
    for label, ranges in (("matched", [(s["new0"], s["new1"]) for s in rj["segments"] if s["new1"] - s["new0"] > 20]),
                          ("gap", [tuple(g) for g in rj["gaps"] if g[1] - g[0] >= 8])):
        for a, b in ranges:
            for t0, t1 in blocks(a, b):
                q = C_new[int(t0 / TCC):int(t0 / TCC) + W]
                if len(q) < W:
                    continue
                if label == "matched" and len([r for r in rows if r[0] == "matched"]) >= 12:
                    break
                bo, bn = best_match(q, C_old), best_match(q, C_neg)
                rows.append((label, t0, bo, bn))
                print(f"{label:8s} {t0:6.1f}-{t1:6.1f} | {bo:.3f} | {bn:.3f}")
    for lab in ("matched", "gap"):
        o = [r[2] for r in rows if r[0] == lab]
        n = [r[3] for r in rows if r[0] == lab]
        if o:
            print(f"{lab}: vs old median {np.median(o):.3f} (min {min(o):.3f}, max {max(o):.3f}); "
                  f"vs unrelated median {np.median(n):.3f} (max {max(n):.3f})")
    json.dump(rows, open(run.OUT / "diag_gaps.json", "w"), default=float)


if __name__ == "__main__":
    main()
