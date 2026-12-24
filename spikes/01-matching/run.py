"""THROWAWAY SPIKE harness. Builds synthetic edits with known truth from the final
Performance Mix, probes them with the real cue times from Legends Finale.qxw
(read-only), scores against the approved criteria (docs/RESEARCH.md §3), then
runs the real Jhalak -> Performance Mix pair.

usage: .venv/bin/python run.py [case ...]
"""
from __future__ import annotations

import json
import re
import sys
import time
from fractions import Fraction
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

import engine
from engine import SR

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "samples"
P_WAV = SAMPLES / "UTDRaftaar_PerformanceMix_2026 (mp3cut.net).wav"
OLD_REAL = SAMPLES / "Raftaar Jhalak Backdrop.wav"
QXW = SAMPLES / "Legends Finale.qxw"
DL = Path.home() / "Downloads"
REAL_PAIRS = {
    # name: (old, new) -- read-only
    "real_jhalak": (OLD_REAL, P_WAV),
    "real_cut": (DL / "UTDRaftaar_PerformanceMix_2026.mp3", DL / "UTDRaftaar_PerformanceMix_2026 (mp3cut.net).mp3"),
}
OUT = Path(__file__).parent / "out"


def load(path):
    y, sr = sf.read(str(path), dtype="float32", always_2d=True)
    return librosa.resample(y.mean(1), orig_sr=sr, target_sr=SR).astype(np.float32)


def read_cues(path):
    t = Path(path).read_text(encoding="utf-8")
    audio_ids = set(re.findall(r'<Function ID="(\d+)" Type="Audio"', t))
    cues = []
    for fid, s, d in re.findall(r'<ShowFunction ID="(\d+)" StartTime="(\d+)" Duration="(\d+)"', t):
        if fid not in audio_ids:
            cues.append((int(s) / 1000, int(d) / 1000))
    return cues


# ------------------------------------------------------------ case building
# old_spec: list of (p0, p1) ranges of P concatenated into the old mix.
# new_spec: items referencing OLD coordinates:
#   ("old", o0, o1, ratio, mode, xfade_s)   ratio = d old / d new (1.05 = 5% faster)
#   ("ins", seconds)                         new material

def O(o0, o1, ratio=1.0, mode="pp", xf=0.0):
    return ("old", o0, o1, ratio, mode, xf)


CASES = {
    "cut":                ([(0, None)], [O(0, 120), O(160, None)]),
    "swap":               ([(0, None)], [O(0, 100), O(250, 330), O(180, 250), O(100, 180), O(330, None)]),
    "insert":             ([(0, None)], [O(0, 200), ("ins", 8.0), O(200, None)]),
    "speed_pp":           ([(0, None)], [O(0, 200), O(200, 260, 1.05, "pp"), O(260, None)]),
    "speed_np":           ([(0, None)], [O(0, 200), O(200, 260, 1.05, "np"), O(260, None)]),
    "crossfade":          ([(0, None)], [O(0, 120), O(160, None, xf=0.5)]),
    "short_move":         ([(0, None)], [O(0, 300), O(400, 403), O(300, 400), O(403, None)]),
    "repeat_resolvable":  ([(0, 250), (150, 200), (250, None)], [O(0, 250), O(300, None)]),
    "repeat_ambiguous":   ([(0, 200), (150, 200), (200, None)], [O(0, 200), O(250, None)]),
    # same audio as repeat_ambiguous, opposite truth (first copy deleted)
    "repeat_ambiguous_b": ([(0, 200), (150, 200), (200, None)], [O(0, 150), O(200, None)]),
    "combined":           ([(0, None)], [O(0, 60), O(90, 150, xf=0.5), O(300, 350), O(200, 300),
                                         O(150, 200), ("ins", 8.0), O(350, 400, 1.04, "pp"), O(400, None)]),
}


