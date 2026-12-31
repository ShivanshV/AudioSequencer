"""Full M5 mockups in the chosen "Stage tape" direction (D-084). Reference only; never copied into src/.

python3 design/mockups/stage_tape.py  -> design/mockups/out/{report-ffnight,report-busy,window,icon}.html + icon.svg

The token values below are the candidates recorded in docs/DECISIONS.md once checked.
"""
import sys
from html import escape as e
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from timeline import FFNIGHT, busy, mss  # noqa: E402

OUT = Path(__file__).parent / "out"
FONT = '-apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif'

# ---- tokens ------------------------------------------------------------------
# Tape palette (bands) never reuses accent, outcome, warning or error hues (D-080).
TOKENS = {
    "light": dict(
        floor="#E9E8E4", surface="#F4F3EF", raised="#FFFFFF", text="#1A1B1D", muted="#55585D", line="#D0CEC7",
        accent="#C7E36B", accent_line="#7E9B26", accent_text="#3F5710", on_accent="#1A1B1D", accent_tint="#DDEDA6",
        moved="#2A7350", cut="#686B70", flag="#965800", flag_mark="#E0920F", flag_tint="#F6E3C0",
        warn="#7A5C00", warn_bg="#F1E5BF", error="#A3392A", error_bg="#F2D9D2",
        strip="#DCDAD4", removed="#C8C6BF", hatch="#B3B0A8", on_tape="#FFFFFF",
        tape=["#3D7FD0", "#8166CF", "#C0549F", "#2A97A6", "#62799F", "#93709F"], band_op=.30),
    "dark": dict(
        floor="#17181A", surface="#1F2023", raised="#292A2E", text="#ECEAE4", muted="#A0A1A5", line="#36383C",
        accent="#C7E36B", accent_line="#C7E36B", accent_text="#C7E36B", on_accent="#17181A", accent_tint="#2D3418",
        moved="#62C08F", cut="#909297", flag="#F2A93B", flag_mark="#F2A93B", flag_tint="#3A2C16",
        warn="#E9C46A", warn_bg="#332B19", error="#EE8573", error_bg="#3A211D",
        strip="#2B2C30", removed="#3A3B40", hatch="#4E5056", on_tape="#111214",
        tape=["#5B9BEA", "#9C83E8", "#D874C1", "#3DBAC6", "#8299CC", "#B48EBC"], band_op=.30),
}
SIZES = dict(r_card=4, r_tape=0, r_window=10, space=[4, 8, 12, 16, 24, 32, 48],
             type=dict(caption=11, small=12, body=13, card=14, lead=16, title=20, show=26, count=56))


def css_vars(t):
    v = {k: t[k] for k in t if isinstance(t[k], str)}
    out = ";".join(f"--{k.replace('_', '-')}:{val}" for k, val in v.items())
    return out + ";" + ";".join(f"--t{i + 1}:{c}" for i, c in enumerate(t["tape"])) + f";--band-op:{t['band_op']}"


THEMES = f":root{{{css_vars(TOKENS['light'])};color-scheme:light}}" \
         f"@media (prefers-color-scheme:dark){{:root{{{css_vars(TOKENS['dark'])};color-scheme:dark}}}}" \
         f".light{{{css_vars(TOKENS['light'])};color-scheme:light}}.dark{{{css_vars(TOKENS['dark'])};color-scheme:dark}}"

# ---- icons (one stroke family: 1.6px, round caps) ----------------------------
def ico(path, s=16, sw=1.6):
    return (f'<svg class="i" width="{s}" height="{s}" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{path}</svg>')

I_OK = ico('<path d="M3.5 8.5l3 3 6-7"/>')
I_WARN = ico('<path d="M8 2.2 14.3 13.5H1.7z"/><path d="M8 6.6v3M8 11.6v.1"/>')
I_X = ico('<circle cx="8" cy="8" r="6.2"/><path d="M5.8 5.8l4.4 4.4M10.2 5.8l-4.4 4.4"/>')
I_SHOW = ico('<path d="M4 1.8h5.5L13 5.3v8.9H4z"/><path d="M9.3 1.8v3.7H13"/><path d="M6 8.5h5M6 11h3"/>', 22, 1.4)
I_WAVE = ico('<path d="M1.8 8h1.4M4.6 5.5v5M7 3v10M9.4 5v6M11.8 6.5v3M14.2 8h0"/>', 22, 1.4)
I_CHEV = ico('<path d="M4.5 6.2 8 9.7l3.5-3.5"/>', 14)


def app_icon(size=30):
    """Icon concept: stage-floor square, Old Mix and New Mix strips, two numbered tape bands crossing."""
    return f'''<svg width="{size}" height="{size}" viewBox="0 0 64 64" aria-hidden="true">
<rect width="64" height="64" rx="14" fill="#17181A"/>
<rect x="9" y="15" width="46" height="7" fill="#3A3B40"/><rect x="9" y="42" width="46" height="7" fill="#3A3B40"/>
<path d="M12 22h14l14 20H26z" fill="#5B9BEA" fill-opacity=".7"/><path d="M36 22h14L36 42H22z" fill="#D874C1" fill-opacity=".7"/>
<rect x="12" y="15" width="14" height="7" fill="#5B9BEA"/><rect x="36" y="15" width="14" height="7" fill="#D874C1"/>
<rect x="26" y="42" width="14" height="7" fill="#5B9BEA"/><rect x="22" y="42" width="4" height="7" fill="#D874C1"/>
</svg>'''


# ---- timeline (inline SVG, coloured by CSS classes so it follows light/dark) ----
def place_marks(spans, w=17, gap=2):
    """Greedy: tape marks go on row 0 unless they would touch the previous one, then row 1."""
    last = [-1e9, -1e9]
    rows = []
    for cx in spans:
        r = 0 if cx - w / 2 >= last[0] + gap else (1 if cx - w / 2 >= last[1] + gap else 0)
        last[r] = cx + w / 2
        rows.append(r)
    return rows


