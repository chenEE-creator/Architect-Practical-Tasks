"""Render a line range of a source file to a PNG with line numbers (for docs/screenshots).

Usage: python3 scripts/render_code.py <file> <first_line> <last_line> <output.png>
"""
import sys

from pygments import highlight
from pygments.formatters import ImageFormatter
from pygments.lexers import PythonLexer


def main():
    path, first, last, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")[first - 1:last]
    fmt = ImageFormatter(font_name="DejaVu Sans Mono", font_size=15, line_numbers=True,
                         line_number_start=first, style="monokai", image_pad=16,
                         line_number_bg="#272822", line_number_fg="#75715e")
    with open(out, "wb") as f:
        f.write(highlight("\n".join(lines) + "\n", PythonLexer(), fmt))
    print(f"{out}: {path} lines {first}-{last}")


if __name__ == "__main__":
    main()
