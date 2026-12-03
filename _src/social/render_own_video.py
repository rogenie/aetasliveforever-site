#!/usr/bin/env python3
"""ÆTAS editor for Rogenie's own filmed videos.

Usage: python3 render_own_video.py IN.mp4 OUT.mp4 bed.mp3 "HOOK LINE 1" "HOOK LINE 2" words.json [fonts_dir]
- words.json = [{"w": "word", "s": start_sec, "e": end_sec}, ...] (faster-whisper word timestamps; [] = no captions)
- Output: 1080x1920 H.264/AAC. Adds the 2-line hook (top third, first 3.2 s), 3-word captions,
  a small ÆTAS tag, and the music bed quiet under her voice (ducked while she speaks), loudness -14 LUFS.
"""
import json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
CREAM = (255, 249, 246, 255)
ROSE = (240, 196, 186, 255)
BOX = (74, 43, 59, 205)


def F(fd, name, size):
    return ImageFont.truetype(os.path.join(fd, name), size)


def box_text(path, lines, fd, name, size, y_center, upper=False):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lines = [(t.upper() if upper else t, c) for t, c in lines]
    f = F(fd, name, size)
    ws = [d.textlength(t, font=f) for t, _ in lines]
    while max(ws) > W - 120 and size > 40:
        size -= 4
        f = F(fd, name, size)
        ws = [d.textlength(t, font=f) for t, _ in lines]
    lh = int(size * 1.25)
    top = int(y_center - lh * len(lines) / 2)
    pad = 24
    d.rounded_rectangle((int((W - max(ws)) / 2) - pad, top - pad, int((W + max(ws)) / 2) + pad, top + lh * len(lines) + pad // 2),
                        radius=20, fill=BOX)
    for i, (t, c) in enumerate(lines):
        d.text(((W - ws[i]) / 2, top + i * lh), t, font=f, fill=c)
    img.save(path)


def tag_png(path, fd):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = F(fd, "lora-latin-600-normal.ttf", 40)
    t = "ÆTAS"
    x = W - 64 - d.textlength(t, font=f)
    d.rounded_rectangle((x - 18, H - 268, W - 46, H - 206), radius=14, fill=(110, 47, 76, 190))
    d.text((x, H - 262), t, font=f, fill=CREAM)
    img.save(path)


def chunks(words, n=3):
    out, cur = [], []
    for w in words:
        cur.append(w)
        end_sentence = w["w"].strip().endswith((".", "?", "!"))
        if len(cur) == n or end_sentence:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    res = []
    for i, c in enumerate(out):
        s = c[0]["s"]
        e = out[i + 1][0]["s"] if i + 1 < len(out) and out[i + 1][0]["s"] - c[-1]["e"] < 0.6 else c[-1]["e"] + 0.15
        res.append((" ".join(x["w"].strip() for x in c), s, e))
    return res


def main():
    inp, outp, bed, h1, h2, wj = sys.argv[1:7]
    fd = sys.argv[7] if len(sys.argv) > 7 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
    words = json.load(open(wj, encoding="utf-8")) if wj and os.path.exists(wj) else []
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", inp]).decode().strip())
    tmp = tempfile.mkdtemp()
    layers = []
    p = os.path.join(tmp, "hook.png")
    box_text(p, [(h1, CREAM), (h2, ROSE)], fd, "lora-latin-600-normal.ttf", 84, H * 0.24, upper=True)
    layers.append((p, 0.0, min(3.2, dur)))
    p = os.path.join(tmp, "tag.png")
    tag_png(p, fd)
    layers.append((p, 0.0, dur))
    for i, (t, s, e) in enumerate(chunks(words)):
        if s < 3.2:
            s = max(s, 3.2) if e > 3.2 else None
            if s is None:
                continue
        p = os.path.join(tmp, f"c{i}.png")
        box_text(p, [(t, CREAM)], fd, "inter-latin-600-normal.ttf", 64, H * 0.70, upper=True)
        layers.append((p, s, min(e, dur)))

    has_audio = bool(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", inp]).strip())
    cmd = ["ffmpeg", "-y", "-i", inp]
    for lp, _, _ in layers:
        cmd += ["-loop", "1", "-t", f"{dur:.3f}", "-i", lp]
    cmd += ["-stream_loop", "-1", "-i", bed]
    fc = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps=30[v0]"
    last = "v0"
    for k, (_, s, e) in enumerate(layers, start=1):
        fc += f";[{k}:v]format=rgba[l{k}];[{last}][l{k}]overlay=0:0:enable='between(t,{s:.2f},{e:.2f})'[v{k}]"
        last = f"v{k}"
    bi = len(layers) + 1
    fc += f";[{bi}:a]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,volume=0.22,afade=t=out:st={max(dur - 1.0, 0):.2f}:d=1[bed]"
    if has_audio:
        fc += ";[0:a]asplit=2[voice][sc];[bed][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck]"
        fc += ";[voice][duck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]"
    else:
        fc += ";[bed]loudnorm=I=-14:TP=-1.5:LRA=11[a]"
    cmd += ["-filter_complex", fc, "-map", f"[{last}]", "-map", "[a]", "-t", f"{dur:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", outp]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(outp)


if __name__ == "__main__":
    main()