def timeline(d, W=920):
    pad, sh, tw, th, tgap = 2, 18, 17, 12, 10    # strip height; tape mark size; space between tape and strip
    lane = th + 3                                 # one row of tape marks
    y_lab_o, y_tick_o = 11, 27
    y_tape_o = y_tick_o + 8
    y0 = y_tape_o + 2 * lane + tgap - 3          # Old strip
    y1 = y0 + sh + 112                            # New strip
    y_tape_n = y1 + sh + tgap
    y_flag = y_tape_n + 2 * lane + 2
    y_tick_n = y_flag + 27
    y_lab_n = y_tick_n + 16
    H = y_lab_n + 5
    ox = lambda s: pad + (W - 2 * pad) * s / d["old_len"]
    nx = lambda s: pad + (W - 2 * pad) * s / d["new_len"]
    st = d["start"]
    o = [f'<svg class="tl" viewBox="0 0 {W} {H}" role="img" aria-labelledby="tl-t">'
         f'<title id="tl-t">Where the old music went: Old Mix above, New Mix below, one numbered band per matched section.</title>'
         '<defs><pattern id="hx" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
         '<rect width="6" height="6" class="f-strip"/><line x1="0" y1="0" x2="0" y2="6" class="s-hatch" stroke-width="2.2"/></pattern></defs>']
    # ticks
    step = 60 if d["new_len"] > 300 else 30
    o.append(f'<text x="{pad}" y="{y_lab_o}" class="lab">Old Mix</text>')
    for k in range(0, int(d["old_len"]) + 1, step):
        if True:
            o.append(f'<text x="{ox(k):.1f}" y="{y_tick_o}" class="tick" text-anchor="middle">{mss(k)}</text>')
    o.append(f'<text x="{pad}" y="{y_lab_n}" class="lab">New Mix · Show time</text>')
    if st % step:  # the New Mix starts mid-minute in Show time: label where it starts
        o.append(f'<text x="{pad}" y="{y_tick_n}" class="tick">{mss(st)}</text>')
    for k in range(0, int(d["new_len"] + st) + 1, step):  # whole minutes of Show time
        if st % step and nx(k - st) < 40: continue
        if 0 <= k - st <= d["new_len"]:
            o.append(f'<text x="{nx(k - st):.1f}" y="{y_tick_n}" class="tick" text-anchor="middle">{mss(k)}</text>')
    # strips: Old ground is "removed" grey; New ground is plain, Gaps hatched
    o.append(f'<rect x="{pad}" y="{y0}" width="{W - 2 * pad}" height="{sh}" class="f-removed"><title>Grey: old music that is not in the New Mix</title></rect>')
    o.append(f'<rect x="{pad}" y="{y1}" width="{W - 2 * pad}" height="{sh}" class="f-strip"/>')
    for a0, nm in d.get("audio_cues", [])[1:]:  # where a later Audio Cue starts in the Old Mix
        o.append(f'<line x1="{ox(a0):.1f}" x2="{ox(a0):.1f}" y1="{y_lab_o - 9}" y2="{y0 + sh}" class="acue"><title>Audio Cue {e(nm)} starts at {mss(a0)}</title></line>'
                 f'<text x="{ox(a0) + 4:.1f}" y="{y_lab_o}" class="acl">{e(nm)} from {mss(a0)}</text>')
    for a, b in d["gaps"]:
        o.append(f'<rect x="{nx(a):.1f}" y="{y1}" width="{max(1, nx(b) - nx(a)):.1f}" height="{sh}" fill="url(#hx)">'
                 f'<title>Gap: {mss(a + st)} to {mss(b + st)}, no Cues yet</title></rect>')
    segs = d["segs"]
    bands, strips, labels, placed = [], [], [], []
    for i, (a, b, c, f, unsure, sp) in enumerate(segs):
        k = i % 6 + 1
        tip = f'{i + 1}: old {mss(a)} to {mss(b)}, now {mss(c + st)} to {mss(f + st)}' + \
              (f', {abs(round((sp - 1) * 100))}% {"faster" if sp > 1 else "slower"}' if sp else "") + (", unsure match" if unsure else "")
        cls = f"band t{k} n{i + 1}" + (" unsure" if unsure else "")
        bands.append(f'<path d="M{ox(a):.1f},{y0 + sh} L{ox(b):.1f},{y0 + sh} L{nx(f):.1f},{y1} L{nx(c):.1f},{y1} Z" class="{cls}"><title>{tip}</title></path>')
        for p, q, y in ((ox(a), ox(b), y0), (nx(c), nx(f), y1)):
            strips.append(f'<rect x="{p:.1f}" y="{y}" width="{max(1.5, q - p):.1f}" height="{sh}" class="seg t{k} n{i + 1}{" unsure" if unsure else ""}"><title>{tip}</title></rect>')
        if sp:
            txt = f'{abs(round((sp - 1) * 100))}% {"faster" if sp > 1 else "slower"}'
            ym, half = (y0 + sh + y1) / 2, len(txt) * 2.9 + 4
            for dy in (0, -22, 22, -44, 44):  # first height where the label touches no other label
                fr = .5 + dy / (y1 - y0 - sh)   # stay on the band: x follows the band at that height
                x = (ox(a) + ox(b)) / 2 * (1 - fr) + (nx(c) + nx(f)) / 2 * fr
                if all(abs(x - px) > half + ph or abs(ym + dy - py) > 14 for px, py, ph in placed):
                    break
            placed.append((x, ym + dy, half))
            labels.append(f'<text x="{x:.1f}" y="{ym + dy + 4:.1f}" class="speed" text-anchor="middle">{txt}</text>')
    o += bands + strips + labels
    # tape numbers on both strips, staggered into two rows only when they would touch
    for which, xs, ybase in (("o", [(ox(s[0]) + ox(s[1])) / 2 for s in segs], y_tape_o),
                             ("n", [(nx(s[2]) + nx(s[3])) / 2 for s in segs], y_tape_n)):
        order = sorted(range(len(segs)), key=lambda i: xs[i])
        rows = dict(zip(order, place_marks([xs[i] for i in order], tw)))
        for i in range(len(segs)):
            r = rows[i]
            y = (ybase + (1 - r) * lane) if which == "o" else (ybase + r * lane)
            k = i % 6 + 1
            x = min(max(xs[i], pad + tw / 2), W - pad - tw / 2)
            o.append(f'<a href="#s{i + 1}" class="tape t{k}" aria-label="Segment {i + 1}: show its times"><rect x="{x - tw / 2:.1f}" y="{y}" width="{tw}" height="{th}"/>'
                     f'<text x="{x:.1f}" y="{y + 9.2:.1f}" text-anchor="middle">{i + 1}</text></a>')
    for i, (a, b, c, f, unsure, sp) in enumerate(segs):
        g = [f'<g class="sel sel{i + 1}">']
        for p0, p1, y, ya, yb, t0, t1 in ((ox(a), ox(b), y_tick_o, y_tick_o + 4, y0, a, b),
                                          (nx(c), nx(f), y_tick_n, y1 + sh, y_tick_n - 11, c + st, f + st)):
            g.append(f'<line x1="{p0:.1f}" x2="{p0:.1f}" y1="{ya}" y2="{yb}"/><line x1="{p1:.1f}" x2="{p1:.1f}" y1="{ya}" y2="{yb}"/>'
                     f'<text x="{p0 - 4:.1f}" y="{y}" text-anchor="end">{mss(t0)}</text><text x="{p1 + 4:.1f}" y="{y}">{mss(t1)}</text>')
        o.append("".join(g) + "</g>")
    # Flagged markers: a caution tick through the New strip and a triangle in their own lane
    for j, (name, trk, t, why) in enumerate(d["flagged"]):
        x = nx(t)
        o.append(f'<a href="#f{j + 1}" class="mk" id="m{j + 1}"><title>Flagged: {e(name)}, {trk}, {mss(t + st)}</title>'
                 f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{y0 + sh}" y2="{y1}" class="guide"/>'
                 f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{y1 - 3}" y2="{y1 + sh + 3}" class="tickf"/>'
                 f'<path d="M{x:.1f},{y_flag} l-5.5,9 h11 z" class="tri"/>'
                 f'<rect x="{x - 9:.1f}" y="{y_flag - 3}" width="18" height="16" fill="transparent"/></a>')
    o.append("</svg>")
    return "".join(o)


