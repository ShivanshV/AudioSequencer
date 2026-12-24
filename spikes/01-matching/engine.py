"""THROWAWAY SPIKE. Do not import or copy into production code.

Format-agnostic timing engine: given old and new mono audio, build a piecewise
time map old -> new with gaps, cuts, ambiguous zones and per-segment confidence.

Stages
  1. coarse: mel features at ~93 ms; similarity matrices vs speed variants of the
     old mix (pitch-preserved = time-resampled features, non-pitch-preserved =
     resampled audio); diagonal smoothing; Viterbi over new frames choosing one
     old position (or INSERT) per frame, penalising jumps.
  2. fine: onset-envelope cross-correlation in 3 s windows per segment, robust
     linear fit old = r*new + b.
  3. boundaries: best split point between neighbouring segments at ~11.6 ms;
     ambiguity via "jump slack" (could the jump be moved and still match?).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

import librosa
import numpy as np
from scipy.signal import resample_poly

SR = 22050
HOP_C = 2048            # coarse hop (~92.9 ms)
HOP_F = 256             # fine hop (~11.6 ms)
L = 16                  # diagonal smoothing length in coarse frames (~1.5 s)
RATIOS = [0.92, 0.94, 0.96, 0.98, 1.0, 1.02, 1.04, 1.06, 1.08]
TOPK = 8
BEAM = 24
JUMP = 1.5              # Viterbi jump penalty
JITTER = 0.08           # penalty for +-1 frame slip inside a segment
INS_ENTER = 0.75        # penalty to enter/leave INSERT
TAU = 0.55              # INSERT emission (similarity a frame must beat to be "matched")
SLACK_MIN_S = 0.6       # jump slack longer than this => ambiguous region
EDGE_MARGIN_S = 0.10    # cue start/end within this of a segment edge => "near edit"
MIN_SEG_S = 1.0

TC = HOP_C / SR
TF = HOP_F / SR


@dataclass
class Segment:
    new0: float
    new1: float
    old0: float           # old time at new0
    ratio: float          # d old / d new
    mode: str             # "pp" pitch-preserved or "np"
    conf: float = 1.0     # fraction of fine windows that agree
    resid_ms: float = 0.0
    lowconf: bool = False

    def old_at(self, t_new: float) -> float:
        return self.old0 + (t_new - self.new0) * self.ratio

    def new_at(self, t_old: float) -> float:
        return self.new0 + (t_old - self.old0) / self.ratio

    @property
    def old1(self) -> float:
        return self.old_at(self.new1)


@dataclass
class TimeMap:
    segments: list[Segment]
    gaps: list[tuple[float, float]]                    # new-time ranges with no source
    ambiguous_old: list[tuple[float, float]] = field(default_factory=list)
    uncertain_old: list[tuple[float, float]] = field(default_factory=list)
    old_len: float = 0.0
    new_len: float = 0.0

    def _in(self, ranges, t):
        return any(a <= t <= b for a, b in ranges)

    def locate(self, t_old: float):
        return [s for s in self.segments if s.old0 - 1e-6 <= t_old <= s.old1 + 1e-6]

    def map_point(self, t_old: float):
        """-> (new_time | None, status)"""
        segs = self.locate(t_old)
        if not segs:
            return None, "cut"
        s = segs[0]
        t_new = s.new_at(t_old)
        if len(segs) > 1:
            return t_new, "dup"
        if self._in(self.ambiguous_old, t_old):
            return t_new, "ambiguous"
        if self._in(self.uncertain_old, t_old):
            return t_new, "near_edit"
        if s.lowconf:
            return t_new, "low_conf"
        return t_new, "ok"

    def map_cue(self, start: float, dur: float):
        """-> (new_start | None, new_dur | None, status). status 'ok' = unflagged."""
        end = start + dur
        ns, st = self.map_point(start)
        if ns is None:
            return None, None, "cut"
        s = self.locate(start)[0]
        if end > s.old1 + EDGE_MARGIN_S:
            # runs past the end of its source segment: crosses an edit point
            return ns, dur / s.ratio, "crosses"
        ne = s.new_at(min(end, s.old1))
        if st == "ok":
            _, st_end = self.map_point(min(end, s.old1))
            if st_end in ("ambiguous", "low_conf"):
                st = st_end
            elif self._in(self.ambiguous_old, start) or any(
                    a < end and b > start for a, b in self.ambiguous_old):
                st = "ambiguous"
        return ns, ne - ns, st


# ---------------------------------------------------------------- features

def _mel(y, hop, n_fft):
    m = librosa.feature.melspectrogram(y=y, sr=SR, n_fft=n_fft, hop_length=hop,
                                       n_mels=64, fmin=40, fmax=10000, power=2.0)
    return np.log1p(1000 * m).T.astype(np.float32)          # frames x 64


def _norm(F, mu, sd):
    Z = (F - mu) / sd
    Z -= Z.mean(axis=1, keepdims=True)
    Z /= np.linalg.norm(Z, axis=1, keepdims=True) + 1e-6
    return Z


def _interp_frames(F, ratio):
    """Feature sequence as if audio were sped up by `ratio` (pitch preserved):
    frame j of result corresponds to old frame j*ratio."""
    n = int(np.floor((len(F) - 1) / ratio)) + 1
    x = np.arange(n) * ratio
    i0 = np.floor(x).astype(int)
    i1 = np.minimum(i0 + 1, len(F) - 1)
    w = (x - i0)[:, None].astype(np.float32)
    return F[i0] * (1 - w) + F[i1] * w


def _smooth_diag(S, Lw):
    """max(forward mean, backward mean) of length Lw along slope-1 diagonals."""
    n, m = S.shape
    P = np.zeros((n + Lw, m + Lw), np.float32)
    P[:n, :m] = S
    fwd = np.zeros((n, m), np.float32)
    for k in range(Lw):
        fwd += P[k:k + n, k:k + m]
    fwd /= Lw
    bwd = np.full((n, m), -1.0, np.float32)
    bwd[Lw - 1:, Lw - 1:] = fwd[:n - Lw + 1, :m - Lw + 1]
    # near the matrix start the backward window is short: fall back to fwd
    return np.maximum(fwd, bwd)


# ---------------------------------------------------------------- stage 1

class _Variant:
    def __init__(self, ratio, mode, Fv):
        self.ratio, self.mode, self.F = ratio, mode, Fv


def _variants(y_old, Fo_raw, mu, sd):
    out = []
    Fo = _norm(Fo_raw, mu, sd)
    for r in RATIOS:
        out.append(_Variant(r, "pp", Fo if r == 1.0 else _norm(_interp_frames(Fo_raw, r), mu, sd)))
    for r in RATIOS:
        if r == 1.0:
            continue
        fr = Fraction(r).limit_denominator(100)
        y_r = resample_poly(y_old, fr.denominator, fr.numerator).astype(np.float32)
        out.append(_Variant(r, "np", _norm(_mel(y_r, HOP_C, 4096), mu, sd)))
    return out


def _coarse(y_old, y_new):
    Fo_raw = _mel(y_old, HOP_C, 4096)
    Fn_raw = _mel(y_new, HOP_C, 4096)
    allF = np.vstack([Fo_raw, Fn_raw])
    mu, sd = allF.mean(0), allF.std(0) + 1e-3
    Fn = _norm(Fn_raw, mu, sd)
    vs = _variants(y_old, Fo_raw, mu, sd)
    Ms = []
    cands = []  # per variant: (N x 3) j indices and scores
    for v in vs:
        S = Fn @ v.F.T
        M = _smooth_diag(S, L).astype(np.float16)
        Ms.append(M)
        Mw = M.astype(np.float32)
        js, sc = [], []
        cols = np.arange(Mw.shape[1])[None, :]
        for _ in range(3):
            j = Mw.argmax(1)
            js.append(j)
            sc.append(Mw[np.arange(len(j)), j])
            Mw[np.abs(cols - j[:, None]) < L] = -9
        cands.append((np.stack(js, 1), np.stack(sc, 1)))
    return Fn, vs, Ms, cands


def _viterbi(vs, Ms, cands, N):
    # state = (v, j) or INS = (-1, -1)
    INS = (-1, -1)
    prev = {INS: (0.0 + TAU, None)}  # state -> (score, backpointer index)
    history = []
    for i in range(N):
        pool = {}
        for v_idx, (js, sc) in enumerate(cands):
            for c in range(js.shape[1]):
                pool[(v_idx, int(js[i, c]))] = float(sc[i, c])
        # keep best TOPK by emission, after dedup by old time
        items = sorted(pool.items(), key=lambda kv: -kv[1])
        chosen, seen = {}, []
        for (v_idx, j), e in items:
            t_old = j * TC * vs[v_idx].ratio
            if any(abs(t_old - t) < 0.5 and abs(vs[v_idx].ratio - rr) < 0.015 for t, rr in seen):
                continue
            seen.append((t_old, vs[v_idx].ratio))
            chosen[(v_idx, j)] = e
            if len(chosen) >= TOPK:
                break
        # continuations of previous states
        for (v_idx, j) in prev:
            if v_idx < 0:
                continue
            for dj in (1, 0, 2):
                jj = j + dj
                if jj < Ms[v_idx].shape[1] and (v_idx, jj) not in chosen:
                    chosen[(v_idx, jj)] = float(Ms[v_idx][i, jj])
        chosen[INS] = TAU
        prev_items = list(prev.items())
        new = {}
        for st, e in chosen.items():
            best, bp = -1e9, None
            for pst, (ps, _) in prev_items:
                if st == INS:
                    cost = 0.0 if pst == INS else INS_ENTER
                elif pst == INS:
                    cost = INS_ENTER
                elif pst[0] == st[0]:
                    dj = st[1] - pst[1]
                    cost = 0.0 if dj == 1 else (JITTER if dj in (0, 2) else JUMP)
                else:
                    cost = JUMP
                val = ps - cost
                if val > best:
                    best, bp = val, pst
            new[st] = (best + e, bp)
        # beam
        if len(new) > BEAM:
            keep = sorted(new.items(), key=lambda kv: -kv[1][0])[:BEAM]
            if INS not in dict(keep):
                keep.append((INS, new[INS]))
            new = dict(keep)
        history.append({k: v[1] for k, v in new.items()})
        prev = new
    # backtrack
    st = max(prev.items(), key=lambda kv: kv[1][0])[0]
    path = [st]
    for i in range(N - 1, 0, -1):
        st = history[i][st]
        path.append(st)
    return path[::-1]


def _split_linear(x, y, tol=2.5 * TC, min_len=int(2.0 / TC)):
    """Recursive split of a run into linear pieces (max residual <= tol)."""
    n = len(x)
    if n < 2 * min_len:
        return [(0, n)]
    r, b = np.polyfit(x, y, 1)
    if np.max(np.abs(y - (r * x + b))) <= tol:
        return [(0, n)]
    best, bk = np.inf, None
    for k in range(min_len, n - min_len, 2):
        e = 0.0
        for xs, ys in ((x[:k], y[:k]), (x[k:], y[k:])):
            rr, bb = np.polyfit(xs, ys, 1)
            e += np.sum((ys - (rr * xs + bb)) ** 2)
        if e < best:
            best, bk = e, k
    if bk is None:
        return [(0, n)]
    left = _split_linear(x[:bk], y[:bk], tol, min_len)
    right = _split_linear(x[bk:], y[bk:], tol, min_len)
    return left + [(a + bk, c + bk) for a, c in right]


def _path_to_segments(path, vs):
    segs, gaps = [], []
    i = 0
    N = len(path)
    while i < N:
        v, j = path[i]
        k = i
        if v < 0:
            while k + 1 < N and path[k + 1][0] < 0:
                k += 1
            gaps.append((i * TC, (k + 1) * TC))
        else:
            while k + 1 < N and path[k + 1][0] == v and 0 <= path[k + 1][1] - path[k][1] <= 2:
                k += 1
            # fit old = r*new + b from the path itself (slips inside a run carry
            # drift); split the run wherever the slope changes.
            idx = np.arange(i, k + 1)
            jj = np.array([path[q][1] for q in idx])
            tn, to = idx * TC, jj * TC * vs[v].ratio
            for a0, a1 in _split_linear(tn, to):
                x, y = tn[a0:a1], to[a0:a1]
                if len(x) >= 4:
                    r, b = np.polyfit(x, y, 1)
                    if not (0.85 < r < 1.15):
                        r, b = vs[v].ratio, np.median(y - vs[v].ratio * x)
                else:
                    r, b = vs[v].ratio, np.median(y - vs[v].ratio * x)
                n0, n1 = x[0], x[-1] + TC
                segs.append(Segment(n0, n1, b + r * n0, float(r), vs[v].mode))
        i = k + 1
    return segs, gaps


# ---------------------------------------------------------------- stage 2

def _env(y):
    e = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP_F, n_mels=64)
    e = e - np.convolve(e, np.ones(64) / 64, mode="same")   # remove slow trend
    return e.astype(np.float32)


def _refine(seg, eo, en):
    W = 3.0 if seg.new1 - seg.new0 >= 3.0 else max(seg.new1 - seg.new0, 1.0)
    centers = np.arange(seg.new0 + W / 2, seg.new1 - W / 2 + 1e-6, 1.0)
    if len(centers) == 0:
        centers = np.array([(seg.new0 + seg.new1) / 2])
    lags = np.arange(-0.25, 0.25 + 1e-9, TF)
    to = np.arange(len(eo)) * TF
    pts = []
    for c in centers:
        tn = np.arange(c - W / 2, c + W / 2, TF)
        idx = np.clip((tn / TF).astype(int), 0, len(en) - 1)
        a = en[idx] - en[idx].mean()
        if np.linalg.norm(a) < 1e-6:
            continue
        best, bl, scores = -2, 0.0, []
        for lag in lags:
            b = np.interp(seg.old_at(tn) + lag, to, eo)
            b = b - b.mean()
            s = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
            scores.append(s)
        scores = np.array(scores)
        k = int(scores.argmax())
        if 0 < k < len(scores) - 1:  # parabolic refine
            y0, y1, y2 = scores[k - 1:k + 2]
            d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2 + 1e-12)
        else:
            d = 0.0
        pts.append((c, seg.old_at(c) + lags[k] + d * TF, scores[k]))
    if not pts:
        seg.lowconf = True
        return seg
    P = np.array(pts)
    good = P[:, 2] > 0.5
    x, y = P[good, 0], P[good, 1]
    if len(x) >= 3:
        for _ in range(3):
            A = np.vstack([x, np.ones_like(x)]).T
            (r, b), *_ = np.linalg.lstsq(A, y, rcond=None)
            res = y - (r * x + b)
            keep = np.abs(res) < max(0.03, 2.5 * np.std(res))
            if keep.all():
                break
            x, y = x[keep], y[keep]
        seg.ratio = float(r)
        seg.old0 = float(r * seg.new0 + b)
        seg.resid_ms = float(np.std(res) * 1000)
    elif len(x) >= 1:
        seg.old0 += float(np.median(y - np.array([seg.old_at(q) for q in x])))
        seg.resid_ms = 0.0
    seg.conf = float(good.mean()) if len(x) else 0.0
    seg.lowconf = seg.conf < 0.6 or seg.resid_ms > 25
    return seg


# ---------------------------------------------------------------- stage 3

def _fine_sim(Fo_f, Fn_f, seg, t_new):
    """cosine similarity between new frames at t_new and old frames at seg's map."""
    i_n = np.clip(np.round(t_new / TF).astype(int), 0, len(Fn_f) - 1)
    i_o = np.round(seg.old_at(t_new) / TF).astype(int)
    ok = (i_o >= 0) & (i_o < len(Fo_f))
    s = np.full(len(t_new), -0.2, np.float32)
    s[ok] = np.sum(Fn_f[i_n[ok]] * Fo_f[i_o[ok]], axis=1)
    return np.convolve(s, np.ones(5) / 5, mode="same")


