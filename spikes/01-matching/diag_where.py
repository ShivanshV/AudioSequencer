"""THROWAWAY SPIKE diagnostic: where do unmatched new-mix blocks best match in the old mix (pos, speed, key)?"""
import json, numpy as np, run
from diag_gaps import cens, TCC
from engine import SR
y_old, y_new = run.load(run.OLD_REAL), run.load(run.P_WAV)
C_old, C_new = cens(y_old), cens(y_new)
W = int(8 / TCC)
def where(q, ref):
    best = (-1, None)
    for r in np.arange(0.80, 1.201, 0.02):
        idx = np.round(np.arange(len(q)) * r).astype(int); span = idx[-1] + 1
        for k in range(12):
            S = np.roll(q, k, axis=1) @ ref.T
            acc = np.zeros(len(ref) - span)
            for i in range(len(q)): acc += S[i, idx[i]:idx[i] + len(ref) - span]
            j = int(acc.argmax()); v = acc[j] / len(q)
            if v > best[0]: best = (v, (j * TCC, round(r, 2), k))
    return best
for t0 in np.arange(250, 462, 8):
    v, (pos, r, k) = where(C_new[int(t0 / TCC):int(t0 / TCC) + W], C_old)
    print(f"new {t0:5.0f} -> old {pos:6.1f}  speed {r:.2f}  key+{k:2d}  score {v:.3f}")