TL_CSS = '''.tl{display:block;width:100%;height:auto;font-family:inherit;overflow:visible}
.tl .lab{font-size:11px;font-weight:650;fill:var(--muted)}.tl .tick{font-size:11px;fill:var(--muted);font-variant-numeric:tabular-nums}
.f-strip{fill:var(--strip)}.f-removed{fill:var(--removed)}.s-hatch{stroke:var(--hatch)}
''' + "".join(f".t{k}{{--c:var(--t{k})}}" for k in range(1, 7)) + '''
.band{fill:var(--c);fill-opacity:var(--band-op);stroke:var(--c);stroke-opacity:.55;stroke-width:.6}
.band.unsure{fill-opacity:calc(var(--band-op)*.5);stroke-dasharray:3 2;stroke-opacity:.9}
.seg{fill:var(--c)}.seg.unsure{fill-opacity:.55}
.tape rect{fill:var(--c)}.tape text{font-size:9.5px;font-weight:800;fill:var(--on-tape);font-variant-numeric:tabular-nums}
.acue{stroke:var(--text);stroke-width:1.5}.tl .acl{font-size:11px;font-weight:650;fill:var(--text)}
.speed{font-size:10.5px;font-weight:650;fill:var(--text);paint-order:stroke;stroke:var(--floor);stroke-width:3px}
.tape{cursor:pointer}.tape:focus-visible{outline:none}.tape:focus-visible rect,.tape:hover rect{stroke:var(--text);stroke-width:1.5}
.sel{display:none}.sel line{stroke:var(--text);stroke-width:1;stroke-dasharray:2 2}
.sel text{font-size:11.5px;font-weight:700;fill:var(--text);font-variant-numeric:tabular-nums;paint-order:stroke;stroke:var(--floor);stroke-width:4px}
body:has(.as:target) .tl .tick,body:has(.as:target) .tl .acl{opacity:.2}body:has(.as:target) .band{fill-opacity:.07;stroke-opacity:.2}
body:has(.as:target) .speed{opacity:.3}
.mk .tri{fill:var(--flag-mark)}.mk .tickf{stroke:var(--flag-mark);stroke-width:2}
.mk .guide{stroke:var(--flag-mark);stroke-width:1.5;stroke-dasharray:2 3;opacity:0;transition:opacity .15s}
.mk:hover .guide,.mk:focus-visible .guide{opacity:1}.mk:hover .tri{transform-box:fill-box;transform-origin:50% 0;transform:scale(1.35)}
.mk:focus-visible{outline:none}.mk:focus-visible .tri{stroke:var(--text);stroke-width:1.2}'''


# ---- Report ------------------------------------------------------------------
def gap_len(s):
    return f"{round(s)} s" if s < 60 else f"{int(s // 60)} min {round(s % 60):02d} s"


def headline(d):
    f, g = len(d["flagged"]), d["gaps"]
    gs = sum(b - a for a, b in g)
    gl = f"about {round(gs / 60)} min" if gs >= 60 else f"{round(gs)} s"
    s = [f'<b>{d["moved"]} of {d["total"]} Cues moved cleanly.</b>',
         f'{d["cut"]} were Cut because their music is gone.' if d["cut"] else "",
         f'Check <b class="fl">{f} Flagged Cues</b> on the Flagged Track in QLC+.' if f else "Nothing to check.",
         f'{len(g)} stretches of new music ({gl}) have no Cues yet.' if g else "No new music to program."]
    return " ".join(x for x in s if x)