def _boundaries(tm: TimeMap, Fo_f, Fn_f):
    segs = sorted(tm.segments, key=lambda s: s.new0)
    uncertain = []
    span = 0.6
    done = set()
    for a, b in zip(segs, segs[1:]):
        if b.new0 - a.new1 > 0.5:     # a gap in between: handled below
            continue
        done.add((id(a), "end"))
        done.add((id(b), "start"))
        c = 0.5 * (a.new1 + b.new0)
        t = np.arange(c - span, c + span, TF)
        sa, sb = _fine_sim(Fo_f, Fn_f, a, t), _fine_sim(Fo_f, Fn_f, b, t)
        gain = np.concatenate([[0], np.cumsum(sa - sb)])
        k = int(gain.argmax())
        split = c - span + k * TF
        a.new1 = split
        b.old0 = b.old_at(split)
        b.new0 = split
        # transition width: both maps worse than their own interiors
        ia = np.median(_fine_sim(Fo_f, Fn_f, a, np.arange(max(a.new0, split - 3), split - 0.3, TF)))
        ib = np.median(_fine_sim(Fo_f, Fn_f, b, np.arange(split + 0.3, min(b.new1, split + 3), TF)))
        bad = (sa < 0.8 * ia) & (sb < 0.8 * ib)
        w0, w1 = split - EDGE_MARGIN_S, split + EDGE_MARGIN_S
        if bad.any():
            tb = t[bad]
            tb = tb[np.abs(tb - split) < span * 0.9]
            if len(tb):
                w0, w1 = min(w0, tb.min() - 0.02), max(w1, tb.max() + 0.02)
        uncertain += [(a.old_at(w0), a.old_at(w1)), (b.old_at(w0), b.old_at(w1))]
    # edges against gaps / file ends. Coarse edges can be off by up to the
    # smoothing length either way, and a dropped spurious match can leave a real
    # segment starting late, so search outward into the neighbouring gap too.
    order = sorted(segs, key=lambda s: s.new0)
    for n_, s in enumerate(order):
        for side in ("start", "end"):
            if (id(s), side) in done:
                continue
            edge = s.new0 if side == "start" else s.new1
            if side == "start":
                room = s.new0 - (order[n_ - 1].new1 if n_ > 0 else 0.0)
            else:
                room = (order[n_ + 1].new0 if n_ + 1 < len(order) else tm.new_len) - s.new1
            outward = float(np.clip(room, 0.6, 6.0))
            reach = L * TC + 0.6
            deep = min(reach + 1.5, s.new1 - s.new0)
            if side == "end":
                t = np.arange(edge - deep, edge + outward, TF)
            else:
                t = np.arange(edge - outward, edge + deep, TF)
            t = t[(t >= 0) & (t <= tm.new_len)]
            if len(t) < 10:
                continue
            sim = _fine_sim(Fo_f, Fn_f, s, t)
            # background: same mapping deliberately displaced by 7.3 s
            shifted = Segment(s.new0, s.new1, s.old0 + 7.3, s.ratio, s.mode)
            bg = float(np.median(_fine_sim(Fo_f, Fn_f, shifted, t)))
            if side == "end":
                m = t < edge - reach
                inside_ref = np.median(sim[m]) if m.sum() > 10 else np.max(sim)
                seq = sim
            else:
                m = t > edge + reach
                inside_ref = np.median(sim[m]) if m.sum() > 10 else np.max(sim)
                seq = sim[::-1]
            thr = 0.5 * (inside_ref + bg)
            g = np.concatenate([[0], np.cumsum(seq - thr)])
            k = int(g.argmax())
            if side == "end":
                s.new1 = float(np.clip(t[0] + k * TF, s.new0 + 0.2, tm.new_len))
                if tm.new_len - s.new1 < 0.05:
                    s.new1 = tm.new_len
                uncertain.append((s.old1 - EDGE_MARGIN_S, s.old1 + EDGE_MARGIN_S))
            else:
                new_edge = float(np.clip(t[-1] - k * TF + TF, 0.0, s.new1 - 0.2))
                if new_edge < 0.05:
                    new_edge = 0.0
                s.old0 = s.old_at(new_edge)
                s.new0 = new_edge
                uncertain.append((s.old0 - EDGE_MARGIN_S, s.old0 + EDGE_MARGIN_S))
    tm.uncertain_old = uncertain


