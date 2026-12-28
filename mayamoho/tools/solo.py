"""CPU seconds of a bot with nothing else running. python -B mayamoho/tools/solo.py bot.py map.json... (offline tool)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from suite import run
src = Path(sys.argv[1]).read_text(encoding="utf-8-sig")
for m in sys.argv[2:]:
    r = run((src, m, {}))
    print(f"{r['id']:<24} score {r['score']:.1f} init {r['init']:.2f}s cpu {r['cpu']:.1f}s worst tick {r['worst']*1000:.0f}ms", flush=True)
