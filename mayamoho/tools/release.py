"""Copy mayamoho/bot.py to every submission file, so all files with the team code are identical."""
import hashlib, pathlib
root = pathlib.Path(__file__).resolve().parents[2]
code = (root / "team_code").read_text().strip()
src = (root / "mayamoho" / "bot.py").read_bytes().replace(b"\r\n", b"\n")
for d in ("release", "mayamoho/release"):
    p = root / d / f"{code}.py"
    p.write_bytes(src)
    print(hashlib.sha256(p.read_bytes()).hexdigest()[:16], p.relative_to(root))
