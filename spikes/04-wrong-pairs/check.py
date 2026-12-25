"""Spike 4: how much of the Old Mix does the spike-1 engine 'find' in an unrelated New Mix?
Throwaway. Measures coverage only; informs the low-match warning threshold (D-044)."""
import sys, time, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "01-matching"))
import engine
from run import load

D = Path.home() / "Downloads"
S = Path(__file__).parent.parent.parent / "samples"
PERF = S / "UTDRaftaar_PerformanceMix_2026 (mp3cut.net).wav"
JHAL = S / "Raftaar Jhalak Backdrop.wav"
PAIRS = [
    ("control: Jhalak -> Perf (real heavy re-edit)", JHAL, PERF),
    ("control: Perf 632s -> Perf mp3cut 553s (real trim)", D / "UTDRaftaar_PerformanceMix_2026.mp3", PERF),
    ("wrong: Perf -> Oh Wonder", PERF, D / "Oh Wonder - Lose It (Jerry Folk Remix) (With Lyrics).mp3"),
    ("wrong: Perf -> Migos Stir Fry", PERF, D / "Ural_Sound_Migos_-_Stir_Fry_(mp3.pm).mp3"),
    ("wrong: Perf -> Flight's Booked", PERF, D / "Flight's Booked.mp3"),
    ("wrong: Jhalak -> LONGS4U", JHAL, D / "LONGS4U.mp3"),
    ("wrong: Oh Wonder -> Perf", D / "Oh Wonder - Lose It (Jerry Folk Remix) (With Lyrics).mp3", PERF),
    ("wrong: Migos -> Jhalak", D / "Ural_Sound_Migos_-_Stir_Fry_(mp3.pm).mp3", JHAL),
]

def union(r):
    tot, end = 0.0, -1e9
    for a, b in sorted(r):
        if b > end:
            tot += b - max(a, end); end = b
    return tot

res = []
for name, o, n in PAIRS:
    t = time.time()
    tm = engine.align(load(o), load(n))
    segs = tm.segments
    old_cov = union([(min(s.old0, s.old1), max(s.old0, s.old1)) for s in segs]) / tm.old_len
    new_cov = union([(s.new0, s.new1) for s in segs]) / tm.new_len
    hi = [s for s in segs if not s.lowconf]
    old_cov_hi = union([(min(s.old0, s.old1), max(s.old0, s.old1)) for s in hi]) / tm.old_len
    r = dict(pair=name, old_len=round(tm.old_len, 1), new_len=round(tm.new_len, 1),
             old_found=round(100 * old_cov, 1), old_found_confident=round(100 * old_cov_hi, 1),
             new_matched=round(100 * new_cov, 1), segments=len(segs),
             longest_seg_s=round(max([s.new1 - s.new0 for s in segs], default=0), 1),
             secs=round(time.time() - t, 1))
    print(json.dumps(r), flush=True); res.append(r)
(Path(__file__).parent / "out").mkdir(exist_ok=True)
(Path(__file__).parent / "out" / "results.json").write_text(json.dumps(res, indent=1))
