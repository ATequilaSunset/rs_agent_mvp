"""Embed each unchanged retained vis card into a fresh, well-formed PDF."""
import json
from pathlib import Path
import sys

from PIL import Image
from reportlab.pdfgen import canvas


def main():
    folder = Path(sys.argv[1]).resolve()
    output = Path(sys.argv[2]).resolve()
    rows = json.loads((folder / 'atlas_samples.json').read_text())['samples']
    document = canvas.Canvas(str(output), pagesize=(900, 700), pageCompression=1)
    document.setTitle('ThinkGeo RGB | Current retained question cards')
    document.setAuthor('ThinkGeo RGB subset')
    for row in rows:
        card = (folder / row['visualization_file']).resolve(strict=True)
        assert card.is_relative_to(folder / 'vis')
        with Image.open(card) as image:
            width, height = image.size
        page_width, page_height = 900, 900 * height / width
        document.setPageSize((page_width, page_height))
        document.drawImage(str(card), 0, 0, width=page_width, height=page_height, mask='auto')
        document.showPage()
    document.save()
    print('ATLAS_REBUILT_FROM_UNCHANGED_VIS', len(rows), flush=True)


if __name__ == '__main__':
    main()
