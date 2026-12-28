"""Cut the final video to the recorded voice files: slides and replay footage follow the spoken words. (offline tool)
Needs the voice files in the repo root and the footage from film.py in mayamoho/out/vid."""
import os, shutil, subprocess, sys, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import imageio_ffmpeg
sys.argv = ["x", "x"]
FF = imageio_ffmpeg.get_ffmpeg_exe(); V = Path("mayamoho/out/vid"); W = V / "cut"; shutil.rmtree(W, ignore_errors=True); W.mkdir()
from PIL import Image, ImageDraw, ImageFont
run = lambda *a: subprocess.run([FF, "-y", "-loglevel", "error", *map(str, a)], check=True)
SRC = [("1-4.m4a", 90.0), ("take 5.aac", None), ("take 6.aac", None), ("take 7.aac", None), ("take 8.aac", None)]
def wav(k):
    f, end = SRC[k]; run("-i", f, *(["-t", end] if end else []), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000", "-ac", 1, W / f"a{k}.wav")
    w = wave.open(str(W / f"a{k}.wav")); return w.getnframes() / w.getframerate()
with ThreadPoolExecutor(5) as ex: L = list(ex.map(wav, range(5)))
s = [0, 21.9, 39.8, 65.4, L[0]]
for d in L[1:]: s.append(s[-1] + d)
print("part starts", [round(x, 2) for x in s])
F = 24; font = ImageFont.truetype("C:/Windows/Fonts/seguisb.ttf", 40)
# (seconds inside the part, tick) and callouts (from tick, to tick, text), timed to the words
MAP = {3: ("A", 24, 40, [(0, 24), (6.6, 27), (11.2, 39), (16.6, 46), (22.6, 62), (24.6, 64)], [(6.4, 11, "Tick 27: our scout reveals 8 hidden orders"), (11.1, 15.6, "Tick 39: two scouts load 4 CRITICAL orders"), (16.3, 21.6, "Ticks 46 to 62: six starter drones crash"), (21.8, 99, "Tick 61: all 8 hidden orders delivered on time")]),
       4: ("B", 86, 74, [(0, 86), (3.9, 90), (11, 104), (19, 128), (23.6, 136), (31, 160)], [(3.8, 7.6, "Tick 90: the centre hub loses power"), (7.8, 16.8, "Left: four drones stuck with empty batteries"), (17.2, 23.2, "Right: the final version avoids the dark hub"), (23.8, 99, "Deliveries in this phase: 28 on the left, 42 on the right")])}
SL = {0: 1, 1: 2, 2: 3, 5: 4, 6: 5, 7: 6}
def interp(p, x):
    for (a, u), (b, v) in zip(p, p[1:]):
        if x <= b: return u + (v - u) * (x - a) / (b - a)
    return p[-1][1]
def part(i):
    n = round(s[i + 1] * F) - round(s[i] * F); dst = W / f"{i}.mp4"
    enc = ["-frames:v", n, "-r", F, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "21", "-pix_fmt", "yuv420p", dst]
    if i in SL: return run("-loop", 1, "-framerate", F, "-i", V / f"slide{SL[i]}.png", *enc)
    d, t0, span, m, notes = MAP[i]; D = W / d; D.mkdir()
    for k in range(n):
        q = min(419, max(0, round((interp(m, k / F) - t0) / span * 420))); os.link(V / d / f"{q:05d}.jpg", D / f"{k:05d}.jpg")
    cmd, f, last = ["-framerate", F, "-i", D / "%05d.jpg"], "", "0:v"
    for k, (a, b, t) in enumerate(notes):
        w = int(font.getlength(t)) + 80; im = Image.new("RGBA", (w, 84), (0, 0, 0, 0)); g = ImageDraw.Draw(im); g.rounded_rectangle((0, 0, w - 1, 83), 16, fill=(15, 17, 20, 235), outline=(242, 192, 70, 255), width=3); g.text((40, 14), t, font=font, fill=(245, 245, 245, 255)); im.save(W / f"{d}{k}.png")
        cmd += ["-i", W / f"{d}{k}.png"]; f += f"[{last}][{k+1}:v]overlay=(W-w)/2:H-h-190:enable='between(t,{a},{b})'[v{k}];"; last = f"v{k}"
    run(*cmd, "-filter_complex", f.rstrip(";"), "-map", f"[{last}]", *enc)
with ThreadPoolExecutor(8) as ex: list(ex.map(part, range(8)))
(W / "v.txt").write_text("".join(f"file '{i}.mp4'\n" for i in range(8))); (W / "a.txt").write_text("".join(f"file 'a{i}.wav'\n" for i in range(5)))
run("-f", "concat", "-safe", 0, "-i", W / "v.txt", "-f", "concat", "-safe", 0, "-i", W / "a.txt", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "DD-2026-8516CE15_video.mp4")
print("done", round(s[-1], 2), "s", Path("DD-2026-8516CE15_video.mp4").stat().st_size // 2**20, "MB")
