from pathlib import Path

from PIL import Image, ImageChops
from pypdf import PdfReader
import pypdfium2 as pdfium


ROOT = Path(__file__).resolve().parents[2]
STAGING = Path(__file__).with_name('verified_wireshark')
ORIGINAL = ROOT / 'document' / 'RUDP_Project_Report_Final.pdf'
RENDER = STAGING / 'word-render.pdf'


def render_page(doc, index, scale):
    with doc[index] as page:
        return page.render(scale=scale).to_pil().convert('RGB')


def review():
    old, new = pdfium.PdfDocument(ORIGINAL), pdfium.PdfDocument(RENDER)
    assert len(old) == 15 and len(new) == 17
    preview = Image.new('RGB', (1100, 4 * 391), '#e6e9ec')
    unchanged = []
    for i in range(len(new)):
        current = render_page(new, i, 1.8 if i >= 14 or i == 1 else 0.9)
        if i >= 14 or i == 1:
            current.save(STAGING / f'page-{i + 1:02}.png')
        if i < 14 and i != 1:
            previous = render_page(old, i, 0.9)
            if previous.size == current.size and ImageChops.difference(previous, current).getbbox() is None:
                unchanged.append(i + 1)
        if i < 14:
            current.thumbnail((268, 378))
            preview.paste(current, ((i % 4) * 275 + 4, (i // 4) * 391 + 4))
    preview.save(STAGING / 'pages-01-to-14.png')
    print(f'Pixel-identical pages outside of the Wireshark edit and its TOC entry: {unchanged}')
    output = PdfReader(RENDER)
    for i, tokens in {14: ('68656c6c6f', 'TAPA'), 15: ('515.151', '55535'), 16: ('501.045', 'F0A9')}.items():
        content = output.pages[i].extract_text()
        assert all(token in content for token in tokens), (i + 1, tokens)
        print(f'Page {i + 1}: {tokens}')


if __name__ == '__main__':
    review()
