#!/usr/bin/env python3
"""Generate icon.ico / icon.png (simple speaker glyph)."""
from PIL import Image, ImageDraw

img = Image.new("RGBA", (256, 256), (47, 125, 246, 255))
d = ImageDraw.Draw(img)
d.polygon([(56, 104), (104, 104), (160, 56), (160, 200), (104, 152),
           (56, 152)], fill="white")
for r, w in ((36, 12), (62, 12)):
    d.arc([150 - r, 128 - r, 150 + r, 128 + r], start=-55, end=55,
          fill="white", width=w)
img.save("icon.png")
img.save("icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64),
                            (128, 128), (256, 256)])
print("icon.ico / icon.png written")
