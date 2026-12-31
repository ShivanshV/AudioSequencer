"""Mockup helper (reference only, never imported by src/): sample data and the timeline SVG."""

def mss(s):
    s = max(0, s)
    return f"{int(s // 60)}:{int(round(s % 60)):02d}" if round(s % 60) < 60 else f"{int(s // 60) + 1}:00"

# FFNight, from samples/FFNight (repaired) - report.html. Old Mix length is approximate (not in the Report).
FFNIGHT = dict(
    show="RaftaarV8", file="FFNight (repaired).qxw", when="30 Dec 2026, 22:41",
    old_len=545.0, new_len=553.237, start=0.0,
    segs=[(13.268, 60.811, 13.195, 60.738, False, None), (196.465, 248.570, 64.464, 116.570, False, None),
          (311.268, 366.079, 130.734, 185.545, False, None), (368.937, 379.976, 185.545, 196.586, False, None),
          (74.904, 117.837, 208.718, 251.652, False, None), (460.885, 539.406, 474.715, 553.237, False, None)],
    gaps=[(0, 13.195), (60.738, 64.464), (116.570, 130.734), (196.586, 208.718), (251.652, 474.715)],
    flagged=[("New Scene 70", "Track 2", 13.195, "It crosses an edit in the music, so it was trimmed at the edit."),
             ("New Chaser 12", "Track 2", 64.464, "It crosses an edit in the music, so it was trimmed at the edit."),
             ("New Chaser 15", "Track 3", 64.464, "It crosses an edit in the music, so it was trimmed at the edit."),
             ("South Start", "Track 4", 185.629, "It starts or ends near an edit in the music."),
             ("Contemp trans", "Track 3", 195.686, "It crosses an edit in the music, so it was trimmed at the edit. Its music is repeated in the Old Mix, so it could belong to either copy: check which one."),
             ("Ender Fade In", "Track 2", 474.715, "It crosses an edit in the music, so it was trimmed at the edit.")],
    moved=50, cut=29, total=85, coverage=53,
)


def busy():
    """Synthetic (labelled): a dance-medley re-edit, 32 short segments, repeats, speed changes, a late Audio Cue."""
    import random
    r = random.Random(7)
    old_len, segs, t_new, start = 412.0, [], 6.0, 12.0
    pool = [i * 12.5 for i in range(32)]
    order = list(range(32)); r.shuffle(order); order = sorted(order[:26])
    r.shuffle(order[8:18])
    order[20:20] = [order[3], order[4], order[12]]  # repeats
    gaps = [(0, 6.0)]
    for k, i in enumerate(order[:32]):
        o0 = pool[i]; ln = r.choice([5.5, 7.0, 8.5, 10.0, 12.5])
        sp = None if r.random() > .18 else r.choice([0.96, 1.04, 1.06])
        nl = ln / (sp or 1)
        segs.append((o0, o0 + ln, t_new, t_new + nl, r.random() < .12, sp))
        t_new += nl
        if r.random() < .16:
            g = r.choice([4.0, 9.0, 16.0]); gaps.append((t_new, t_new + g)); t_new += g
    flagged = [(f"Cue {n}", f"Track {1 + n % 4}", segs[n][2] + .3, "It crosses an edit in the music, so it was trimmed at the edit.")
               for n in (2, 7, 9, 15, 21, 22, 27)]
    return dict(show="Medley Finale (synthetic)", file="Medley (repaired 2).qxw", when="30 Dec 2026, 23:05",
                old_len=old_len, new_len=t_new, start=start, segs=segs, gaps=gaps, flagged=flagged,
                moved=118, cut=41, total=166, coverage=71)