def ms(s):
    return f"{int(s // 60)}:{s % 60:06.3f}"


def readout(d):
    st, out = d["start"], []
    for i, (a, b, c, f, u, sp) in enumerate(d["segs"]):
        spd = "Same speed" if not sp else f'{abs(round((sp - 1) * 100))}% {"faster" if sp > 1 else "slower"}'
        out.append(f'<div class="ro r{i + 1}"><span class="tape t{i % 6 + 1}">{i + 1}</span>'
                   f'<span><small>Old Mix</small><b>{ms(a)} to {ms(b)}</b></span><span><small>New Mix, Show time</small><b>{ms(c + st)} to {ms(f + st)}</b></span>'
                   f'<span><small>Speed</small>{spd}</span><span><small>Match</small>{"Unsure" if u else "Sure"}</span><a href="#none">Clear</a></div>')
    return "".join(out)


def report(d, rows, cut_rows, warnings):
    st = d["start"]
    warn = "".join(f'<p>{I_WARN}<span>{e(w)}</span></p>' for w in warnings)
    cards = "".join(
        f'<a class="card" id="c{j + 1}" href="#f{j + 1}"><span class="cn"><b>{e(n)}</b><span>{trk}</span></span>'
        f'<span class="ctm">{mss(t + st)}</span><span class="cw">{e(why)}</span></a>'
        for j, (n, trk, t, why) in enumerate(d["flagged"]))
    # Links target empty anchors pinned to the viewport (.anchors), so following one never scrolls the page.
    anchors = "".join(f'<i id="s{j}" class="as"></i>' for j in range(1, len(d["segs"]) + 1)) + \
        "".join(f'<i id="f{j}"></i>' for j in range(1, len(d["flagged"]) + 1)) + '<i id="none"></i>'
    hl_rules = "".join(f"body:has(#s{j}:target) .r{j}{{display:flex}}body:has(#s{j}:target) .sel{j}{{display:inline}}"
                       f"body:has(#s{j}:target) .band.n{j}{{fill-opacity:.6;stroke-opacity:1}}"
                       for j in range(1, len(d["segs"]) + 1)) + "".join(f"body:has(#c{j}:hover,#c{j}:focus-visible,#f{j}:target) #m{j} .guide{{opacity:1}}"
                       f"body:has(#f{j}:target) #m{j} .tri{{transform-box:fill-box;transform-origin:50% 0;transform:scale(1.35)}}"
                       f"body:has(#m{j}:hover,#m{j}:focus-visible,#f{j}:target) #c{j}{{border-color:var(--flag-mark);background:var(--flag-tint)}}"
                       for j in range(1, len(d["flagged"]) + 1))
    gaps = "".join(f'<li><span class="t">{mss(a + st)}</span><span class="to">to</span><span class="t">{mss(b + st)}</span>'
                   f'<span class="len">{gap_len(b - a)}</span></li>' for a, b in d["gaps"])
    mm = "".join(f'<tr><td class="n"><a href="#s{i + 1}" class="tape t{i % 6 + 1}">{i + 1}</a></td><td class="r">{ms(a)} to {ms(b)}</td><td class="r">{ms(c)} to {ms(f)}</td>'
                 f'<td>{"Same speed" if not sp else f"{abs(round((sp - 1) * 100))}% " + ("faster" if sp > 1 else "slower")}</td><td>{"Unsure" if u else "Sure"}</td></tr>'
                 for i, (a, b, c, f, u, sp) in enumerate(d["segs"]))
    ev = "".join(f'<tr><td>{e(n)}</td><td>{trk}</td><td><span class="oc {oc.lower()}">{oc}</span></td><td class="r">{old}</td><td class="r">{new or "–"}</td><td class="why">{e(why)}</td></tr>'
                 for n, trk, oc, old, new, why in rows)
    cuts = "".join(f'<tr><td>{e(n)}</td><td>{trk}</td><td class="r">{old}</td></tr>' for n, trk, old in cut_rows)
    shown = lambda k, n: f'<p class="mock">Mockup: {k} of {n} rows shown.</p>' if k < n else ""
    return f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Repair report: {e(d["show"])}</title><style>{THEMES}{REPORT_CSS}{TL_CSS}{hl_rules}</style></head><body>
