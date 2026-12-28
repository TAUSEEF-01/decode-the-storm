"""Build the default runner's bot and both submissions from mayamoho/bot.py."""
import argparse
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail on stale copies without writing files")
    args = parser.parse_args()
    code = (ROOT / "team_code").read_text(encoding="utf-8").strip()
    if not code or Path(code).name != code:
        parser.error("Expected a team code in team_code")
    source = (ROOT / "mayamoho/bot.py").read_bytes()
    compile(source, "mayamoho/bot.py", "exec")
    targets = [ROOT / "bot.py", ROOT / "release" / f"{code}.py", ROOT / "mayamoho/release" / f"{code}.py"]
    stale = [path for path in targets if not path.exists() or path.read_bytes() != source]
    if args.check and stale:
        parser.error("Run release.py to refresh " + ", ".join(str(p.relative_to(ROOT)) for p in stale))
    for path in stale:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".py.tmp")
        temp.write_bytes(source)
        temp.replace(path)
    print(hashlib.sha256(source).hexdigest()[:16], "verified", *(p.relative_to(ROOT) for p in targets))


if __name__ == "__main__":
    main()
