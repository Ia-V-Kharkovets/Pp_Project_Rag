"""Пилотный набор: первые три главы Pro Git (рус., CC BY-NC-SA 3.0), каждая в своём PDF.

python scripts/get_progit.py <путь к progit.pdf>
PDF книги: https://github.com/progit/progit2-ru/releases
"""
import sys
from pathlib import Path

from pypdf import PdfReader, PdfWriter

OUT = Path(__file__).resolve().parent.parent / "courses" / "pilot"
NAMES = ["01_Введение.pdf", "02_Основы_Git.pdf", "03_Ветвление_в_Git.pdf"]


def main(src):
    reader = PdfReader(src)
    # главы — закладки верхнего уровня, у которых есть вложенные разделы
    top = [it for it in reader.outline if not isinstance(it, list)]
    starts = [reader.get_destination_page_number(it) for it in top]
    titles = [it.title for it in top]
    first = next(i for i, t in enumerate(titles) if "Введение" in t)
    OUT.mkdir(parents=True, exist_ok=True)
    for n, name in enumerate(NAMES):
        a, b = starts[first + n], starts[first + n + 1]
        w = PdfWriter()
        for p in range(a, b):
            w.add_page(reader.pages[p])
        w.add_outline_item(titles[first + n], 0)
        w.write(OUT / name)
        print(f"{name}: {b - a} стр. ({titles[first + n]})")


if __name__ == "__main__":
    main(sys.argv[1])