def _slack(vs, Fn, segs_path, path):
    """Jump slack: at each jump, how far can the jump point move with the new
    audio still matching equally well? Long slack => ambiguous source."""
    amb = []
    N = len(path)
    nmin = int(SLACK_MIN_S / TC)

    def sim(v, i, j):
        # mean over 4 frames: tolerant to sub-frame phase offsets between repeats
        F = vs[v].F
        acc = []
        for d in range(4):
            ii, jj = i + d, j + d
            if 0 <= jj < len(F) and 0 <= ii < N:
                acc.append(float(Fn[ii] @ F[jj]))
        return float(np.mean(acc)) if acc else -1.0

    for i in range(N - 1):
        p, q = path[i], path[i + 1]
        if p[0] < 0 or q[0] < 0:
            continue
        if p[0] == q[0] and 0 <= q[1] - p[1] <= 2:
            continue
        # backward: frames i-k.. could come from q's extension backwards
        k = 0
        while i - k >= 0 and path[i - k][0] == p[0]:
            a = sim(p[0], i - k, path[i - k][1])
            b = sim(q[0], i - k, q[1] - (k + 1))
            if b < a - 0.15 or b < 0.6:
                break
            k += 1
        if k >= nmin:
            rp, rq = vs[p[0]].ratio, vs[q[0]].ratio
            amb.append(((path[i][1] - k) * TC * rp, (path[i][1] + 1) * TC * rp))
            amb.append(((q[1] - k - 1) * TC * rq, q[1] * TC * rq))
        # forward: frames i+1.. could come from p's extension forwards
        k = 0
        while i + 1 + k < N and path[i + 1 + k][0] == q[0]:
            a = sim(q[0], i + 1 + k, path[i + 1 + k][1])
            b = sim(p[0], i + 1 + k, p[1] + k + 1)
            if b < a - 0.15 or b < 0.6:
                break
            k += 1
        if k >= nmin:
            rp, rq = vs[p[0]].ratio, vs[q[0]].ratio
            amb.append(((p[1] + 1) * TC * rp, (p[1] + k + 1) * TC * rp))
            amb.append((q[1] * TC * rq, (q[1] + k) * TC * rq))
    return amb