def build(P, old_spec, new_spec, ins_src):
    Plen = len(P) / SR
    old_spec = [(a, Plen if b is None else b) for a, b in old_spec]
    old = np.concatenate([P[int(a * SR):int(b * SR)] for a, b in old_spec])
    old_len = len(old) / SR
    old_pieces, off = [], 0.0          # (old0, old1, p0)
    for a, b in old_spec:
        old_pieces.append((off, off + b - a, a))
        off += b - a
    # repeated old ranges: P content used more than once
    repeated = []
    for i, (o0, o1, p0) in enumerate(old_pieces):
        for j, (q0, q1, pp0) in enumerate(old_pieces):
            if i != j:
                lo, hi = max(p0, pp0), min(p0 + o1 - o0, pp0 + q1 - q0)
                if hi > lo:
                    repeated.append((o0 + lo - p0, o0 + hi - p0))
    new = np.zeros(0, np.float32)
    truth, inserts, ins_cursor = [], [], 0
    for item in new_spec:
        if item[0] == "ins":
            chunk = ins_src[ins_cursor:ins_cursor + int(item[1] * SR)]
            ins_cursor += len(chunk)
            xf = 0.0
            kind = ("ins",)
        else:
            _, o0, o1, r, mode, xf = item
            o1 = old_len if o1 is None else o1
            chunk = old[int(o0 * SR):int(o1 * SR)]
            if r != 1.0:
                if mode == "pp":
                    chunk = librosa.effects.time_stretch(chunk, rate=r)
                else:
                    fr = Fraction(r).limit_denominator(100)
                    chunk = resample_poly(chunk, fr.denominator, fr.numerator).astype(np.float32)
            kind = ("old", o0, o1, r)
        n_xf = int(xf * SR)
        start = (len(new) - n_xf) / SR
        if n_xf:
            fade = np.linspace(0, np.pi / 2, n_xf, dtype=np.float32)
            new[-n_xf:] = new[-n_xf:] * np.cos(fade) + chunk[:n_xf] * np.sin(fade)
            new = np.concatenate([new, chunk[n_xf:]])
        else:
            new = np.concatenate([new, chunk])
        end = len(new) / SR
        if kind[0] == "ins":
            inserts.append((start, end))
        else:
            truth.append(dict(new0=start, new1=end, old0=kind[1], old1=kind[2], ratio=kind[3], xf=xf))
    return old, new.astype(np.float32), old_pieces, truth, inserts, repeated


def old_cues(cues, old_pieces):
    out = []
    for s, d in cues:
        for o0, o1, p0 in old_pieces:
            if p0 <= s < p0 + (o1 - o0):
                out.append((o0 + s - p0, d))
    return out


def truth_point(truth, t):
    for p in truth:
        if p["old0"] <= t < p["old1"]:
            return p["new0"] + (t - p["old0"]) / p["ratio"], p
    return None, None


def truth_cue(truth, s, d):
    ns, p = truth_point(truth, s)
    if ns is None:
        return "cut", None, None
    if s + d > p["old1"] + 0.05:
        return "crosses", ns, None
    return "ok", ns, ns + d / p["ratio"]


def edit_points(truth, old_len):
    pts = set()
    for p in truth:
        pts.add(p["old0"])
        pts.add(p["old1"])
    return sorted(x for x in pts if 0 < x < old_len)


def score(name, tm, old_len, truth, inserts, repeated, cues, runtime):
    edits = np.array(edit_points(truth, old_len) or [-1e9])
    near = lambda t: np.min(np.abs(edits - t)) < 0.5
    in_rep = lambda a, b: any(x < b and y > a for x, y in repeated)
    rows = []
    for s, d in cues:
        ts, tns, tne = truth_cue(truth, s, d)
        ns, nd, ps = tm.map_cue(s, d)
        err = None
        if ts == "ok" and ns is not None:
            err = max(abs(ns - tns), abs(ns + nd - tne)) * 1000
        unamb = ts == "ok" and not near(s) and not near(s + d) and not in_rep(s, s + d)
        rows.append(dict(s=s, d=d, truth=ts, pred=ps, err_ms=err, unamb=unamb))
    # point probes every 250 ms
    prow = []
    for t in np.arange(0, old_len, 0.25):
        tn, p = truth_point(truth, t)
        pn, ps = tm.map_point(t)
        err = abs(pn - tn) * 1000 if (tn is not None and pn is not None) else None
        prow.append(dict(t=t, truth="ok" if tn is not None else "cut", pred=ps, err_ms=err,
                         unamb=tn is not None and not near(t) and not in_rep(t, t + 0.01)))
    def crit(rs):
        unfl = [r for r in rs if r["pred"] == "ok"]
        unfl_truthok = [r for r in unfl if r["truth"] == "ok" and r["err_ms"] is not None]
        c1 = np.mean([r["err_ms"] <= 50 for r in unfl_truthok]) if unfl_truthok else 1.0
        wrong = [r for r in unfl if r["truth"] != "ok" or r["err_ms"] is None or r["err_ms"] > 200]
        cutr = [r for r in rs if r["truth"] == "cut"]
        c3 = np.mean([r["pred"] != "ok" for r in cutr]) if cutr else 1.0
        un = [r for r in rs if r["unamb"]]
        c7 = np.mean([r["pred"] != "ok" for r in un]) if un else 0.0
        errs = [r["err_ms"] for r in unfl_truthok]
        return dict(n=len(rs), unflagged=len(unfl), c1_within50=float(c1), c2_conf_wrong=len(wrong),
                    c3_cut_flagged=float(c3), n_cut=len(cutr), c7_flag_rate_unamb=float(c7),
                    err_p50=float(np.median(errs)) if errs else None,
                    err_p95=float(np.percentile(errs, 95)) if errs else None,
                    err_max=float(np.max(errs)) if errs else None,
                    wrong_examples=[(round(r.get("s", r.get("t")), 2), r["truth"], r["err_ms"] and round(r["err_ms"])) for r in wrong[:5]])
    # C4 inserted seconds detected
    ins_total = sum(b - a for a, b in inserts)
    ins_hit = sum(max(0, min(b, gb) - max(a, ga)) for a, b in inserts for ga, gb in tm.gaps)
    c4 = ins_hit / ins_total if ins_total else None
    # C5 speed ratio
    c5 = None
    for p in truth:
        if p["ratio"] != 1.0:
            mid = 0.5 * (p["old0"] + p["old1"])
            seg = tm.locate(mid)
            c5 = abs(seg[0].ratio - p["ratio"]) / p["ratio"] * 100 if seg else 999.0
    return dict(case=name, runtime_s=round(runtime, 1), cues=crit(rows), points=crit(prow),
                c4_insert_detected=c4, c5_ratio_err_pct=c5,
                segments=[dict(new0=round(s.new0, 3), new1=round(s.new1, 3), old0=round(s.old0, 3),
                               old1=round(s.old1, 3), ratio=round(s.ratio, 5), mode=s.mode,
                               conf=round(s.conf, 2), resid_ms=round(s.resid_ms, 1), lowconf=s.lowconf)
                          for s in tm.segments],
                gaps=[(round(a, 2), round(b, 2)) for a, b in tm.gaps],
                ambiguous_old=[(round(a, 2), round(b, 2)) for a, b in tm.ambiguous_old])


