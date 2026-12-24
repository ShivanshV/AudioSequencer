"""THROWAWAY SPIKE 2 check: compare a file re-saved by QLC+ against expected.json."""
import hashlib, json, re, sys
from pathlib import Path
OUT = Path(__file__).parent / "out"
ROOT = Path(__file__).resolve().parents[2]
exp = json.load(open(OUT / "expected.json"))
t = Path(sys.argv[1]).read_text(encoding="utf-8")
show = t[t.index('<Function ID="0" Type="Show"'):]
show = show[:show.index("</Function>")]
got = []
for name, body in re.findall(r'<Track ID="\d+" Name="([^"]*)" isMute="\d"(?:/>()|>(.*?)</Track>)', show, flags=re.S) and \
        [(m[0], m[2]) for m in re.findall(r'<Track ID="\d+" Name="([^"]*)" isMute="\d"(?:/>()|>(.*?)</Track>)', show, flags=re.S)]:
    for fid, s, d in re.findall(r'<ShowFunction ID="(\d+)" StartTime="(\d+)" Duration="(\d+)"', body or ""):
        got.append(dict(track=name, fid=fid, start=int(s), dur=int(d)))
key = lambda e: (e["track"], e["start"], e["fid"], e["dur"])
E, G = sorted(map(key, exp["items"])), sorted(map(key, got))
print("P2 items expected", len(E), "got", len(G), "missing", [e for e in E if e not in G][:10], "extra", [g for g in G if g not in E][:10])
print("P3 functions", exp["n_functions"], "->", len(re.findall(r"<Function ID=", t)), "| chaser steps", exp["n_steps"], "->", len(re.findall(r"<Step ", t)))
print("audio source:", re.findall(r'<Function ID="1" Type="Audio".*?<Source>([^<]*)</Source>', t, flags=re.S))
print("P5 original unchanged:", hashlib.sha256((ROOT / "samples" / "Legends Finale.qxw").read_bytes()).hexdigest() == exp["original_sha256"])