def _repeat_ambiguity(tm: TimeMap, vs, Ms, Fo_f, Fn_f):
    """At each segment edge: does the new audio there also match another old
    location about as well? If so, and the repeat reaches the edge, the source
    is ambiguous (context cannot anchor it). Flag both old ranges."""
    amb = []
    pp = [k for k, v in enumerate(vs) if v.mode == "pp"]
    for s in tm.segments:
        v = min(pp, key=lambda k: abs(vs[k].ratio - s.ratio))
        r_v = vs[v].ratio
        M = Ms[v]
        for side in ("start", "end"):
            seg_len = s.new1 - s.new0
            if seg_len < 2.0:
                continue
            t_row = s.new0 + min(1.0, seg_len / 2) if side == "start" else s.new1 - min(1.0, seg_len / 2)
            row = int(np.clip(round(t_row / TC), 0, M.shape[0] - 1))
            j_own = int(round(s.old_at(t_row) / (TC * r_v)))
            if not (0 <= j_own < M.shape[1]):
                continue
            mrow = M[row].astype(np.float32).copy()
            own = float(mrow[max(0, j_own - 2):j_own + 3].max())
            excl = int(1.5 / TC)
            # coarse only nominates (phase offsets lower coarse scores); the
            # fine walk below decides
            mrow[max(0, j_own - excl):j_own + excl + 1] = -9
            for _ in range(5):
                j_alt = int(mrow.argmax())
                if mrow[j_alt] < own - 0.25:
                    break
                mrow[max(0, j_alt - excl):j_alt + excl + 1] = -9
                # fine-align the alternative near the edge
                base = j_alt * TC * r_v
                tw = np.arange(t_row - 1.0, t_row + 1.0, TF)
                best, bo = -9, 0.0
                for off in np.arange(-0.15, 0.15 + 1e-9, TF):
                    alt = Segment(t_row, t_row + 1, base + off, s.ratio, s.mode)
                    val = float(np.mean(_fine_sim(Fo_f, Fn_f, alt, tw)))
                    if val > best:
                        best, bo = val, off
                alt = Segment(t_row, t_row + 1, base + bo, s.ratio, s.mode)
                # walk inward from the edge while the alternative is as good
                step, win, d = 0.5, 1.0, 0.0
                while d + win <= seg_len:
                    if side == "start":
                        w = np.arange(s.new0 + d, s.new0 + d + win, TF)
                    else:
                        w = np.arange(s.new1 - d - win, s.new1 - d, TF)
                    so = float(np.mean(_fine_sim(Fo_f, Fn_f, s, w)))
                    sa = float(np.mean(_fine_sim(Fo_f, Fn_f, alt, w)))
                    if sa < so - 0.08:
                        break
                    d += step
                if d >= SLACK_MIN_S:
                    if side == "start":
                        n0, n1 = s.new0, s.new0 + d + win / 2
                    else:
                        n0, n1 = s.new1 - d - win / 2, s.new1
                    amb.append((s.old_at(n0), s.old_at(n1)))
                    amb.append((alt.old_at(n0), alt.old_at(n1)))
    return amb


