#!/usr/bin/env python3
"""ÆTAS carousel renderer.

Usage: python3 render_carousel.py spec.json
spec.json = {"out_dir": "...", "fonts": "<dir with the .ttf files, default: ./fonts>",
             "slides": [ {"headline": "...", "emphasis": ["word", ...], "fact": "...",
                          "image": "local.png or empty (empty = designed text slide, no photo)",
                          "source": "optional short source line", "kicker": "optional small line above the hook"}, ... ]}
Slide 1 = hook (full-bleed image, white headline). Last slide = call to action (plum, no image).
Middle slides = image on top, cream panel with headline + fact.
Writes slide_01.jpg ... slide_NN.jpg (1080x1350, JPEG).
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1350
PLUM = (110, 47, 76)
DEEP = (74, 43, 59)
ROSE = (192, 132, 120)
GOLD = (180, 147, 94)
CREAM = (255, 249, 246)
BLUSH = (246, 230, 234)
WHITE = (255, 255, 255)


def font(d, name, size):
    return ImageFont.truetype(os.path.join(d, name), size)


def cover(img, w, h):
    iw, ih = img.size
    s = max(w / iw, h / ih)
    img = img.resize((int(iw * s) + 1, int(ih * s) + 1), Image.LANCZOS)
    l, t = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((l, t, l + w, t + h))


def wrap(draw, words, fnt, maxw):
    lines, cur = [], []
    for w in words:
        test = " ".join([x for x, _ in cur] + [w[0]])
        if cur and draw.textlength(test, font=fnt) > maxw:
            lines.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(cur)
    return lines


def rich(draw, xy, text, emphasis, fnt, color, ecolor, maxw, gap=1.18, align="left"):
    """Draw text with emphasised words; returns bottom y."""
    emph = {e.lower().strip(".,!?:;") for e in emphasis}
    words = [(w, w.lower().strip(".,!?:;'\"") in emph) for w in text.split()]
    x0, y = xy
    lh = int(fnt.size * gap)
    for line in wrap(draw, words, fnt, maxw):
        s = " ".join(w for w, _ in line)
        x = x0 if align == "left" else x0 + (maxw - draw.textlength(s, font=fnt)) / 2
        for i, (w, e) in enumerate(line):
            t = w + (" " if i < len(line) - 1 else "")
            draw.text((x, y), t, font=fnt, fill=ecolor if e else color)
            x += draw.textlength(t, font=fnt)
        y += lh
    return y


def fit(draw, text, fd, name, maxw, maxh, start, minimum, gap=1.18):
    size = start
    while size > minimum:
        f = font(fd, name, size)
        lines = wrap(draw, [(w, False) for w in text.split()], f, maxw)
        if len(lines) * size * gap <= maxh:
            return f
        size -= 4
    return font(fd, name, minimum)


def plain(draw, xy, text, fnt, color, maxw, gap=1.4):
    x, y = xy
    for line in wrap(draw, [(w, False) for w in text.split()], fnt, maxw):
        draw.text((x, y), " ".join(w for w, _ in line), font=fnt, fill=color)
        y += int(fnt.size * gap)
    return y


def dots(draw, i, n, y, on=PLUM, off=(214, 190, 196)):
    r, g = 7, 26
    x = W / 2 - (n - 1) * g / 2
    for k in range(n):
        draw.ellipse((x + k * g - r, y - r, x + k * g + r, y + r), fill=on if k == i else off)


def brand(draw, fd, xy, color):
    draw.text(xy, "ÆTAS", font=font(fd, "lora-latin-600-normal.ttf", 40), fill=color)


def load_img(path):
    if path and os.path.exists(path):
        return Image.open(path).convert("RGB")
    g = Image.new("RGB", (W, H), BLUSH)
    return g


def has_img(s):
    return bool(s.get("image")) and os.path.exists(s["image"])


def hook_text(s, fd, n):
    img = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(img)
    for r in range(4):
        d.ellipse((W - 560 - r * 70, -380 - r * 70, W + 240 + r * 70, 420 + r * 70), outline=(236, 214, 220), width=4)
    d.rectangle((0, H - 22, W, H), fill=PLUM)
    brand(d, fd, (64, 64), PLUM)
    kick = s.get("kicker") or "What the research shows"
    d.text((64, 300), kick.upper(), font=font(fd, "inter-latin-600-normal.ttf", 30), fill=ROSE)
    d.line((64, 352, 184, 352), fill=ROSE, width=5)
    f = fit(d, s["headline"], fd, "lora-latin-600-normal.ttf", W - 128, 640, 104, 60, 1.1)
    rich(d, (64, 400), s["headline"], s.get("emphasis", []), f, PLUM, ROSE, W - 128, 1.1)
    d.text((64, H - 120), "Swipe for the evidence", font=font(fd, "inter-latin-600-normal.ttf", 34), fill=DEEP)
    return img


def middle_text(s, fd, i, n):
    bg = CREAM if i % 2 else BLUSH
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    brand(d, fd, (64, 64), PLUM)
    d.text((64, 170), f"{i:02d}", font=font(fd, "lora-latin-500-italic.ttf", 200), fill=ROSE)
    d.line((64, 430, 184, 430), fill=ROSE, width=5)
    hf = fit(d, s["headline"], fd, "lora-latin-600-normal.ttf", W - 128, 330, 80, 48, 1.14)
    y = rich(d, (64, 470), s["headline"], s.get("emphasis", []), hf, PLUM, ROSE, W - 128, 1.14)
    ff = fit(d, s.get("fact", ""), fd, "inter-latin-400-normal.ttf", W - 128, H - y - 200, 42, 28, 1.42)
    plain(d, (64, y + 34), s.get("fact", ""), ff, DEEP, W - 128, 1.42)
    if s.get("source"):
        d.text((64, H - 124), "Source: " + s["source"][:72], font=font(fd, "inter-latin-400-normal.ttf", 26), fill=(150, 120, 130))
    dots(d, i, n, H - 56)
    return img


def hook(s, fd, n):
    if not has_img(s):
        return hook_text(s, fd, n)
    img = cover(load_img(s.get("image")), W, H)
    grad = Image.new("L", (1, H))
    for y in range(H):
        grad.putpixel((0, y), int(max(0, (y - H * 0.35) / (H * 0.65)) ** 1.2 * 235))
    shade = Image.new("RGB", (W, H), DEEP)
    img = Image.composite(shade, img, grad.resize((W, H)))
    d = ImageDraw.Draw(img)
    brand(d, fd, (64, 56), WHITE)
    f = fit(d, s["headline"], fd, "lora-latin-600-normal.ttf", W - 128, 520, 96, 56, 1.12)
    lines = wrap(d, [(w, False) for w in s["headline"].split()], f, W - 128)
    top = H - 150 - int(len(lines) * f.size * 1.12)
    d.line((64, top - 36, 184, top - 36), fill=ROSE, width=5)
    rich(d, (64, top), s["headline"], s.get("emphasis", []), f, WHITE, (240, 196, 186), W - 128, 1.12)
    d.text((64, H - 100), "Swipe for the evidence", font=font(fd, "inter-latin-600-normal.ttf", 34), fill=(240, 220, 226))
    return img


def middle(s, fd, i, n):
    if not has_img(s):
        return middle_text(s, fd, i, n)
    img = Image.new("RGB", (W, H), CREAM)
    ph = int(H * 0.5)
    img.paste(cover(load_img(s.get("image")), W, ph), (0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, ph, W, ph + 8), fill=ROSE)
    d.text((64, ph + 44), f"{i:02d}", font=font(fd, "lora-latin-500-italic.ttf", 44), fill=ROSE)
    hf = fit(d, s["headline"], fd, "lora-latin-600-normal.ttf", W - 128, 250, 66, 42)
    y = rich(d, (64, ph + 104), s["headline"], s.get("emphasis", []), hf, PLUM, ROSE, W - 128)
    ff = fit(d, s.get("fact", ""), fd, "inter-latin-400-normal.ttf", W - 128, H - y - 150, 36, 26, 1.4)
    y = plain(d, (64, y + 20), s.get("fact", ""), ff, DEEP, W - 128)
    if s.get("source"):
        d.text((64, H - 118), s["source"][:80], font=font(fd, "inter-latin-400-normal.ttf", 24), fill=(150, 120, 130))
    brand(d, fd, (W - 200, H - 82), PLUM)
    dots(d, i, n, H - 56)
    return img


def cta(s, fd, n):
    img = Image.new("RGB", (W, H), PLUM)
    d = ImageDraw.Draw(img)
    for r in range(3):
        d.ellipse((W - 420 - r * 60, -260 - r * 60, W + 220 + r * 60, 380 + r * 60), outline=(132, 70, 98), width=3)
    brand(d, fd, (64, 64), CREAM)
    hf = fit(d, s["headline"], fd, "lora-latin-600-normal.ttf", W - 128, 420, 84, 52, 1.12)
    y = rich(d, (64, 380), s["headline"], s.get("emphasis", []), hf, CREAM, (240, 196, 186), W - 128, 1.12)
    d.line((64, y + 30, 184, y + 30), fill=ROSE, width=5)
    y = plain(d, (64, y + 70), s.get("fact", ""), font(fd, "inter-latin-400-normal.ttf", 36), (246, 230, 234), W - 128)
    d.text((64, H - 190), "aetasliveforever.com", font=font(fd, "inter-latin-600-normal.ttf", 40), fill=WHITE)
    d.text((64, H - 132), "Proof, not promises.", font=font(fd, "lora-latin-500-italic.ttf", 36), fill=(240, 196, 186))
    dots(d, n - 1, n, H - 56, on=CREAM, off=(150, 95, 120))
    return img


def main():
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    fd = spec.get("fonts") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
    out = spec["out_dir"]
    os.makedirs(out, exist_ok=True)
    slides = spec["slides"]
    n = len(slides)
    for i, s in enumerate(slides):
        if i == 0:
            img = hook(s, fd, n)
        elif i == n - 1:
            img = cta(s, fd, n)
        else:
            img = middle(s, fd, i, n)
        p = os.path.join(out, f"slide_{i + 1:02d}.jpg")
        img.save(p, "JPEG", quality=90)
        print(p)


if __name__ == "__main__":
    main()
