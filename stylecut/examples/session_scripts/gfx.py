"""Render animated overlay graphics for C14 as PNG sequences (30 fps).

Each graphic is an HTML page exposing render(T) where T is the absolute
timeline time in seconds. Transparent graphics are captured with
omit_background so they keep alpha.
"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

FPS = 30
ROOT = Path("/home/claude/c14/gfx")
AMBER = "#F5A623"; CREAM = "#FDF0DF"; INK = "#111111"

COMMON_JS = r"""
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
const ease=x=>{x=clamp(x);return 1-Math.pow(1-x,3);};
const prog=(T,t0,d)=>ease((T-t0)/d);
function word(el,T,t0){const p=prog(T,t0,0.2);el.style.opacity=p;el.style.transform=`translateY(${(1-p)*8}px)`;}
"""

BASE_CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1920px;height:1080px;overflow:hidden;background:transparent;font-family:'Poppins',sans-serif}
"""

# ---------------- G1: October chart over dimmed left side (4.88 to 19.85)
x0, x1 = 140, 640
def Y(v): return 760 - (v + 2) / 8 * 460
spy_end, rsp_end, base = Y(-0.91), Y(4.95), Y(0)
G1 = dict(name="g1_chart", t0=4.88, t1=19.85, transparent=True, html=f"""
<div id="dim" style="position:absolute;inset:0;background:linear-gradient(90deg,rgba(10,10,12,.78) 0%,rgba(10,10,12,.7) 38%,rgba(10,10,12,0) 58%)"></div>
<div id="title" style="position:absolute;left:{x0}px;top:118px;color:#fff;font:700 68px Poppins">October 2026</div>
<div id="sub" style="position:absolute;left:{x0}px;top:206px;color:rgba(255,255,255,.75);font:500 32px Poppins">Same 500 stocks, two ways to hold them</div>
<svg id="chart" width="1920" height="1080" style="position:absolute;inset:0">
  <line id="basel" x1="{x0}" x2="{x1}" y1="{base}" y2="{base}" stroke="rgba(255,255,255,.45)" stroke-width="3" stroke-dasharray="10 10"/>
  <text id="zero" x="{x0-16}" y="{base+10}" text-anchor="end" fill="rgba(255,255,255,.6)" font-size="28" font-family="Poppins" font-weight="500">0%</text>
  <text id="d0" x="{x0}" y="820" text-anchor="middle" fill="rgba(255,255,255,.7)" font-size="28" font-family="Poppins" font-weight="500">Sep 30</text>
  <text id="d1" x="{x1}" y="820" text-anchor="middle" fill="rgba(255,255,255,.7)" font-size="28" font-family="Poppins" font-weight="500">Oct 30</text>
  <line id="spy" x1="{x0}" y1="{base}" x2="{x0}" y2="{base}" stroke="#ffffff" stroke-width="8" stroke-linecap="round"/>
  <line id="rsp" x1="{x0}" y1="{base}" x2="{x0}" y2="{base}" stroke="{AMBER}" stroke-width="8" stroke-linecap="round"/>
  <circle id="spyd" cx="{x1}" cy="{spy_end}" r="11" fill="#fff"/>
  <circle id="rspd" cx="{x1}" cy="{rsp_end}" r="11" fill="{AMBER}"/>
  <path id="br" d="M{x1+28} {rsp_end} h14 V{spy_end} h-14" fill="none" stroke="{AMBER}" stroke-width="5"/>
</svg>
<div id="spyl" style="position:absolute;left:{x1-400}px;top:{spy_end+22}px;width:420px;text-align:right;white-space:nowrap;color:#fff;font:700 40px Poppins">SPY &nbsp;-0.91%</div>
<div id="rspl" style="position:absolute;left:{x1-600}px;top:{rsp_end-78}px;width:620px;text-align:right;white-space:nowrap;font:700 40px Poppins;color:{AMBER}">Equal weight &nbsp;+4.95%</div>
<div id="gap" style="position:absolute;left:{x1-420}px;top:{(spy_end+rsp_end)/2+18}px;width:420px;text-align:right;white-space:nowrap;color:#fff;font:700 42px Poppins">5.85-point gap</div>
<div id="src" style="position:absolute;left:{x0}px;top:880px;color:rgba(255,255,255,.6);font:500 24px Poppins">Source: SPY and RSP fund prices, Sep 30 to Oct 30, 2026</div>
<script>{COMMON_JS}
const X0={x0},X1={x1},B={base},SE={spy_end},RE={rsp_end};
function set(id,o){{document.getElementById(id).style.opacity=o;}}
function render(T){{
  set('dim',prog(T,4.88,0.3));
  word(document.getElementById('title'),T,5.05);
  word(document.getElementById('sub'),T,5.6);
  ['basel','zero','d0','d1','src'].forEach(i=>set(i,prog(T,6.3,0.35)));
  let p=prog(T,6.4,1.8); const s=document.getElementById('spy'); s.setAttribute('x2',X0+(X1-X0)*p); s.setAttribute('y2',B+(SE-B)*p);
  s.style.opacity=T>=6.4?1:0; set('spyd',prog(T,8.2,0.2));
  word(document.getElementById('spyl'),T,9.6);
  let q=prog(T,11.7,1.8); const r=document.getElementById('rsp'); r.setAttribute('x2',X0+(X1-X0)*q); r.setAttribute('y2',B+(RE-B)*q);
  r.style.opacity=T>=11.7?1:0; set('rspd',prog(T,13.5,0.2));
  word(document.getElementById('rspl'),T,14.3);
  set('br',prog(T,18.17,0.35)); word(document.getElementById('gap'),T,18.6);
}}</script>""")

