"""THROWAWAY SPIKE 3: end-to-end repair of a real show.

old mix + new mix + .qxw  ->  repaired COPY of the .qxw + flagged-cue report.
Uses spike 1's engine (format-agnostic) and spike 2's text-level writer approach.
The original .qxw and audio are only read.

usage: ../01-matching/.venv/bin/python repair.py OLD_AUDIO NEW_AUDIO SHOW.qxw
"""
import csv
import hashlib
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "01-matching"))
import numpy as np  # noqa: E402
import engine  # noqa: E402
import run as spike1  # noqa: E402  (loader only)

OUT = HERE / "out"
SF = re.compile(r'<ShowFunction ID="(\d+)" StartTime="(\d+)" Duration="(\d+)"([^/]*)/>')
TRACK = re.compile(r'<Track ID="(\d+)" Name="([^"]*)" isMute="(\d)"(?:/>|>(.*?)</Track>)', re.S)
REASON = {
    "cut": "music cut: this cue's audio is not in the new mix",
    "crosses": "cue crosses an edit point in the new mix",
    "ambiguous": "repeated music at an edit point: source unclear",
    "near_edit": "cue starts/ends within 100 ms of an edit point",
    "low_conf": "weak or very short match",
    "dup": "this music appears more than once in the new mix",
}


def agreement(eo, en, t_old, t_new, win=2.0, tol=0.015):
    """best onset-envelope correlation within +-tol around a cue (window centred on it)."""
    lags = np.arange(-tol, tol + 1e-9, engine.TF / 2)
    vals = [_corr(eo, en, t_old - win / 2, t_new - win / 2 + l, win) for l in lags]
    vals = [v for v in vals if v is not None]
    return max(vals) if vals else None


def _corr(eo, en, t_old, t_new, win):
    tf = engine.TF
    n = int(win / tf)
    a0, b0 = int(t_old / tf), int(t_new / tf)
    if a0 < 0 or b0 < 0 or a0 + n > len(eo) or b0 + n > len(en):
        n = min(len(eo) - max(a0, 0), len(en) - max(b0, 0), n)
        if n < 20:
            return None
    a, b = eo[a0:a0 + n] - eo[a0:a0 + n].mean(), en[b0:b0 + n] - en[b0:b0 + n].mean()
    d = np.linalg.norm(a) * np.linalg.norm(b)
    return float(a @ b / d) if d > 1e-9 else None


