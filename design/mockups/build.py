"""Builds the M5 direction mockups (reference only; never copied into src/).

python3 design/mockups/build.py  -> .impeccable/mocks/decision/*.html (decision sketches)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from timeline import FFNIGHT, busy, timeline, mss  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FONT = '-apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif'

# ---- direction tokens -------------------------------------------------------
# Band palettes avoid the accent, outcome (Moved/Cut/Flagged), warning and error hues (D-080).
DIRS = {
 "stage-tape": {
  "name": "Stage tape",
  "light": dict(bg="#E9E8E4", surface="#F6F5F2", raised="#FFFFFF", text="#1A1B1D", muted="#5E6064", line="#D3D1CB",
                accent="#3F5A0E", accent_fill="#C7E36B", on_accent="#1A1B1D", moved="#2F7D57", cut="#76787C", flag="#C8432C",
                warn="#8A5A00", warn_bg="#F6E7C4", strip="#DCDAD4", removed="#C9C7C1", hatch="#B9B6AE",
                bands=["#3D8BDB", "#8B6FD6", "#C95FB0", "#2FA8B5", "#6F86B8", "#A07AA8"], band_op=.30, seg_op=.95,
                r=0, card_r=4, mark="tape", on_band="#FFFFFF"),
  "dark": dict(bg="#17181A", surface="#202124", raised="#2A2B2F", text="#ECEAE4", muted="#9C9DA1", line="#34363A",
               accent="#C7E36B", accent_fill="#C7E36B", on_accent="#17181A", moved="#5FC08E", cut="#8D8F94", flag="#F0694F",
               warn="#F2C25B", warn_bg="#3A3020", strip="#2C2D31", removed="#3A3B40", hatch="#4D4F55",
                bands=["#4F9BEA", "#9C83E8", "#D874C1", "#3DBAC6", "#8299CC", "#B48EBC"], band_op=.30, seg_op=.95,
               r=0, card_r=4, mark="tape", on_band="#111214"),
 },
 "rehearsal-marks": {
  "name": "Rehearsal marks",
  "light": dict(bg="#FBFBF8", surface="#FFFFFF", raised="#FFFFFF", text="#1B1C20", muted="#5F6168", line="#DEDCD5",
                accent="#2E5BD8", accent_fill="#2E5BD8", on_accent="#FFFFFF", moved="#2B6E4F", cut="#7A7C82", flag="#D2422F",
                warn="#8A5300", warn_bg="#FBF0DC", strip="#EFEEE9", removed="#E2E0DA", hatch="#C9C6BD",
                bands=["#9DB4E8", "#E7C9A0", "#B9A3DC", "#9FD0CB", "#E3A9C6", "#C7C4BA"], band_op=.55, seg_op=.9,
                r=1, card_r=2, mark="box", on_band="#1B1C20"),
  "dark": dict(bg="#121418", surface="#181B20", raised="#1F232A", text="#E8E8EA", muted="#9A9DA6", line="#2C3038",
               accent="#7A9BFF", accent_fill="#3D63E0", on_accent="#FFFFFF", moved="#62C292", cut="#8E919A", flag="#FF6A55",
               warn="#F0B85A", warn_bg="#33291A", strip="#232730", removed="#2C3039", hatch="#434855",
               bands=["#5B76B8", "#A68A60", "#7E69A8", "#5F9993", "#A56C8A", "#7E7C74"], band_op=.6, seg_op=.95,
               r=1, card_r=2, mark="box", on_band="#E8E8EA"),
 },
 "canon": {
  "name": "The usual",
  "light": dict(bg="#ECECEE", surface="#F5F5F7", raised="#FFFFFF", text="#1D1D1F", muted="#6E6E73", line="#D2D2D7",
                accent="#0A6CFF", accent_fill="#0A6CFF", on_accent="#FFFFFF", moved="#248A3D", cut="#8E8E93", flag="#D70015",
                warn="#935F00", warn_bg="#FFF4D6", strip="#E5E5EA", removed="#D8D8DD", hatch="#C2C2C8",
                bands=["#5E5CE6", "#BF5AF2", "#64D2FF", "#9A8CFF", "#AC8E68", "#30B0C7"], band_op=.35, seg_op=.85,
                r=4, card_r=10, mark="pill", on_band="#FFFFFF"),
  "dark": dict(bg="#1C1C1E", surface="#232325", raised="#2C2C2E", text="#F5F5F7", muted="#98989D", line="#3A3A3C",
               accent="#0A84FF", accent_fill="#0A84FF", on_accent="#FFFFFF", moved="#30D158", cut="#98989D", flag="#FF453A",
               warn="#FFD60A", warn_bg="#3A3218", strip="#2C2C2E", removed="#3A3A3C", hatch="#545458",
               bands=["#7D7AFF", "#DA8FFF", "#70D7FF", "#B3A9FF", "#B59469", "#5DE6FF"], band_op=.35, seg_op=.85,
               r=4, card_r=10, mark="pill", on_band="#FFFFFF"),
 },
}

ICON_OK = '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 8.5l3 3 6-7"/></svg>'
ICON_WARN = '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M8 2.2 14.3 13.5H1.7z" stroke-linejoin="round"/><path d="M8 6.5v3.2M8 11.6v.1"/></svg>'


def headline(d):
    f, g = len(d["flagged"]), d["gaps"]
    gs = sum(b - a for a, b in g)
    gl = f"about {round(gs / 60)} min" if gs >= 60 else f"{round(gs)} s"
    return (f'{d["moved"]} of {d["total"]} Cues moved cleanly. {d["cut"]} were Cut because their music is gone. '
            f'Check {f} Flagged Cues on the Flagged Track in QLC+. {len(g)} stretches of new music ({gl}) have no Cues yet.')


def window_result(t, d, warn):
    return f'''<div class="win" style="--bg:{t["bg"]};--sf:{t["surface"]};--rs:{t["raised"]};--tx:{t["text"]};--mu:{t["muted"]};--ln:{t["line"]};--ac:{t["accent"]};--acf:{t["accent_fill"]};--oa:{t["on_accent"]};--cr:{t["card_r"]}px">
<div class="tb"><i></i><i></i><i></i><span>AudioSequencer</span></div>
<div class="col">
 <div class="done" style="color:{t["moved"]}">{ICON_OK}<b>Repair done</b></div>
 <h1>{d["show"]}</h1>
 <p class="sub">Saved as <b>{d["file"]}</b> next to the New Mix.</p>
 <div class="counts">
  <div><span class="n" style="color:{t["moved"]}">{d["moved"]}</span><span class="l">Moved</span></div>
  <div><span class="n" style="color:{t["cut"]}">{d["cut"]}</span><span class="l">Cut</span></div>
  <div><span class="n" style="color:{t["flag"]}">{len(d["flagged"])}</span><span class="l">Flagged</span></div>
 </div>
 <div class="notice" style="color:{t["warn"]};background:{t["warn_bg"]}">{ICON_WARN}<div><b>{warn[0]}</b><br><span style="color:{t["text"]}">{warn[1]}</span></div></div>
 <div class="acts"><span class="btn pri">Open report</span><span class="btn">Show in Finder</span><span class="q">Repair another</span></div>
 <p class="safe">Your original show file and music were not changed.</p>
</div></div>'''


def report_top(t, d, w=600, cards=2):
    cs = "".join(f'''<div class="card"><div class="ct"><b>{n}</b><span class="tm">{mss(tm + d["start"])}</span></div><div class="cm">{trk} · {why}</div></div>'''
                 for n, trk, tm, why in d["flagged"][:cards])
    return f'''<div class="rep" style="--bg:{t["bg"]};--sf:{t["surface"]};--rs:{t["raised"]};--tx:{t["text"]};--mu:{t["muted"]};--ln:{t["line"]};--fl:{t["flag"]};--cr:{t["card_r"]}px">
<header><span class="ico" style="background:{t["accent_fill"]}"></span><div><b>{d["show"]}</b><span>{d["file"]} · repaired {d["when"]}</span></div></header>
<div class="tl">{timeline(d, t, w)}</div>
<p class="hl">{headline(d)}</p>
<h2>To check <span>{len(d["flagged"])}</span></h2>{cs}
</div>'''


CSS = f'''*{{box-sizing:border-box;margin:0}}body{{font-family:{FONT};-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}}
.win{{width:640px;height:560px;background:var(--bg);color:var(--tx);border-radius:11px;overflow:hidden;box-shadow:0 18px 50px rgba(0,0,0,.28),0 0 0 .5px rgba(0,0,0,.25)}}
.tb{{height:30px;display:flex;align-items:center;gap:7px;padding:0 12px;font-size:12.5px;font-weight:600;color:var(--mu);border-bottom:1px solid var(--ln);position:relative}}
.tb i{{width:11px;height:11px;border-radius:50%;background:var(--ln)}}.tb span{{position:absolute;left:0;right:0;text-align:center}}
.col{{width:480px;margin:0 auto;padding:34px 0 0}}.done{{display:flex;gap:6px;align-items:center;font-size:13px}}
h1{{font-size:26px;font-weight:700;letter-spacing:-.02em;margin:6px 0 4px}}.sub{{font-size:13px;color:var(--mu)}}.sub b{{color:var(--tx);font-weight:600}}
.counts{{display:flex;gap:44px;margin:28px 0 24px}}.counts .n{{display:block;font-size:56px;font-weight:700;letter-spacing:-.035em;line-height:1}}.counts .l{{font-size:13px;font-weight:600;color:var(--mu)}}
.notice{{display:flex;gap:10px;padding:11px 13px;border-radius:var(--cr);font-size:12.5px;line-height:1.45}}.notice svg{{flex:none;margin-top:1px}}
.acts{{display:flex;gap:10px;align-items:center;margin-top:24px}}.btn{{font-size:13px;font-weight:600;padding:7px 15px;border-radius:var(--cr);border:1px solid var(--ln);background:var(--rs)}}
.btn.pri{{background:var(--acf);color:var(--oa);border-color:transparent}}.q{{margin-left:auto;font-size:13px;color:var(--mu)}}.safe{{font-size:12px;color:var(--mu);margin-top:18px}}
.rep{{width:640px;background:var(--bg);color:var(--tx);padding:26px 20px;border-radius:6px;box-shadow:0 18px 50px rgba(0,0,0,.35)}}
.rep header{{display:flex;gap:11px;align-items:center;margin-bottom:18px}}.ico{{width:30px;height:30px;border-radius:7px}}
.rep header b{{display:block;font-size:19px;letter-spacing:-.01em}}.rep header span{{font-size:12px;color:var(--mu)}}
.hl{{font-size:16px;line-height:1.5;margin:16px 0 22px;max-width:62ch;text-wrap:pretty}}
.rep h2{{font-size:13px;font-weight:700;margin-bottom:8px}}.rep h2 span{{color:var(--fl);margin-left:4px}}
.card{{border:1px solid var(--ln);background:var(--sf);border-radius:var(--cr);padding:10px 12px;margin-bottom:7px}}
.ct{{display:flex;justify-content:space-between;font-size:13.5px}}.tm{{color:var(--fl);font-weight:700}}.cm{{font-size:12.5px;color:var(--mu);margin-top:3px;line-height:1.4}}'''


def sketch(key):
    D = DIRS[key]
    warn = ("Only 53% of the old music was found in the New Mix.", "Read the Report before the next rehearsal: 29 Cues were Cut.")
    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><title>{D["name"]}</title><style>{CSS}
html,body{{width:1440px;height:900px;overflow:hidden;background:linear-gradient(90deg,{D["light"]["bg"]} 0 50%,{D["dark"]["bg"]} 50%)}}
.stage{{display:flex;gap:70px;padding:60px 50px 0 50px;align-items:flex-start}}.cap{{font-size:12px;font-weight:600;margin:0 0 10px 4px}}</style></head><body>
<div class="stage"><div><p class="cap" style="color:{D["light"]["muted"]}">App · Result · light</p>{window_result(D["light"], FFNIGHT, warn)}</div>
<div><p class="cap" style="color:{D["dark"]["muted"]}">Report · dark · FFNight</p>{report_top(D["dark"], FFNIGHT)}</div></div></body></html>'''


if __name__ == "__main__":
    out = ROOT / ".impeccable/mocks/decision"
    for k in DIRS:
        (out / f"{k}.html").write_text(sketch(k))
    print("wrote", ", ".join(DIRS))