# ---------------- kinetic text card builder
def card(name, t0, t1, lines, marker_word_ids, marker_t, amber_ids, source):
    spans = []
    js_words = []
    wid = 0
    html_lines = []
    for line in lines:
        parts = []
        for txt, ts in line:
            cls = "amb" if wid in amber_ids else ""
            parts.append(f'<span id="w{wid}" class="w {cls}">{txt}</span>')
            js_words.append(f"[{wid},{ts}]")
            wid += 1
        html_lines.append(" ".join(parts))
    mk = ",".join(f"'w{i}'" for i in marker_word_ids)
    return dict(name=name, t0=t0, t1=t1, transparent=False, html=f"""
<style>.w{{display:inline-block;opacity:0;position:relative;z-index:1}} .amb{{color:{AMBER}}}
#mk{{position:absolute;background:{AMBER};border-radius:8px;z-index:0}}</style>
<div style="position:absolute;inset:0;background:#fff"></div>
<div style="position:absolute;left:96px;top:96px;right:96px;bottom:96px;background:{CREAM};border-radius:40px"></div>
<div id="txt" style="position:absolute;left:150px;right:150px;top:0;bottom:0;display:flex;flex-direction:column;justify-content:center;align-items:center;font:700 88px Poppins;color:{INK};line-height:1.45;text-align:center">
  {''.join(f'<div style="position:relative">{h}</div>' for h in html_lines)}
</div>
<div id="mk"></div>
<div id="src" style="position:absolute;left:0;right:0;bottom:130px;text-align:center;color:#8A8A8A;font:500 26px Poppins">{source}</div>
<script>{COMMON_JS}
const W=[{','.join(js_words)}]; const MK=[{mk}];
function render(T){{
  W.forEach(([i,ts])=>word(document.getElementById('w'+i),T,ts));
  const m=document.getElementById('mk');
  if(MK.length){{
    const a=document.getElementById(MK[0]).getBoundingClientRect(), b=document.getElementById(MK[MK.length-1]).getBoundingClientRect();
    const p=prog(T,{marker_t},0.35);
    m.style.left=(a.left-14)+'px'; m.style.top=(a.top+8)+'px'; m.style.height=(a.height-10)+'px';
    m.style.width=((b.right-a.left+28)*p)+'px';
  }}
  document.getElementById('src').style.opacity=prog(T,{t0}+0.3,0.3);
}}</script>""")

W = {w["w"]+"@"+str(w["s"]): w["s"] for w in json.load(open("/home/claude/c14/words_final.json"))}

G2 = card("g2_card_gap", 19.85, 24.30,
          [[("The", 20.21), ("biggest", 20.29), ("gap", 20.69), ("in", 21.07), ("favor", 21.21), ("of", 21.59)],
           [("the", 21.75), ("average", 22.04), ("stock", 22.51), ("since", 23.0), ("2009.", 23.28)]],
          marker_word_ids=[9, 10], marker_t=23.75, amber_ids=[7, 8],
          source="Source: 24/7 Wall St, Nov 3, 2026")

G4 = card("g4_card_position", 36.55, 41.0,
          [[("The", 36.63), ("S&amp;P&nbsp;500", 36.75), ("isn't", 37.94), ("the", 38.28), ("market.", 38.44)],
           [("It's", 39.03), ("one", 39.27), ("position.", 39.72)]],
          marker_word_ids=[6, 7], marker_t=40.2, amber_ids=[],
          source="")