def main(old_audio, new_audio, show_path):
    OUT.mkdir(exist_ok=True)
    show_path, new_audio = Path(show_path), Path(new_audio)
    raw = show_path.read_bytes()
    sha_before = hashlib.sha256(raw).hexdigest()
    text = raw.decode("utf-8")

    t0 = time.time()
    y_old, y_new = spike1.load(old_audio), spike1.load(new_audio)
    tm = engine.align(y_old, y_new)
    eo, en = engine._env(y_old), engine._env(y_new)
    t_align = time.time() - t0

    names = dict(re.findall(r'<Function ID="(\d+)" Type="\w+" Name="([^"]*)"', text))
    audio_ids = set(re.findall(r'<Function ID="(\d+)" Type="Audio"', text))
    m = re.search(r'<Function ID="(\d+)" Type="Show" Name="([^"]*)">', text)
    s0 = m.start()
    s1 = text.index("</Function>", s0)
    show = text[s0:s1]

    # new Audio function for the new mix (old one kept untouched)
    import soundfile as sf
    new_ms = int(round(sf.info(str(new_audio)).frames * 1000 / sf.info(str(new_audio)).samplerate))
    new_fid = max(int(i) for i in re.findall(r'<Function ID="(\d+)"', text)) + 1
    out_qxw = OUT / f"{show_path.stem} - repaired.qxw"
    rel = os.path.relpath(new_audio.resolve(), out_qxw.parent.resolve())

    rows, kept_tracks, flagged, cut = [], [], [], []
    tracks = list(TRACK.finditer(show))
    for tr in tracks:
        tid, tname, mute, body = tr.groups()
        items = SF.findall(body or "")
        out = []
        for fid, st, du, rest in items:
            st_s, du_s = int(st) / 1000, int(du) / 1000
            if fid in audio_ids:
                out.append((str(new_fid), 0, new_ms, rest))
                rows.append(dict(track=tname, function=names.get(fid, fid), old_start=st_s, old_dur=du_s,
                                 status="audio", new_start=0.0, new_dur=new_ms / 1000, reason="replaced with new mix", agree=""))
                continue
            ns, nd, status = tm.map_cue(st_s, du_s)
            if status == "cut":
                # just before a matched section? propose, flag as near an edit
                e = engine.EDGE_MARGIN_S * 1.5
                ns2, nd2, st2 = tm.map_cue(st_s + e, max(du_s - e, 0.01))
                if ns2 is not None:
                    seg = tm.locate(st_s + e)[0]
                    ns, nd, status = ns2 - e / seg.ratio, nd2 + e / seg.ratio, "near_edit"
            ag = agreement(eo, en, st_s, ns) if ns is not None else None
            row = dict(track=tname, function=names.get(fid, fid), old_start=st_s, old_dur=du_s, status=status,
                       new_start=None if ns is None else round(ns, 3), new_dur=None if nd is None else round(nd, 3),
                       reason=REASON.get(status, ""), agree="" if ag is None else round(ag, 3))
            rows.append(row)
            if status == "ok":
                out.append((fid, int(round(ns * 1000)), max(1, int(round(nd * 1000))), rest))
            elif status == "cut":
                cut.append((fid, int(st), int(du), rest))
            else:
                flagged.append((fid, int(round(ns * 1000)), max(1, int(round(nd * 1000))), rest))
        out.sort(key=lambda x: x[1])
        kept_tracks.append((tid, tname, mute, out))

    def track_xml(tid, name, mute, items):
        if not items:
            return f'<Track ID="{tid}" Name="{name}" isMute="{mute}"/>'
        inner = "".join(f'\n    <ShowFunction ID="{f}" StartTime="{s}" Duration="{d}"{r}/>' for f, s, d, r in items)
        return f'<Track ID="{tid}" Name="{name}" isMute="{mute}">{inner}\n   </Track>'

    max_tid = max(int(t[0]) for t in kept_tracks)
    xml_tracks = [track_xml(*t) for t in kept_tracks]
    xml_tracks.append(track_xml(max_tid + 1, "FLAGGED - review (proposed new times)", "1", sorted(flagged, key=lambda x: x[1])))
    xml_tracks.append(track_xml(max_tid + 2, "CUT - music removed (original times)", "1", sorted(cut, key=lambda x: x[1])))
    first, last = tracks[0].start(), tracks[-1].end()
    new_show = show[:first] + "\n   ".join(xml_tracks) + show[last:]
    out_text = text[:s0] + new_show + text[s1:]
    # insert the new Audio function right after the Show function
    end_show = out_text.index("</Function>", s0) + len("</Function>")
    audio_fn = (f'\n  <Function ID="{new_fid}" Type="Audio" Name="{new_audio.name}">'
                f'\n   <Speed FadeIn="0" FadeOut="0" Duration="{new_ms}"/>'
                f'\n   <RunOrder>SingleShot</RunOrder>'
                f'\n   <Source>{rel}</Source>'
                f'\n  </Function>')
    out_text = out_text[:end_show] + audio_fn + out_text[end_show:]
    out_qxw.write_text(out_text, encoding="utf-8")

    # report
    with open(OUT / "cues.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["old_start"]))
    cues = [r for r in rows if r["status"] != "audio"]
    counts = {}
    for r in cues:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    ok_ag = [r["agree"] for r in cues if r["status"] == "ok" and r["agree"] != ""]
    lines = [f"# Repair report: {show_path.name}", "",
             f"- Old mix: `{Path(old_audio).name}` ({tm.old_len:.1f} s); new mix: `{new_audio.name}` ({tm.new_len:.1f} s)",
             f"- Output: `{out_qxw.name}` (original unchanged: sha256 checked after writing)",
             f"- Alignment took {t_align:.1f} s",
             f"- Cues: {len(cues)} total, " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())),
             f"- Audio agreement at moved cues (onset correlation, 2 s window): median {np.median(ok_ag):.2f}, "
             f"min {min(ok_ag):.2f}, cues below 0.5: {sum(a < 0.5 for a in ok_ag)}" if ok_ag else "",
             "", "## Music map (new mix ← old mix)", "", "| new (s) | old (s) | speed | note |", "|---|---|---|---|"]
    for s in sorted(tm.segments, key=lambda s: s.new0):
        lines.append(f"| {s.new0:.2f}–{s.new1:.2f} | {s.old0:.2f}–{s.old1:.2f} | {s.ratio:.4f} | {'low confidence' if s.lowconf else ''} |")
    lines += ["", "## New music in the new mix (left as gaps)", ""]
    lines += [f"- {a:.1f}–{b:.1f} s ({b - a:.1f} s)" for a, b in tm.gaps] or ["- none"]
    lines += ["", "## Flagged cues", "", "| track | function | old start | dur | status | proposed new start | reason |",
              "|---|---|---|---|---|---|---|"]
    for r in sorted(cues, key=lambda r: r["old_start"]):
        if r["status"] != "ok":
            ns = "—" if r["new_start"] is None else f"{r['new_start']:.3f}"
            lines.append(f"| {r['track']} | {r['function']} | {r['old_start']:.3f} | {r['old_dur']:.3f} | {r['status']} | {ns} | {r['reason']} |")
    (OUT / "report.md").write_text("\n".join(lines) + "\n")
    assert hashlib.sha256(show_path.read_bytes()).hexdigest() == sha_before, "original changed!"
    print("\n".join(lines[:8]))
    print("wrote", out_qxw, OUT / "report.md", OUT / "cues.csv")


if __name__ == "__main__":
    main(*sys.argv[1:4])
