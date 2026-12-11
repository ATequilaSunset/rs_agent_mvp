"""Render saved SAM3 masks with an external legend; no model calls or GT."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont


root = Path(__file__).resolve().parent
report = json.loads((root / "report.json").read_text())
with Image.open(report["image"]) as original:
    picture = original.convert("RGB")
colors = [(255, 70, 55), (0, 195, 220), (245, 185, 20), (170, 90, 255), (40, 200, 90)]
font_file = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
font = ImageFont.truetype(font_file, 17)
small = ImageFont.truetype(font_file, 15)
numbers = ImageFont.truetype(font_file, 16)
for index, instance in enumerate(report["instances"]):
    with np.load(instance["mask_path"], allow_pickle=False) as archive:
        mask = archive["mask"]
    assert mask.shape == (picture.height, picture.width)
    assert int(np.count_nonzero(mask)) == instance["area_px2"]
    alpha = Image.fromarray(mask.astype("uint8") * 255)
    layer = Image.new("RGB", picture.size, colors[index % len(colors)])
    picture = Image.composite(layer, picture, alpha.point(lambda value: 95 if value else 0))
    border = ImageChops.subtract(alpha, alpha.filter(ImageFilter.MinFilter(3)))
    picture = Image.composite(layer, picture, border)
draw = ImageDraw.Draw(picture)
for index, instance in enumerate(report["instances"]):
    draw.text(tuple(instance["center"]), str(index + 1), font=numbers, anchor="mm",
              fill="white", stroke_width=2, stroke_fill="black")

canvas = Image.new("RGB", (1120, 800), "white")
canvas.paste(picture, (0, 0))
draw = ImageDraw.Draw(canvas)
draw.line((800, 0, 800, 800), fill=(210, 215, 220), width=2)
draw.text((820, 20), "SAM3: storage tank", font=font, fill="black")
draw.text((820, 49), "5 retained predictions", font=small, fill=(70, 80, 90))
for index, instance in enumerate(report["instances"]):
    y = 98 + index * 104
    color = colors[index % len(colors)]
    draw.rectangle((820, y + 3, 834, y + 17), fill=color)
    draw.text((845, y), f"{index + 1}. {instance['id']}", font=font, fill="black")
    draw.text((845, y + 27), f"Area: {instance['area_px2']} px2", font=small, fill=(45, 55, 65))
    draw.text((845, y + 51), f"Score: {instance['confidence']:.4f}", font=small, fill=(45, 55, 65))
draw.text((820, 653), "Image: 800 x 800", font=small, fill=(70, 80, 90))
draw.text((820, 680), "Score threshold: 0.5", font=small, fill=(70, 80, 90))
draw.text((820, 707), "Mask threshold: 0.5", font=small, fill=(70, 80, 90))
draw.text((820, 750), "Saved predictions; no GT", font=small, fill=(70, 80, 90))
path = root / "vis_review.png"
canvas.save(path)
print(path)