# ---------------- G3: icon tags on the left (32.15 to 35.6). Generic category icons, not company logos.
ICONS = {
 "chip": '<rect x="7" y="7" width="18" height="18" rx="3" fill="none" stroke="#fff" stroke-width="2.6"/><rect x="12" y="12" width="8" height="8" rx="1.5" fill="#fff"/>'
         + ''.join(f'<line x1="{p}" y1="2" x2="{p}" y2="7" stroke="#fff" stroke-width="2.4"/><line x1="{p}" y1="25" x2="{p}" y2="30" stroke="#fff" stroke-width="2.4"/><line y1="{p}" x1="2" y2="{p}" x2="7" stroke="#fff" stroke-width="2.4"/><line y1="{p}" x1="25" y2="{p}" x2="30" stroke="#fff" stroke-width="2.4"/>' for p in (11,16,21)),
 "phone": '<rect x="9" y="3" width="14" height="26" rx="3.5" fill="none" stroke="#fff" stroke-width="2.6"/><line x1="14" y1="7" x2="18" y2="7" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/><circle cx="16" cy="24.5" r="1.6" fill="#fff"/>',
 "cloud": '<path d="M9 24h15a5.5 5.5 0 0 0 0-11 7.5 7.5 0 0 0-14.3-1.6A6.3 6.3 0 0 0 9 24z" fill="none" stroke="#fff" stroke-width="2.6" stroke-linejoin="round"/>',
}
def tag(i, name, ticker, icon):
    return (f'<div id="p{i}" style="display:flex;align-items:center;gap:22px;background:#fff;border-radius:999px;'
            f'padding:14px 40px 14px 14px;box-shadow:0 10px 30px rgba(0,0,0,.25);opacity:0;transform-origin:left center">'
            f'<div style="width:78px;height:78px;border-radius:50%;background:{AMBER};display:flex;align-items:center;justify-content:center">'
            f'<svg viewBox="0 0 32 32" width="44" height="44">{ICONS[icon]}</svg></div>'
            f'<div style="display:flex;flex-direction:column;line-height:1.05"><span style="font:700 46px Poppins;color:{INK}">{name}</span>'
            f'<span style="font:600 22px Poppins;color:#8A8A8A;letter-spacing:2px">{ticker}</span></div></div>')
G3 = dict(name="g3_pills", t0=32.15, t1=35.6, transparent=True, html=f"""
<div id="dim" style="position:absolute;inset:0;background:linear-gradient(90deg,rgba(10,10,12,.45) 0%,rgba(10,10,12,.3) 30%,rgba(10,10,12,0) 50%)"></div>
<div style="position:absolute;left:120px;top:300px;display:flex;flex-direction:column;align-items:flex-start;gap:28px">
 {tag(0,'Nvidia','NVDA','chip')}{tag(1,'Apple','AAPL','phone')}{tag(2,'Microsoft','MSFT','cloud')}
</div>
<script>{COMMON_JS}
function render(T){{
  const out=1-clamp((T-35.35)/0.25);
  document.getElementById('dim').style.opacity=prog(T,32.15,0.25)*out;
  [32.25,32.5,32.75].forEach((t,i)=>{{const e=document.getElementById('p'+i);const p=prog(T,t,0.3);
    e.style.opacity=p*out;e.style.transform=`translateX(${{(1-p)*-30}}px) scale(${{0.92+0.08*p}})`;}});
}}</script>""")

GRAPHICS = [G1, G2, G3, G4]

if __name__ == "__main__":
    only = sys.argv[1:]  # optional names, or name:T for a single still
    with sync_playwright() as p:
        b = p.chromium.launch()
        for g in GRAPHICS:
            sel = [o for o in only if o.split(":")[0] == g["name"]]
            if only and not sel: continue
            page = b.new_page(viewport={"width": 1920, "height": 1080})
            page.set_content(f"<!doctype html><html><head><meta charset='utf-8'><style>{BASE_CSS}</style></head><body>{g['html']}</body></html>")
            page.wait_for_timeout(300)
            if sel and ":" in sel[0]:
                T = float(sel[0].split(":")[1]); page.evaluate(f"render({T})")
                page.screenshot(path=str(ROOT / f"still_{g['name']}_{T}.png"), omit_background=g["transparent"]); continue
            d = ROOT / g["name"]; d.mkdir(parents=True, exist_ok=True)
            n = round((g["t1"] - g["t0"]) * FPS)
            for i in range(n):
                T = g["t0"] + i / FPS
                page.evaluate(f"render({T})")
                page.screenshot(path=str(d / f"{i:05d}.png"), omit_background=g["transparent"])
            print(g["name"], n, "frames")
        b.close()