def timeline(d, th, w=600, compact=False):
    """Two strips joined by bands. th: band palette, colours and mark style ('tape'|'box'|'pill')."""
    pad, sh = 8, 16
    tk = 22 if th["mark"] == "box" else 8
    top = 18 + tk
    gap = 118 if not compact else 96
    y0, y1 = top, top + sh + gap
    h = y1 + sh + 18 + tk
    ox = lambda s: pad + (w - 2 * pad) * s / d["old_len"]
    nx = lambda s: pad + (w - 2 * pad) * s / d["new_len"]
    st = d["start"]
    o = [f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif" style="display:block">',
         f'<defs><pattern id="hx{id(th)}" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
         f'<rect width="5" height="5" fill="{th["strip"]}"/><line x1="0" y1="0" x2="0" y2="5" stroke="{th["hatch"]}" stroke-width="2"/></pattern></defs>']
    lab = th["muted"]
    o.append(f'<text x="{pad}" y="{y0 - tk}" font-size="10.5" fill="{lab}" font-weight="600">Old Mix</text>')
    o.append(f'<text x="{pad}" y="{y1 + sh + 14 + tk}" font-size="10.5" fill="{lab}" font-weight="600">New Mix · Show time</text>')
    o.append(f'<rect x="{pad}" y="{y0}" width="{w - 2 * pad}" height="{sh}" fill="{th["removed"]}" rx="{th["r"]}"/>')
    o.append(f'<rect x="{pad}" y="{y1}" width="{w - 2 * pad}" height="{sh}" fill="{th["strip"]}" rx="{th["r"]}"/>')
    for a, b in d["gaps"]:
        o.append(f'<rect x="{nx(a):.1f}" y="{y1}" width="{max(1, nx(b) - nx(a)):.1f}" height="{sh}" fill="url(#hx{id(th)})"><title>Gap {mss(a + st)} to {mss(b + st)}</title></rect>')
    pal = th["bands"]
    for i, (a, b, c, e, unsure, sp) in enumerate(d["segs"]):
        col = pal[i % len(pal)]
        dash = ' stroke-dasharray="3 2"' if unsure else ""
        op = th["band_op"] * (0.55 if unsure else 1)
        o.append(f'<path d="M{ox(a):.1f},{y0 + sh} L{ox(b):.1f},{y0 + sh} L{nx(e):.1f},{y1} L{nx(c):.1f},{y1} Z" fill="{col}" fill-opacity="{op}" stroke="{col}" stroke-opacity=".7" stroke-width=".6"{dash}>'
                 f'<title>{i + 1}: old {mss(a)}–{mss(b)} → new {mss(c + st)}–{mss(e + st)}</title></path>')
        for (p, q, y) in ((ox(a), ox(b), y0), (nx(c), nx(e), y1)):
            o.append(f'<rect x="{p:.1f}" y="{y}" width="{max(1.5, q - p):.1f}" height="{sh}" fill="{col}" fill-opacity="{th["seg_op"]}"/>')
            if q - p > (14 if th["mark"] != "box" else 12) or not compact:
                o.append(mark(th, i + 1, (p + q) / 2, y, sh, col, top_strip=(y == y0)))
        if sp:
            o.append(f'<text x="{(nx(c) + nx(e)) / 2:.1f}" y="{(y0 + y1 + sh) / 2 + 4:.1f}" font-size="9.5" text-anchor="middle" fill="{th["text"]}" font-weight="600">{abs(round((sp - 1) * 100))}% {"faster" if sp > 1 else "slower"}</text>')
    for name, trk, t, why in d["flagged"]:
        x = nx(t)
        o.append(f'<g><title>{name}, {trk}: {mss(t + st)}</title><path d="M{x:.1f},{y1 + sh + 1} l-4,7 h8 z" fill="{th["flag"]}"/><line x1="{x:.1f}" x2="{x:.1f}" y1="{y1}" y2="{y1 + sh}" stroke="{th["flag"]}" stroke-width="1.5"/></g>')
    step = 60 if d["new_len"] > 300 else 30
    for k in range(0, int(d["new_len"]) + 1, step):
        if 0 < nx(k) < 120: continue
        o.append(f'<text x="{nx(k):.1f}" y="{y1 + sh + 14 + tk}" font-size="9.5" fill="{lab}" text-anchor="middle" style="font-variant-numeric:tabular-nums">{mss(k + st) if k else ""}</text>')
    for k in range(step, int(d["old_len"]) + 1, step):
        if ox(k) < 70: continue
        o.append(f'<text x="{ox(k):.1f}" y="{y0 - tk}" font-size="9.5" fill="{lab}" text-anchor="middle" style="font-variant-numeric:tabular-nums">{mss(k)}</text>')
    o.append("</svg>")
    return "".join(o)


def mark(th, n, cx, y, sh, col, top_strip):
    if th["mark"] == "tape":  # square-cut tape strip sitting across the strip edge, number in bold
        yy = y - 7 if top_strip else y + sh - 4
        return (f'<rect x="{cx - 9:.1f}" y="{yy}" width="18" height="11" fill="{col}"/>'
                f'<text x="{cx:.1f}" y="{yy + 8.6}" font-size="9" font-weight="800" text-anchor="middle" fill="{th["on_band"]}">{n}</text>')
    if th["mark"] == "box":  # rehearsal mark: outlined square above the old strip / below the new strip
        yy = y - 15 if top_strip else y + sh + 3
        return (f'<rect x="{cx - 6.5:.1f}" y="{yy}" width="13" height="12" fill="{th["bg"]}" stroke="{th["text"]}" stroke-width="1.1"/>'
                f'<text x="{cx:.1f}" y="{yy + 9.2}" font-size="9" font-weight="700" text-anchor="middle" fill="{th["text"]}">{n}</text>')
    return (f'<circle cx="{cx:.1f}" cy="{y + sh / 2}" r="6.5" fill="{th["bg"]}" fill-opacity=".9"/>'
            f'<text x="{cx:.1f}" y="{y + sh / 2 + 3.2}" font-size="8.5" font-weight="700" text-anchor="middle" fill="{th["text"]}">{n}</text>')