<div class="anchors" aria-hidden="true">{anchors}</div><main>
<header>{app_icon(36)}<div><h1>{e(d["show"])}</h1><p>{e(d["file"])} <span aria-hidden="true">·</span> repaired {d["when"]}</p></div></header>
<figure class="map">{timeline(d)}
{readout(d)}<figcaption><span><i class="k removed"></i>Not in the New Mix</span><span><i class="k hatch"></i>Gap: no Cues yet</span><span><i class="k flag"></i>Flagged Cue</span><span><i class="k dash"></i>Unsure match</span></figcaption></figure>
<p class="hl">{headline(d)}</p>
<p class="facts">{f'Old Mix: {len(d["audio_cues"])} Audio Cues, the last from {mss(d["audio_cues"][-1][0])} <span>·</span> ' if len(d.get("audio_cues", [])) > 1 else ""}{d["coverage"]}% of the old music was found in the New Mix <span>·</span> New Mix {mss(d["new_len"])} long <span>·</span> Show times as on the QLC+ timeline</p>
{f'<div class="notice" role="note">{warn}</div>' if warnings else ""}
<section><h2>To check <span class="cnt fl">{len(d["flagged"])}</span></h2><p class="hint">Each card is a Cue on the Flagged Track. Hover or click one to find it on the picture.</p><div class="cards">{cards}</div></section>
<section><h2>To program <span class="cnt">{len(d["gaps"])}</span></h2><ul class="gaps">{gaps}</ul></section>
<details><summary>Music Map <span class="cnt">{len(d["segs"])}</span></summary><p class="basis">Times here are from the start of each music file.</p>
<table><thead><tr><th>#</th><th class="r">Old music</th><th class="r">New music</th><th>Speed</th><th>Match</th></tr></thead><tbody>{mm}</tbody></table></details>
<details><summary>Every Cue <span class="cnt">{d["total"]}</span></summary><p class="basis">Times here are Show times, as on the QLC+ timeline.</p>
<table><thead><tr><th>Cue</th><th>Track</th><th>Outcome</th><th class="r">Old time</th><th class="r">New time</th><th>Why</th></tr></thead><tbody>{ev}</tbody></table>{shown(len(rows), d["total"])}</details>
<details><summary>Cut Cues <span class="cnt">{d["cut"]}</span></summary><p class="basis">Their music is not in the New Mix. Times are their original Show times.</p>
<table><thead><tr><th>Cue</th><th>Track</th><th class="r">Original time</th></tr></thead><tbody>{cuts}</tbody></table>{shown(len(cut_rows), d["cut"])}</details>
</main></body></html>'''


REPORT_CSS = f'''*{{box-sizing:border-box;margin:0}}
html{{background:var(--floor);color:var(--text);font:13px/1.5 {FONT};-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}}
.anchors{{position:fixed;top:0;left:0;width:0;height:0;overflow:hidden}}.anchors i{{position:fixed;top:0;left:0}}
::selection{{background:var(--accent);color:var(--on-accent)}}
main{{max-width:968px;margin:0 auto;padding:36px 24px 64px}}
header{{display:flex;gap:14px;align-items:center;margin-bottom:28px}}header svg{{flex:none;border-radius:8px}}
h1{{font-size:24px;font-weight:700;letter-spacing:-.02em;line-height:1.15}}header p{{color:var(--muted);font-size:12.5px;margin-top:2px}}
.map{{margin:0 0 8px}}.ro{{display:none;flex-wrap:wrap;align-items:center;gap:6px 26px;margin-top:12px;padding:10px 14px;background:var(--surface);border:1px solid var(--line);border-radius:4px}}
.ro small{{display:block;font-size:11px;font-weight:650;color:var(--muted)}}.ro b{{font-size:14px;font-weight:650}}.ro .tape{{background:var(--c);color:var(--on-tape);font-weight:800;padding:2px 6px;font-size:12px}}
.ro a{{margin-left:auto;color:var(--muted);font-size:12.5px;text-underline-offset:3px}}figcaption{{display:flex;flex-wrap:wrap;gap:6px 18px;margin-top:10px;font-size:11.5px;color:var(--muted)}}
figcaption span{{display:inline-flex;align-items:center;gap:6px}}.k{{width:14px;height:9px;display:inline-block}}
.k.removed{{background:var(--removed)}}.k.hatch{{background:repeating-linear-gradient(-45deg,var(--hatch) 0 2px,var(--strip) 2px 5px)}}
.k.flag{{width:0;height:0;border:5px solid transparent;border-bottom:8px solid var(--flag-mark);border-top:0}}.k.dash{{border:1.3px dashed var(--muted)}}
.hl{{font-size:16px;line-height:1.55;max-width:66ch;margin:28px 0 6px;text-wrap:pretty}}.hl b{{font-weight:650}}.hl .fl{{color:var(--flag)}}
.facts{{font-size:12px;color:var(--muted)}}.facts span{{margin:0 4px}}
.notice{{margin-top:20px;background:var(--warn-bg);color:var(--text);border-radius:4px;padding:4px 14px}}
.notice p{{display:flex;gap:10px;padding:9px 0;max-width:80ch}}.notice p+p{{border-top:1px solid color-mix(in srgb,var(--warn) 25%,transparent)}}.notice .i{{flex:none;color:var(--warn);margin-top:2px}}
section{{margin-top:40px}}h2{{font-size:15px;font-weight:700;letter-spacing:-.005em;display:flex;align-items:baseline;gap:8px}}
.cnt{{font-size:13px;font-weight:650;color:var(--muted)}}.cnt.fl{{color:var(--flag)}}.hint{{color:var(--muted);font-size:12px;margin:2px 0 12px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:8px}}
.card{{display:grid;align-content:start;grid-template-columns:1fr auto;gap:2px 12px;padding:11px 14px 12px;background:var(--surface);border:1px solid var(--line);border-radius:4px;color:inherit;text-decoration:none;transition:border-color .15s,background-color .15s}}
.card:hover,.card:focus-visible{{border-color:var(--flag-mark);background:var(--flag-tint);outline:none}}
.cn b{{font-size:14px;font-weight:650}}.cn span{{color:var(--muted);font-size:12px;margin-left:8px}}
.ctm{{font-size:14px;font-weight:700;color:var(--flag);text-align:right}}.cw{{grid-column:1/-1;font-size:12.5px;color:var(--muted);line-height:1.45;text-wrap:pretty}}
.gaps{{list-style:none;padding:0;margin-top:12px;max-width:420px;border-top:1px solid var(--line)}}
.gaps li{{display:grid;grid-template-columns:3.4em 2em 3.4em 1fr;align-items:baseline;padding:7px 0;border-bottom:1px solid var(--line)}}
.gaps .t{{text-align:right;font-weight:600;font-size:14px}}.gaps .to{{text-align:center;color:var(--muted)}}.gaps .len{{text-align:right;color:var(--muted)}}
details{{margin-top:12px;border-top:1px solid var(--line)}}details:first-of-type{{margin-top:44px}}
summary{{list-style:none;cursor:pointer;display:flex;align-items:baseline;gap:8px;padding:12px 0;font-size:15px;font-weight:700}}
summary::-webkit-details-marker{{display:none}}summary::before{{content:"";width:7px;height:7px;border:solid var(--muted);border-width:0 1.6px 1.6px 0;transform:rotate(-45deg);margin-right:4px;align-self:center;transition:transform .15s}}
details[open] summary::before{{transform:rotate(45deg)}}summary:focus-visible{{outline:2px solid var(--accent-line);outline-offset:2px}}
.basis{{color:var(--muted);font-size:12px;margin-bottom:8px}}.mock{{color:var(--muted);font-size:11.5px;font-style:italic;margin:8px 0 4px}}
table{{border-collapse:collapse;width:100%;font-size:12.5px;margin-bottom:12px}}th{{text-align:left;font-weight:650;color:var(--muted);font-size:11.5px;padding:6px 10px 6px 0;border-bottom:1px solid var(--line)}}
td{{padding:5px 10px 5px 0;border-bottom:1px solid color-mix(in srgb,var(--line) 60%,transparent);vertical-align:top}}.r{{text-align:right}}td.why{{color:var(--muted)}}
td .tape{{text-decoration:none;display:inline-block;min-width:20px;text-align:center;background:var(--c);color:var(--on-tape);font-weight:800;font-size:11px;padding:0 3px}}
.oc{{font-weight:650}}.oc.moved{{color:var(--moved)}}.oc.cut{{color:var(--cut)}}.oc.flagged{{color:var(--flag)}}
@media print{{:root{{{css_vars(TOKENS["light"])};color-scheme:light}}html{{background:#fff}}main{{padding:0;max-width:none}}
details>*{{display:block}}details:not([open])>table,details:not([open])>p{{display:block!important}}summary::before{{display:none}}.hint{{display:none}}.card{{break-inside:avoid}}}}'''


# ---- app window --------------------------------------------------------------
STAGES = ["Reading the show", "Loading the music", "Matching old to new", "Placing Cues", "Saving"]


def zone(kind, state, name="", folder="", msg=""):
    icon, title, types = (I_SHOW, "Show file", "QLC+ workspace (.qxw)") if kind == "show" else (I_WAVE, "New Mix", "WAV, MP3, FLAC or OGG")
    if state == "filled":
        body = f'<span class="zt ok">{I_OK}<b>{e(name)}</b></span><span class="zf">{e(folder)}</span>'
    elif state == "valid":
        body = f'<span class="zt"><b>{title}</b></span><span class="zs">Drop to use</span>'
    elif state == "invalid":
        body = f'<span class="zt"><b>{title}</b></span><span class="zs">{e(msg)}</span>'
    else:
        body = f'<span class="zt"><b>{title}</b></span><span class="zf">{types}</span><span class="zc">Drop here or click to choose</span>'
    return f'<div class="zone {state}">{icon}{body}</div>'


def window(theme, screen, label):
    inner = ""
    if screen["kind"] in ("inputs", "running"):
        locked = screen["kind"] == "running"
        z = screen["zones"]
        pick = (f'<div class="pick{" dis" if locked or not screen.get("show") else ""}"><span>{screen.get("show") or "Choose a show file first"}</span>{I_CHEV}</div>')
        if locked:
            cur = screen["stage"]
            ticks = "".join(f'<i class="{"done" if i < cur else "now" if i == cur else ""}"></i>' for i in range(len(STAGES)))
            act = f'<div class="stage"><div class="ticks">{ticks}</div><b>{STAGES[cur]}…</b><span>Stage {cur + 1} of {len(STAGES)}</span></div>'
        else:
            ready = screen.get("ready")
            act = f'<span class="btn pri{"" if ready else " dis"}">Repair</span>' + ("" if ready else f'<span class="why">{"Add the New Mix to repair." if screen.get("show") else "Add a show file and the New Mix to repair."}</span>')
        inner = f'''<p class="lead">Fix a show's timing after its music was re-edited.</p>
<div class="zones{" locked" if locked else ""}">{zone(*z[0])}{zone(*z[1])}</div>
<label class="fl">Show</label>{pick}<div class="acts">{act}</div>'''
    else:
        d, warns = screen["d"], screen["warnings"]
        nt = "".join(f'<p>{I_WARN}<span>{e(w)}</span></p>' for w in warns)
        inner = f'''<h1>{e(d["show"])}</h1>
<p class="sub ok">{I_OK}<span>Repaired and saved as <b>{e(d["file"])}</b> next to the New Mix.</span></p>
<div class="counts"><div><span class="n mv">{d["moved"]}</span><span class="l">Moved</span></div><div><span class="n ct">{d["cut"]}</span><span class="l">Cut</span></div><div><span class="n fg">{len(d["flagged"])}</span><span class="l">Flagged</span></div></div>
{f'<div class="notice{" many" if len(warns) > 2 else ""}" tabindex="0" aria-label="Warnings">{nt}</div>' if warns else ""}
<div class="acts"><span class="btn pri">Open report</span><span class="btn">Show in Finder</span><span class="q">Repair another</span></div>
<p class="safe">Your original show file and music were not changed.</p>'''
    return f'''<figure class="{theme}"><figcaption>{label} · {theme}</figcaption><div class="win"><div class="tb"><i></i><i></i><i></i><span>AudioSequencer</span></div><div class="col">{inner}</div></div></figure>'''


WINDOW_CSS = f'''*{{box-sizing:border-box;margin:0}}body{{font:13px/1.45 {FONT};-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums;background:#8E8D89;padding:40px 48px}}
.board{{display:grid;grid-template-columns:repeat(2,640px);gap:36px 56px}}.board>figure{{background:none}}.board>h2{{grid-column:1/-1;font-size:13px;color:#1A1B1D}}
figure>figcaption{{font-size:12px;font-weight:600;color:#1A1B1D;margin:0 0 8px 2px}}
.win{{width:640px;height:560px;background:var(--floor);color:var(--text);border-radius:10px;overflow:hidden;box-shadow:0 18px 44px rgba(0,0,0,.28),0 0 0 .5px rgba(0,0,0,.3)}}
.tb{{height:28px;display:flex;align-items:center;gap:8px;padding:0 12px;font-size:12.5px;font-weight:600;color:var(--muted);position:relative;border-bottom:1px solid var(--line)}}
.tb i{{width:11px;height:11px;border-radius:50%;background:var(--line)}}.tb span{{position:absolute;inset:0;display:grid;place-items:center}}
.col{{width:480px;margin:0 auto;padding:36px 0 0}}.lead{{font-size:20px;font-weight:650;letter-spacing:-.015em;line-height:1.25;margin-bottom:22px}}
.zones{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}}.zones.locked{{opacity:.5}}
.zone{{height:172px;padding:18px;border:1.5px dashed color-mix(in srgb,var(--muted) 65%,transparent);border-radius:4px;display:flex;flex-direction:column;gap:3px;transition:all .15s;background:transparent}}
.zone .i{{color:var(--muted);margin-bottom:auto}}.zt{{display:flex;gap:6px;align-items:center;font-size:15px;min-width:0}}.zt b{{font-weight:650;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.zf{{font-size:12px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}.zc{{font-size:12px;color:var(--muted);margin-top:6px}}
.zone.filled{{border:1px solid var(--line);background:var(--surface)}}.zt.ok .i{{color:var(--moved);margin:0;flex:none}}
.zone.valid{{border:2px solid var(--accent-line);background:var(--accent-tint)}}.zone.valid .i,.zone.valid .zs{{color:var(--accent-text)}}.zs{{font-size:13px;font-weight:650;margin-top:4px}}
.zone.invalid{{border:2px solid var(--error);background:var(--error-bg)}}.zone.invalid .i,.zone.invalid .zs{{color:var(--error)}}
label.fl{{display:block;font-size:12px;font-weight:650;color:var(--muted);margin:22px 0 6px}}
.pick{{height:36px;display:flex;align-items:center;justify-content:space-between;padding:0 12px;background:var(--raised);border:1px solid var(--line);border-radius:4px;font-size:13.5px}}
.pick.dis{{background:transparent;color:var(--muted)}}.pick .i{{color:var(--muted)}}
.acts{{display:flex;gap:10px;align-items:center;margin-top:24px;min-height:34px}}
.btn{{font-size:13px;font-weight:650;padding:7px 16px;border-radius:4px;border:1px solid var(--line);background:var(--raised)}}
.btn.pri{{background:var(--accent);color:var(--on-accent);border-color:color-mix(in srgb,var(--accent-line) 70%,transparent)}}.btn.dis{{background:transparent;color:var(--muted);border-color:var(--line)}}
.why{{font-size:12px;color:var(--muted)}}.q{{margin-left:auto;font-size:13px;color:var(--muted);text-decoration:underline;text-underline-offset:3px;text-decoration-color:var(--line)}}
.stage{{display:grid;grid-template-columns:auto auto 1fr;align-items:center;gap:12px;width:100%}}.stage b{{font-weight:650}}.stage>span{{color:var(--muted);font-size:12px;text-align:right}}
.ticks{{display:flex;gap:3px}}.ticks i{{width:18px;height:6px;background:var(--line)}}.ticks i.done{{background:var(--text)}}
.ticks i.now{{background:linear-gradient(90deg,var(--line) 0 30%,var(--text) 50%,var(--line) 70%) 0/300% 100%;animation:run 1.2s linear infinite}}
@keyframes run{{to{{background-position:-150% 0}}}}@media (prefers-reduced-motion:reduce){{.ticks i.now{{animation:none;background:var(--muted)}}}}
.done{{display:flex;gap:6px;align-items:center;color:var(--moved);font-size:13px}}h1{{font-size:26px;font-weight:700;letter-spacing:-.02em;margin:4px 0 3px;line-height:1.2}}
.sub{{font-size:13px;color:var(--muted)}}.sub.ok{{display:flex;gap:6px;align-items:center}}.sub.ok .i{{color:var(--moved);flex:none}}.col>h1{{margin-top:6px}}.sub b{{color:var(--text);font-weight:600}}
.counts{{display:flex;gap:48px;margin:26px 0 22px}}.counts .n{{display:block;font-size:56px;font-weight:700;letter-spacing:-.035em;line-height:1}}
.n.mv{{color:var(--moved)}}.n.ct{{color:var(--cut)}}.n.fg{{color:var(--flag)}}.counts .l{{font-size:13px;font-weight:650;color:var(--muted)}}
.notice{{background:var(--warn-bg);border-radius:4px;padding:2px 13px;font-size:12.5px;line-height:1.45;max-height:168px;overflow-y:auto;overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:color-mix(in srgb,var(--warn) 35%,transparent) transparent}}
.notice.many{{padding-bottom:22px;-webkit-mask-image:linear-gradient(#000 0 calc(100% - 26px),transparent);mask-image:linear-gradient(#000 0 calc(100% - 26px),transparent)}}.notice:focus-visible{{outline:2px solid var(--accent-line);outline-offset:2px}}.notice p{{display:flex;gap:10px;padding:9px 0}}
.notice p+p{{border-top:1px solid color-mix(in srgb,var(--warn) 25%,transparent)}}.notice .i{{flex:none;color:var(--warn);margin-top:1px}}
.safe{{font-size:12px;color:var(--muted);margin-top:16px}}'''


def board(ff, bz):
    folder = "~/Shows/FFNight"
    S = [("Inputs, first open", dict(kind="inputs", zones=[("show", "empty"), ("mix", "empty")])),
         ("Dragging a show file over", dict(kind="inputs", zones=[("show", "valid"), ("mix", "empty")])),
         ("Dragging the wrong file over", dict(kind="inputs", zones=[("show", "invalid", "", "", "Not a QLC+ show file"), ("mix", "empty")])),
         ("Show chosen, New Mix missing", dict(kind="inputs", show="RaftaarV8 · 85 Cues", zones=[("show", "filled", "FFNight.qxw", folder), ("mix", "empty")])),
         ("Running", dict(kind="running", stage=2, show="RaftaarV8 · 85 Cues",
                         zones=[("show", "filled", "FFNight.qxw", folder), ("mix", "filled", "UTDRaftaar_PerformanceMix_2026.wav", folder)])),
         ("Result, clean (FFNight)", dict(kind="result", d=ff, warnings=[])),
         ("Result with warnings (synthetic)", dict(kind="result", d=bz, warnings=BUSY_WARNINGS)),
         ("Result with many warnings, scrolled list (synthetic)", dict(kind="result", d=bz, warnings=MANY_WARNINGS))]
    figs = "".join(window("light", s, l) + window("dark", s, l) for l, s in S)
    return f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>AudioSequencer window states: Stage tape</title>
<style>{THEMES}{WINDOW_CSS}</style></head><body><div class="board">{figs}</div></body></html>'''


# ---- data --------------------------------------------------------------------
REPEAT_WHY = ("It crosses an edit in the music, so it was trimmed at the edit. Its music is repeated identically in the old music, "
              "so it could belong to either copy; check which one.")
FF = dict(FFNIGHT, flagged=[f if f[0] != "Contemp trans" else (f[0], f[1], f[2], REPEAT_WHY) for f in FFNIGHT["flagged"]],
          file="FFNight (repaired).qxw", when="30 Dec 2026, 22:41")
FF_ROWS = [("Flicker Intro", "Track 2", "Moved", "0:28.960", "0:28.887", ""), ("Purple Drop Intro", "Track 2", "Moved", "0:36.936", "0:36.863", ""),
           ("TK", "Track 2", "Moved", "0:30.105", "0:30.032", ""), ("Aurora", "Track 2", "Moved", "3:27.744", "1:15.744", ""),
           ("New Scene 70", "Track 2", "Flagged", "0:13.170", "0:13.195", "It crosses an edit in the music, so it was trimmed at the edit."),
           ("New Chaser 12", "Track 2", "Flagged", "3:13.306", "1:04.464", "It crosses an edit in the music, so it was trimmed at the edit."),
           ("Anrgy Red", "Track 2", "Cut", "2:16.917", "", "Its music is not in the New Mix."),
           ("South Start", "Track 2", "Moved", "5:39.055", "2:38.521", ""),
           ("Contemp trans", "Track 3", "Flagged", "6:19.077", "3:15.686", REPEAT_WHY),
           ("contemp start fader", "Track 3", "Cut", "6:34.110", "", "Its music is not in the New Mix."),
           ("Hip Hop Start", "Track 2", "Moved", "1:44.146", "3:57.961", ""),
           ("South Start", "Track 4", "Flagged", "6:09.021", "3:05.629", "It starts or ends near an edit in the music."),
           ("Ender Red Flicker", "Track 2", "Moved", "7:47.334", "8:01.164", "")]
FF_CUTS = [("Anrgy Red", "Track 2", "2:16.917"), ("Anrgy Red Flicker", "Track 2", "2:52.898"), ("Pre Drop Flicker", "Track 2", "2:34.041"),
           ("hella red", "Track 4", "4:34.105"), ("red2", "Track 3", "4:31.770"), ("contemp start fader", "Track 3", "6:34.110"),
           ("contemp early flicker", "Track 4", "7:02.851"), ("Contemp lil flick", "Track 3", "6:55.994")]
BUSY_WARNINGS = ['The Show "Medley Finale (synthetic)" already has a Flagged Track from an earlier repair. Its Cues were repaired like any others, '
                 "and this repair's Flagged Cues are on a new Flagged Track. Review and delete the old one in QLC+.",
                 '"Strobe Hit 4" (Track 2, 2:41.300) and "Blackout" (Track 2, 2:41.420) overlap after the repair. They were left as placed; check them in QLC+.']


MANY_WARNINGS = BUSY_WARNINGS + [
    '"Riser Sweep" (Track 3, 3:05.120) and "Drop Flash" (Track 3, 3:05.200) overlap after the repair. They were left as placed; check them in QLC+.',
    '"Chorus Wash" (Track 1, 4:12.800) and "Chorus Wash (Copy)" (Track 1, 4:12.950) overlap after the repair. They were left as placed; check them in QLC+.',
    "The repaired show was saved, but not next to the New Mix (Medley Encore Mix.wav). It finds the music by a relative path, so keep the two folders "
    "where they are, or save the repaired show in the New Mix's folder."]


def busy_rows(d):
    rows = [(f"Medley Look {i + 1}", f"Track {1 + i % 4}", "Moved", ms(d["segs"][i][0] + d["start"] + 1.5), ms(d["segs"][i][2] + d["start"] + 1.5), "")
            for i in range(0, 24, 3)]
    rows += [(n, trk, "Flagged", "–", ms(t + d["start"]), why) for n, trk, t, why in d["flagged"][:3]]
    return rows, [(f"Old Bridge Hit {i}", f"Track {1 + i % 4}", ms(30 + i * 17.3)) for i in range(1, 7)]


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    bz = dict(busy(), audio_cues=[(0.0, "Medley.wav"), (302.0, "Encore.wav")])
    (OUT / "report-ffnight.html").write_text(report(FF, FF_ROWS, FF_CUTS, []))
    br, bc = busy_rows(bz)
    (OUT / "report-busy.html").write_text(report(bz, br, bc, BUSY_WARNINGS))
    (OUT / "window.html").write_text(board(FF, bz))
    (OUT / "icon.svg").write_text(app_icon(512).replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1))
    print("wrote", ", ".join(sorted(p.name for p in OUT.iterdir())))