# ---------------------------------------------------------------- public

def align(y_old: np.ndarray, y_new: np.ndarray) -> TimeMap:
    """y_* : mono float32 at SR."""
    Fn, vs, Ms, cands = _coarse(y_old, y_new)
    N = len(Fn)
    path = _viterbi(vs, Ms, cands, N)
    segs, gaps = _path_to_segments(path, vs)
    amb = _slack(vs, Fn, segs, path)
    eo, en = _env(y_old), _env(y_new)
    segs = [_refine(s, eo, en) for s in segs]
    # fine stage found no agreement at all: not a real match -> unmatched
    segs = [s for s in segs if s.conf >= 0.3]
    tm = TimeMap(segs, gaps, amb, old_len=len(y_old) / SR, new_len=len(y_new) / SR)
    Fo_f = _mel(y_old, HOP_F, 2048)
    Fn_f = _mel(y_new, HOP_F, 2048)
    allF = np.vstack([Fo_f, Fn_f])
    mu, sd = allF.mean(0), allF.std(0) + 1e-3
    Fo_n, Fn_n = _norm(Fo_f, mu, sd), _norm(Fn_f, mu, sd)
    _boundaries(tm, Fo_n, Fn_n)
    tm.ambiguous_old += _repeat_ambiguity(tm, vs, Ms, Fo_n, Fn_n)
    del Ms
    # drop slivers created by boundary moves; recompute gaps from coverage
    tm.segments = [s for s in tm.segments if s.new1 - s.new0 >= MIN_SEG_S or not s.lowconf]
    tm.segments = [s for s in tm.segments if s.new1 - s.new0 > 0.2]
    for s in tm.segments:
        if s.new1 - s.new0 < MIN_SEG_S:
            s.lowconf = True
        if s.new1 - s.new0 < 4.0 and abs(s.ratio - 1.0) > 0.01:
            s.lowconf = True
    cov = sorted((s.new0, s.new1) for s in tm.segments)
    gaps, t = [], 0.0
    for a, b in cov:
        if a - t > 0.3:
            gaps.append((t, a))
        t = max(t, b)
    if tm.new_len - t > 0.3:
        gaps.append((t, tm.new_len))
    tm.gaps = gaps
    return tm
