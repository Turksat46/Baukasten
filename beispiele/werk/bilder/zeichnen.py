"""Zeichnet die Beispielfotos der Shopfloor-Apps (Fehlerteile, Fahrzeug-Tagescheck).

    python beispiele/werk/bilder/zeichnen.py      (braucht Pillow, nur zum Neuzeichnen)

Die Bilder sind schematische Zeichnungen, keine echten Fotos; unten steht „Beispielbild“.
"""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent
W, H = 800, 600


def font(size):
    for name in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def background(seed, tone=(70, 78, 86)):
    rnd = random.Random(seed)
    img = Image.new("RGB", (W, H), tone)
    d = ImageDraw.Draw(img)
    for _ in range(4000):  # Struktur einer Werkbank
        x, y = rnd.randrange(W), rnd.randrange(H)
        c = rnd.randint(-14, 14)
        d.point((x, y), fill=tuple(max(0, min(255, v + c)) for v in tone))
    return img.filter(ImageFilter.GaussianBlur(1.2))


def metal(d, box, teeth=0, vertical=False):
    x0, y0, x1, y1 = box
    steps = (x1 - x0) if vertical else (y1 - y0)
    for i in range(steps):
        t = i / max(steps - 1, 1)
        v = int(150 + 90 * (1 - abs(t - 0.35) * 2.2))
        v = max(110, min(235, v))
        if vertical:
            d.line([(x0 + i, y0), (x0 + i, y1)], fill=(v, v, v + 6))
        else:
            d.line([(x0, y0 + i), (x1, y0 + i)], fill=(v, v, v + 6))
    if teeth:
        step = (x1 - x0) // teeth
        for k in range(teeth):
            tx = x0 + k * step
            d.polygon([(tx, y0), (tx + step // 2, y0 - 18), (tx + step, y0)], fill=(185, 188, 194), outline=(120, 120, 126))


def mark(d, center, r, text):
    cx, cy = center
    for w in range(6):
        d.ellipse([cx - r - w, cy - r - w, cx + r + w, cy + r + w], outline=(220, 30, 30))
    d.text((cx + r + 14, cy - r - 10), text, fill=(255, 235, 59), font=font(30))


def label(img, text):
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - 46, W, H], fill=(20, 20, 24))
    d.text((16, H - 38), text, fill=(240, 240, 240), font=font(24))
    d.text((W - 190, H - 38), "Beispielbild", fill=(160, 160, 160), font=font(22))


def save(img, name):
    img.save(OUT / name, "JPEG", quality=72, optimize=True)


def zahnstange_riss():
    img = background(1)
    d = ImageDraw.Draw(img)
    metal(d, (60, 260, 740, 340), teeth=22)
    d.line([(430, 262), (452, 300), (441, 338)], fill=(40, 30, 30), width=3)
    mark(d, (442, 300), 46, "Riss Verzahnung")
    label(img, "Zahnstange · Riss im Zahngrund")
    save(img, "zahnstange-riss.jpg")


def ritzel_schlag():
    img = background(2)
    d = ImageDraw.Draw(img)
    cx, cy = 400, 280
    for k in range(18):
        import math
        a = k * 2 * math.pi / 18
        d.polygon([(cx + 150 * math.cos(a - .12), cy + 150 * math.sin(a - .12)),
                   (cx + 185 * math.cos(a), cy + 185 * math.sin(a)),
                   (cx + 150 * math.cos(a + .12), cy + 150 * math.sin(a + .12))], fill=(190, 192, 198))
    d.ellipse([cx - 155, cy - 155, cx + 155, cy + 155], fill=(176, 178, 184), outline=(120, 120, 126), width=3)
    d.ellipse([cx - 50, cy - 50, cx + 50, cy + 50], fill=(60, 64, 70))
    d.polygon([(cx + 120, cy - 100), (cx + 150, cy - 70), (cx + 112, cy - 60)], fill=(110, 100, 96))
    mark(d, (cx + 128, cy - 78), 40, "Schlagstelle")
    label(img, "Ritzel · Schlagstelle an der Flanke")
    save(img, "ritzel-schlag.jpg")


def gehaeuse_lunker():
    img = background(3, (64, 70, 60))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([140, 130, 660, 440], 40, fill=(168, 170, 166), outline=(110, 110, 106), width=4)
    d.ellipse([300, 210, 500, 370], fill=(130, 132, 128), outline=(95, 95, 92), width=4)
    for x, y in ((560, 180), (575, 192), (566, 205)):
        d.ellipse([x - 7, y - 6, x + 7, y + 6], fill=(70, 70, 70))
    mark(d, (568, 192), 38, "Lunker")
    label(img, "Lenkgetriebegehäuse · Lunker an der Dichtfläche")
    save(img, "gehaeuse-lunker.jpg")


def stecker_pin():
    img = background(4, (52, 56, 66))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([230, 170, 570, 420], 20, fill=(30, 32, 36), outline=(90, 90, 96), width=4)
    for i in range(6):
        x = 270 + i * 50
        top = 230 if i != 3 else 262
        d.rectangle([x, top, x + 14, 360], fill=(214, 182, 92))
    d.line([(420, 262), (440, 240)], fill=(214, 182, 92), width=10)
    mark(d, (428, 255), 40, "Pin verbogen")
    label(img, "Servoeinheit · Steckerpin verbogen")
    save(img, "stecker-pin.jpg")


def stapler_gabel():
    img = background(5, (90, 92, 96))
    d = ImageDraw.Draw(img)
    d.rectangle([120, 120, 170, 470], fill=(40, 40, 44))
    d.rectangle([170, 380, 690, 410], fill=(60, 60, 64))
    d.polygon([(170, 300), (690, 330), (690, 350), (170, 330)], fill=(60, 60, 64))
    d.line([(560, 335), (600, 352)], fill=(200, 60, 40), width=4)
    mark(d, (585, 345), 42, "Gabel verbogen")
    label(img, "Stapler · Gabelzinke verbogen")
    save(img, "stapler-gabel.jpg")


def routenzug_reifen():
    img = background(6, (96, 96, 92))
    d = ImageDraw.Draw(img)
    d.ellipse([230, 140, 570, 480], fill=(28, 28, 30))
    d.ellipse([320, 230, 480, 390], fill=(150, 152, 156))
    d.arc([230, 140, 570, 480], 300, 340, fill=(130, 130, 130), width=12)
    mark(d, (520, 220), 44, "Reifen abgefahren")
    label(img, "Routenzug · Lauffläche abgefahren")
    save(img, "routenzug-reifen.jpg")


if __name__ == "__main__":
    for fn in (zahnstange_riss, ritzel_schlag, gehaeuse_lunker, stecker_pin, stapler_gabel, routenzug_reifen):
        fn()
    print("6 Bilder gezeichnet")
