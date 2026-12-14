"""Render captured terminal output to a PNG (used for docs/screenshots).

Usage: python3 scripts/render_terminal.py "<command shown in prompt>" input.txt output.png
"""
import sys

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def main():
    cmd, src, dst = sys.argv[1:4]
    lines = ["$ " + cmd] + open(src, encoding="utf-8").read().rstrip("\n").split("\n")
    font = ImageFont.truetype(FONT, 15)
    lh, pad = 21, 18
    w = max(int(font.getlength(l)) for l in lines) + pad * 2
    h = len(lines) * lh + pad * 2 + 28
    img = Image.new("RGB", (max(w, 600), h), "#1e1e1e")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, img.width, 28], fill="#2d2d2d")
    for i, c in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        d.ellipse([12 + i * 20, 8, 24 + i * 20, 20], fill=c)
    y = 28 + pad
    for l in lines:
        color = "#d4d4d4"
        if l.startswith("$ "):
            color = "#4ec9b0"
        elif l.rstrip().endswith(" ok") or l.strip() == "OK" or "-> OK" in l:
            color = "#6a9955"
        elif "FAIL" in l or "Error" in l or "interrupted" in l or "killed" in l:
            color = "#ce9178"
        d.text((pad, y), l, font=font, fill=color)
        y += lh
    img.save(dst)


if __name__ == "__main__":
    main()
