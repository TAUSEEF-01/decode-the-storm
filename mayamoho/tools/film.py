"""Film a stretch of two replays side by side in the official viewer, frame by frame. (offline tool)
python -B mayamoho/tools/film.py out_dir replayA replayB first_tick last_tick seconds fps"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
out, a, b, t0, t1, sec, fps = Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), float(sys.argv[6]), int(sys.argv[7])
out.mkdir(parents=True, exist_ok=True)
CLOCK = """(()=>{let t=1000;const q=[];performance.now=()=>t;window.requestAnimationFrame=f=>{q.push(f);return q.length};
window.__step=d=>{t+=d;const c=q.splice(0);for(const f of c)f(t)}})()"""
TPS = 6.0  # viewer ticks per second at 1x
with sync_playwright() as p:
    br = p.chromium.launch(channel="msedge", headless=True)
    pg = br.new_page(viewport={"width": 1920, "height": 1080}); pg.add_init_script(CLOCK)
    pg.goto(f"http://127.0.0.1:8123/viewer/index.html?replayA=../mayamoho/replays/{a}.json&replayB=../mayamoho/replays/{b}.json", wait_until="networkidle")
    for _ in range(20): pg.evaluate("__step(30)"); pg.wait_for_timeout(40)
    pg.keyboard.press("v"); pg.evaluate("__step(30)")
    pg.evaluate("v=>{const s=document.getElementById('tick-scrubber');s.value=v;s.dispatchEvent(new Event('input',{bubbles:true}));document.activeElement&&document.activeElement.blur()}", t0)
    for _ in range(5): pg.evaluate("__step(30)")
    pg.keyboard.press("Space")
    n = int(sec * fps); tps = float(pg.evaluate("window.__tps||0") or TPS); d = 1000.0 * (t1 - t0) / tps / n
    for i in range(n):
        pg.evaluate(f"__step({d})")
        pg.screenshot(path=str(out / f"{i:05d}.jpg"), type="jpeg", quality=88)
        if i in (0, n // 2, n - 1): print(i, pg.evaluate("document.getElementById('tick-readout').textContent"), flush=True)
    br.close()
