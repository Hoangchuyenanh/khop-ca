"""Render Khop-Ca-slides.html to PDF with the local Edge, and fail on layout overflow."""

import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "Khop-Ca-slides.html"
TARGET = HERE / "Khop-Ca-slides.pdf"

# Content must stay inside the side margins and above the source line, link bar and footer.
CHECK = """() => {
  const problems = [];
  const slides = [...document.querySelectorAll('.slide')];
  slides.forEach((slide, index) => {
    const page = slide.getBoundingClientRect();
    const reserved = [...slide.querySelectorAll(':scope > .source, :scope > .try, :scope > footer')];
    const floor = Math.min(page.bottom - 8, ...reserved.map(node => node.getBoundingClientRect().top));
    for (const node of slide.querySelectorAll('*')) {
      if (reserved.some(area => area === node || area.contains(node))) continue;
      const box = node.getBoundingClientRect();
      if (!box.width || !box.height) continue;
      const label = `slide ${index + 1}: <${node.tagName.toLowerCase()} class="${node.className}"> "${node.textContent.trim().slice(0, 50)}"`;
      if (box.bottom > floor - 3) problems.push(`${label} reaches ${Math.round(box.bottom - page.top)}px, limit ${Math.round(floor - page.top)}px`);
      if (box.left < page.left + 30 || box.right > page.right - 30) problems.push(`${label} breaks the side margin`);
      if (node.clientWidth && node.scrollWidth > node.clientWidth + 1) problems.push(`${label} overflows horizontally`);
    }
    const line = slide.querySelector(':scope > .source');
    const under = slide.querySelector(':scope > footer');
    if (line && under && line.getBoundingClientRect().bottom > under.getBoundingClientRect().top) problems.push(`slide ${index + 1}: source overlaps footer`);
  });
  for (const image of document.images) if (!image.complete || !image.naturalWidth) problems.push(`missing image ${image.src}`);
  const gaps = slides.map(slide => {
    const reserved = [...slide.querySelectorAll(':scope > .source, :scope > .try, :scope > footer')];
    const floor = Math.min(...reserved.map(node => node.getBoundingClientRect().top));
    const bottoms = [...slide.querySelectorAll('*')].filter(node => !reserved.some(area => area === node || area.contains(node))).map(node => node.getBoundingClientRect().bottom);
    return Math.round(floor - Math.max(...bottoms));
  });
  return { count: slides.length, problems, gaps };
}"""


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.emulate_media(media="print")
        page.goto(SOURCE.as_uri(), wait_until="load")
        page.evaluate("document.fonts.ready")
        report = page.evaluate(CHECK)
        page.pdf(path=str(TARGET), prefer_css_page_size=True, print_background=True)
        browser.close()
    pages = len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", TARGET.read_bytes()))
    print(f"slides {report['count']}, pdf pages {pages}, bytes {TARGET.stat().st_size}")
    print(f"free space above bottom block per slide (px): {report['gaps']}")
    for problem in report["problems"]:
        print(problem)
    if report["problems"] or pages != report["count"] or pages > 10:
        raise SystemExit("Layout check failed")


if __name__ == "__main__":
    main()
