"""Build the presentation video. (offline tool)
python -B mayamoho/tools/assemble.py out.mp4 [voice.m4a] [start times of the 8 parts and the end, comma separated]"""
import subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont
FF = imageio_ffmpeg.get_ffmpeg_exe(); V = Path("mayamoho/out/vid"); W = V / "parts"; W.mkdir(exist_ok=True)
out, voice = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "-" else None
T = [float(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "0,20,45,80,115,150,178,195,220").split(",")]
PARTS = ["slide1", "slide2", "slide3", "A", "B", "slide4", "slide5", "slide6"]
NOTES = {"A": [(.075, .33, "Tick 27: our scout reveals 8 hidden orders"), (.37, .54, "Tick 39: two scouts load 4 CRITICAL orders"),
               (.56, .86, "Ticks 46 to 62: six starter drones crash"), (.92, 1, "Tick 61: all 8 hidden orders delivered on time")],
         "B": [(.055, .24, "Tick 90: the centre hub loses power"), (.26, .62, "Left: four drones stuck with empty batteries"),
               (.68, .80, "Tick 136: power is back"), (.82, 1, "Deliveries in this phase: 28 on the left, 42 on the right")]}
font = ImageFont.truetype("C:/Windows/Fonts/seguisb.ttf", 40)
def note(text, path):
    w = int(font.getlength(text)) + 80; im = Image.new("RGBA", (w, 84), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, 83), 16, fill=(15, 17, 20, 235), outline=(242, 192, 70, 255), width=3); d.text((40, 14), text, font=font, fill=(245, 245, 245, 255)); im.save(path)
def part(i):
    n, dur, dst = PARTS[i], T[i + 1] - T[i], W / f"{i}.mp4"; enc = ["-r", "24", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-t", f"{dur:.3f}", str(dst)]
    if n in NOTES:
        cmd = [FF, "-y", "-loglevel", "error", "-framerate", f"{420 / dur:.6f}", "-i", str(V / n / "%05d.jpg")]; f, last = "", "0:v"
        for k, (a, b, t) in enumerate(NOTES[n]):
            p = W / f"{n}{k}.png"; note(t, p); cmd += ["-i", str(p)]
            f += f"[{last}][{k + 1}:v]overlay=(W-w)/2:H-h-190:enable='between(t,{a * dur:.2f},{b * dur:.2f})'[v{k}];"; last = f"v{k}"
        cmd += ["-filter_complex", f + f"[{last}]tpad=stop_mode=clone:stop_duration=2[o]", "-map", "[o]"] + enc
    else:
        cmd = [FF, "-y", "-loglevel", "error", "-loop", "1", "-framerate", "24", "-i", str(V / f"{n}.png")] + enc
    subprocess.run(cmd, check=True)
with ThreadPoolExecutor(4) as ex: list(ex.map(part, range(8)))
(W / "list.txt").write_text("".join(f"file '{i}.mp4'\n" for i in range(8)))
cmd = [FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(W / "list.txt")]
cmd += (["-i", voice, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-ar", "48000"] if voice else ["-c", "copy"])
subprocess.run(cmd + ["-movflags", "+faststart", out], check=True); print("written", out, Path(out).stat().st_size // 1024, "KB,", T[-1], "s")
