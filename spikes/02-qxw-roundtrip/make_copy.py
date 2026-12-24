"""THROWAWAY SPIKE 2: write an edited COPY of Legends Finale.qxw exercising every
kind of edit a repair would make. The original is only read. Text-level edits
(no XML re-serialisation) so DOCTYPE, namespace and formatting are preserved.
Writes out/Legends Finale - spike2.qxw and out/expected.json.
"""
import hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "samples" / "Legends Finale.qxw"
OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)
DST = OUT / "Legends Finale - spike2.qxw"
NEW_AUDIO = "../../../samples/UTDRaftaar_PerformanceMix_2026 (mp3cut.net).wav"   # relative to DST
NEW_AUDIO_MS = 553240

raw = SRC.read_bytes()
print("original sha256", hashlib.sha256(raw).hexdigest())
t = raw.decode("utf-8")

show0 = t.index('<Function ID="0" Type="Show"')
show1 = t.index("</Function>", show0)
show = t[show0:show1]
tracks = re.findall(r'(<Track ID="(\d+)" Name="([^"]*)" isMute="(\d)"(?:/>|>(.*?)</Track>))', show, flags=re.S)
SF = re.compile(r'<ShowFunction ID="(\d+)" StartTime="(\d+)" Duration="(\d+)"([^/]*)/>')

expected, new_tracks, flagged = [], [], []
for whole, tid, name, mute, body in tracks:
    items = SF.findall(body or "")
    out = []
    for n, (fid, st, du, rest) in enumerate(items):
        st, du = int(st), int(du)
        if name == "Track 1" and fid == "1":                    # audio item -> new mix length
            du = NEW_AUDIO_MS
        elif name == "Track 2" and st >= 100000:                 # shift (music moved)
            st += 1234
        elif name == "Track 3" and n < 10:                       # scale (sped up 5%)
            anchor = 200000
            st = round(anchor + (st - anchor) / 1.05) if st >= anchor else st
            du = round(du / 1.05)
        elif name == "Track 4" and n < 3:                        # removed -> flagged track
            flagged.append((fid, st, du, rest))
            continue
        out.append((fid, st, du, rest))
    inner = "".join(f'\n    <ShowFunction ID="{f}" StartTime="{s}" Duration="{d}"{r}/>' for f, s, d, r in out)
    new_tracks.append(f'<Track ID="{tid}" Name="{name}" isMute="{mute}">{inner}\n   </Track>' if out
                      else f'<Track ID="{tid}" Name="{name}" isMute="{mute}"/>')
    expected += [dict(track=name, fid=f, start=s, dur=d) for f, s, d, _ in out]
# flagged track: muted, includes one deliberate overlap
fl = flagged + [(flagged[0][0], flagged[0][1] + 10, flagged[0][2], flagged[0][3])]
inner = "".join(f'\n    <ShowFunction ID="{f}" StartTime="{s}" Duration="{d}"{r}/>' for f, s, d, r in fl)
max_tid = max(int(x[1]) for x in tracks)
new_tracks.append(f'<Track ID="{max_tid + 1}" Name="FLAGGED - AudioSequencer" isMute="1">{inner}\n   </Track>')
expected += [dict(track="FLAGGED - AudioSequencer", fid=f, start=s, dur=d) for f, s, d, _ in fl]

first = show.index("<Track ")
last_end = max(show.rfind("</Track>") + len("</Track>"), show.rfind("/>", 0, show.rfind("</Track>") + 1))
tail_idx = show.rfind("</Track>") + len("</Track>")
new_show = show[:first] + "\n   ".join(new_tracks) + show[tail_idx:]
t = t[:show0] + new_show + t[show1:]

# audio function -> new source
t = re.sub(r'(<Function ID="1" Type="Audio" Name=")[^"]*(">\s*<Speed FadeIn="0" FadeOut="0" Duration=")\d+(")',
           lambda m: m.group(1) + "UTDRaftaar_PerformanceMix_2026 (mp3cut.net).wav" + m.group(2) + str(NEW_AUDIO_MS) + m.group(3), t)
t = re.sub(r'(<Function ID="1" Type="Audio".*?<Source>)[^<]*(</Source>)', lambda m: m.group(1) + NEW_AUDIO + m.group(2), t, flags=re.S)

DST.write_text(t, encoding="utf-8")
json.dump(dict(items=sorted(expected, key=lambda e: (e["track"], e["start"], e["fid"])),
               n_functions=len(re.findall(r"<Function ID=", t)),
               n_steps=len(re.findall(r"<Step ", t)),
               original_sha256=hashlib.sha256(raw).hexdigest()),
          open(OUT / "expected.json", "w"), indent=1)
print("wrote", DST, "items", len(expected), "tracks", len(new_tracks), "flagged", len(fl))
