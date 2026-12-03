#!/usr/bin/env python3
"""ÆTAS short-video renderer (8 s, 1080x1920, H.264 + AAC).

Usage: python3 render_short.py spec.json
spec.json = {
  "out": "out.mp4", "clip": "clip.mp4 or empty", "music": "bed.mp3 (optional)",
  "bg": "cream|blush|plum" and "bg_word": "Hair" (used when clip is empty: free code-drawn motion background),
  "fonts": "<dir with the .ttf files, default ./fonts>",
  "hook_lines": [["TEXT", true_if_rose], ...]   (2-3 lines, shown 0 -> hook_end),
  "hook_end": 2.6,
  "beats": [["TEXT", true_if_rose, start, end], ...]  (max ~5 words each, between hook_end and end_card_start),
  "end_card": ["Line 1", "Line 2"],   (shown from end_card_start: plum card, ÆTAS, aetasliveforever.com)
  "end_card_start": 6.4
}
"""
import json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont

W, H, DUR = 1080, 1920, 8.0
PLUM = (110, 47, 76, 255)
CREAM = (255, 249, 246, 255)
ROSE = (240, 196, 186, 255)


def F(fd, name, size):
    return ImageFont.truetype(os.path.join(fd, name), size)


def text_png(path, lines, fd, size, y_center):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = F(fd, "lora-latin-600-normal.ttf", size)
    widths = [d.textlength(t, font=f) for t, _ in lines]
    while max(widths) > W - 140 and size > 48:
        size -= 4
        f = F(fd, "lora-latin-600-normal.ttf", size)
        widths = [d.textlength(t, font=f) for t, _ in lines]
    lh = int(size * 1.25)
    top = int(y_center - lh * len(lines) / 2)
    pad = 26
    box = (int((W - max(widths)) / 2) - pad, top - pad, int((W + max(widths)) / 2) + pad, top + lh * len(lines) + pad // 2)
    d.rounded_rectangle(box, radius=22, fill=(74, 43, 59, 200))
    for i, (t, rose) in enumerate(lines):
        x = (W - widths[i]) / 2
        d.text((x, top + i * lh), t, font=f, fill=ROSE if rose else CREAM)
    img.save(path)


def end_png(path, lines, fd):
    img = Image.new("RGBA", (W, H), PLUM)
    d = ImageDraw.Draw(img)
    for r in range(3):
        d.ellipse((W - 520 - r * 70, -320 - r * 70, W + 260 + r * 70, 460 + r * 70), outline=(132, 70, 98, 255), width=4)
    f0 = F(fd, "lora-latin-600-normal.ttf", 120)
    t = "ÆTAS"
    d.text(((W - d.textlength(t, font=f0)) / 2, 560), t, font=f0, fill=CREAM)
    f1 = F(fd, "lora-latin-600-normal.ttf", 64)
    y = 800
    for i, line in enumerate(lines):
        size = 64
        while d.textlength(line, font=f1) > W - 140 and size > 40:
            size -= 4
            f1 = F(fd, "lora-latin-600-normal.ttf", size)
        d.text(((W - d.textlength(line, font=f1)) / 2, y), line, font=f1, fill=ROSE if i == 0 else CREAM)
        y += int(size * 1.35)
    d.line((W / 2 - 70, y + 40, W / 2 + 70, y + 40), fill=(192, 132, 120, 255), width=6)
    f2 = F(fd, "inter-latin-600-normal.ttf", 48)
    u = "aetasliveforever.com"
    d.text(((W - d.textlength(u, font=f2)) / 2, y + 100), u, font=f2, fill=CREAM)
    f3 = F(fd, "lora-latin-500-italic.ttf", 44)
    s = "Proof, not promises."
    d.text(((W - d.textlength(s, font=f3)) / 2, y + 180), s, font=f3, fill=ROSE)
    img.save(path)


BG = {
    "cream": ((255, 249, 246), (246, 230, 234), (226, 196, 204), (192, 132, 120)),
    "blush": ((246, 230, 234), (240, 214, 222), (214, 170, 182), (110, 47, 76)),
    "plum": ((110, 47, 76), (74, 43, 59), (140, 78, 106), (240, 196, 186)),
}


def motion_bg(out, theme, word, fd):
    """Free code-drawn background: soft gradient, rose-gold arcs, faint pillar word; slow push-in and drift."""
    a, b, line, ink = BG.get(theme, BG["cream"])
    BW, BH = 1350, 2400
    img = Image.new("RGB", (BW, BH), a)
    d = ImageDraw.Draw(img)
    for y in range(BH):
        t = y / BH
        d.line((0, y, BW, y), fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))
    for r in range(7):
        d.ellipse((BW - 900 - r * 90, -700 - r * 90, BW + 500 + r * 90, 700 + r * 90), outline=line, width=4)
        d.ellipse((-700 - r * 80, BH - 900 - r * 80, 600 + r * 80, BH + 400 + r * 80), outline=line, width=3)
    if word:
        f = F(fd, "lora-latin-500-italic.ttf", 300)
        wl = d.textlength(word, font=f)
        d.text(((BW - wl) / 2, BH * 0.44), word, font=f, fill=tuple((a[i] * 3 + line[i]) // 4 for i in range(3)))
    for k in range(60):
        x = (k * 397) % BW
        y = (k * 911) % BH
        d.ellipse((x, y, x + 6, y + 6), fill=line)
    p = out + ".png"
    img.save(p)
    vf = (f"zoompan=z='min(1+0.0009*on,1.22)':x='iw/2-(iw/zoom/2)+on*0.4':y='ih/2-(ih/zoom/2)':"
          f"d={int(DUR*30)}:s={W}x{H}:fps=30,format=yuv420p")
    subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", p, "-vf", vf, "-t", str(DUR), "-c:v", "libx264",
                    "-preset", "veryfast", "-pix_fmt", "yuv420p", out], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    fd = spec.get("fonts") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
    tmp = tempfile.mkdtemp()
    hook_end = float(spec.get("hook_end", 2.6))
    end_start = float(spec.get("end_card_start", 6.4))
    layers = []
    p = os.path.join(tmp, "hook.png")
    text_png(p, spec["hook_lines"], fd, 92, H * 0.30)
    layers.append((p, 0.0, hook_end))
    for i, b in enumerate(spec.get("beats", [])):
        t, rose, s, e = b
        p = os.path.join(tmp, f"beat{i}.png")
        text_png(p, [(t, rose)], fd, 84, H * 0.62)
        layers.append((p, float(s), min(float(e), end_start)))
    p = os.path.join(tmp, "end.png")
    end_png(p, spec.get("end_card", []), fd)
    layers.append((p, end_start, DUR))

    clip = spec.get("clip") or ""
    if not clip or not os.path.exists(clip):
        clip = os.path.join(tmp, "bg.mp4")
        motion_bg(clip, spec.get("bg", "cream"), spec.get("bg_word", ""), fd)
    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", clip]
    for lp, _, _ in layers:
        cmd += ["-loop", "1", "-t", str(DUR), "-i", lp]
    music = spec.get("music")
    if music:
        cmd += ["-i", music]
    fc = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps=30,trim=0:{DUR},setpts=PTS-STARTPTS[v0]"
    last = "v0"
    for k, (_, s, e) in enumerate(layers, start=1):
        fade = f",fade=t=in:st={s}:d=0.25:alpha=1" if k == len(layers) else ""
        fc += f";[{k}:v]format=rgba{fade}[l{k}];[{last}][l{k}]overlay=0:0:enable='between(t,{s},{e})'[v{k}]"
        last = f"v{k}"
    maps = ["-map", f"[{last}]"]
    if music:
        ai = len(layers) + 1
        fc += f";[{ai}:a]atrim=0:{DUR},asetpts=PTS-STARTPTS,volume=0.35,afade=t=in:st=0:d=0.4,afade=t=out:st={DUR - 0.8}:d=0.8[a]"
        maps += ["-map", "[a]"]
    cmd += ["-filter_complex", fc] + maps + ["-t", str(DUR), "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", "30"]
    if music:
        cmd += ["-c:a", "aac", "-b:a", "160k"]
    cmd += ["-movflags", "+faststart", spec["out"]]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(spec["out"])


if __name__ == "__main__":
    main()
