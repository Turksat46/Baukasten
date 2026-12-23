"""Zeichnet die Beispielfotos für „Störungswissen“: python beispiele/werk/bilder/zeichnen_welle3.py (braucht Pillow)."""
import math

from PIL import ImageDraw

from zeichnen import background, label, mark, metal, save


def schraubernuss():
    img = background(31, (66, 74, 84))
    d = ImageDraw.Draw(img)
    metal(d, (90, 240, 330, 340))
    d.ellipse([310, 130, 630, 450], fill=(176, 180, 186), outline=(110, 114, 120), width=5)
    ecken = [(470 + 92 * math.cos(math.radians(60 * i + 8)), 290 + 92 * math.sin(math.radians(60 * i + 8))) for i in range(6)]
    d.polygon(ecken, fill=(34, 37, 42), outline=(90, 94, 100))
    for x, y in ecken[:3]:  # rund geschlagene Kanten
        d.ellipse([x - 20, y - 20, x + 20, y + 20], fill=(34, 37, 42))
    mark(d, ecken[0], 34, "Kante rund")
    label(img, "Schraubernuss SW 13 · Kanten verschlissen")
    save(img, "schraubernuss.jpg")


def lichtgitter():
    img = background(32, (58, 64, 62))
    d = ImageDraw.Draw(img)
    for x in (170, 560):
        d.rounded_rectangle([x, 90, x + 70, 480], 12, fill=(224, 190, 40), outline=(120, 100, 20), width=4)
        d.rectangle([x + 22, 115, x + 48, 455], fill=(40, 24, 28))
    for i in range(9):
        y = 135 + i * 37
        d.line([(240, y), (560, y)], fill=(200, 60, 60) if i not in (4, 5) else (92, 70, 70), width=3)
    d.ellipse([545, 268, 640, 350], fill=(104, 98, 84))
    mark(d, (592, 308), 52, "verschmutzt")
    label(img, "Lichtgitter · Empfänger verschmutzt")
    save(img, "lichtgitter.jpg")


if __name__ == "__main__":
    schraubernuss()
    lichtgitter()