def main(selected):
    OUT.mkdir(exist_ok=True)
    t0 = time.time()
    P = load(P_WAV)
    cues_P = read_cues(QXW)
    ins_src = P[int(400 * SR):int(420 * SR)][::-1].copy()   # reversed audio = "new material"
    print(f"loaded P {len(P)/SR:.1f}s, {len(cues_P)} cues, {time.time()-t0:.1f}s")
    results = []
    for name, (old_spec, new_spec) in CASES.items():
        if selected and name not in selected:
            continue
        old, new, old_pieces, truth, inserts, repeated = build(P, old_spec, new_spec, ins_src)
        cues = old_cues(cues_P, old_pieces)
        t1 = time.time()
        tm = engine.align(old, new)
        r = score(name, tm, len(old) / SR, truth, inserts, repeated, cues, time.time() - t1)
        results.append(r)
        c, p = r["cues"], r["points"]
        print(f"{name:18s} {r['runtime_s']:5.1f}s | cues c1={c['c1_within50']:.3f} c2={c['c2_conf_wrong']} "
              f"c3={c['c3_cut_flagged']:.2f}({c['n_cut']}) c7={c['c7_flag_rate_unamb']:.3f} "
              f"p95={c['err_p95']} | pts c1={p['c1_within50']:.3f} c2={p['c2_conf_wrong']} "
              f"c7={p['c7_flag_rate_unamb']:.3f} | c4={r['c4_insert_detected']} c5={r['c5_ratio_err_pct']}")
        if c["c2_conf_wrong"] or p["c2_conf_wrong"]:
            print("   wrong:", c["wrong_examples"], p["wrong_examples"])
    for rname, (po, pn) in REAL_PAIRS.items():
        if selected and rname not in selected and "real" not in selected:
            continue
        t1 = time.time()
        y_o, y_n = load(po), load(pn)
        tm = engine.align(y_o, y_n)
        rt = time.time() - t1
        cov = sum(s.new1 - s.new0 for s in tm.segments) / tm.new_len
        print(f"{rname}: {rt:.1f}s (incl. load), coverage of new {cov:.3f}")
        for s in sorted(tm.segments, key=lambda s: s.new0):
            print(f"   new {s.new0:7.2f}-{s.new1:7.2f}  <- old {s.old0:7.2f}-{s.old1:7.2f}  "
                  f"r={s.ratio:.4f} conf={s.conf:.2f} resid={s.resid_ms:.1f}ms{' LOW' if s.lowconf else ''}")
        print("   gaps(new):", [(round(a, 1), round(b, 1)) for a, b in tm.gaps])
        print("   ambiguous(old):", [(round(a, 1), round(b, 1)) for a, b in tm.ambiguous_old])
        results.append(dict(case=rname, runtime_s=round(rt, 1), coverage_new=cov,
                            segments=[dict(new0=s.new0, new1=s.new1, old0=s.old0, old1=s.old1, ratio=s.ratio,
                                           conf=s.conf, lowconf=s.lowconf) for s in tm.segments],
                            gaps=tm.gaps, ambiguous_old=tm.ambiguous_old))
    (OUT / "results.json").write_text(json.dumps(results, indent=1, default=float))
    print(f"total {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1:])
