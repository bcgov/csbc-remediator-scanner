"""report.md -> report.pdf next to it. Local only: markdown-it-py + PyMuPDF Story (no browser, no network).

Usage: python3 tools/report_pdf.py ops/reports/<task>/report.md
"""
import sys
from pathlib import Path

from markdown_it import MarkdownIt

CSS = """
body { font-family: sans-serif; font-size: 10pt; color: #1a1a1a; }
h1 { color: #003366; font-size: 20pt; border-bottom: 3px solid #fcba19; }
h2 { color: #003366; font-size: 15pt; border-bottom: 1px solid #fcba19; }
h3 { color: #234075; font-size: 12pt; }
code, pre { font-family: monospace; font-size: 8.5pt; background-color: #f1f4f8; }
table { border-collapse: collapse; }
th { background-color: #003366; color: #ffffff; padding: 3px; }
td { border: 1px solid #c8d0da; padding: 3px; }
"""


def _load_pymupdf():
    """PyMuPDF is AGPL-3.0 and optional, so it is imported only when a PDF is requested."""
    try:
        import pymupdf
    except ImportError:
        raise SystemExit("PDF output needs PyMuPDF (AGPL-3.0), which is not installed. "
                         "Install it with: python3 -m pip install -r requirements-optional.txt") from None
    return pymupdf


def to_pdf(md_path: Path) -> Path:
    pymupdf = _load_pymupdf()
    html = MarkdownIt("commonmark", {"html": False}).enable("table").render(md_path.read_text(encoding="utf-8"))
    out = md_path.with_suffix(".pdf")
    story = pymupdf.Story(html=html, user_css=CSS)
    writer = pymupdf.DocumentWriter(str(out))
    page = pymupdf.paper_rect("a4")
    body = page + (45, 50, -45, -50)
    more = 1
    while more:
        dev = writer.begin_page(page)
        more, _ = story.place(body)
        story.draw(dev)
        writer.end_page()
    writer.close()
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].endswith(".md"):
        sys.exit(__doc__)
    print(to_pdf(Path(sys.argv[1])))
