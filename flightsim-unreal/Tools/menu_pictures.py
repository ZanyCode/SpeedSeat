"""Pictures the menu and the loading screen show, taken from the game itself. Run again when the vehicles or the island look different:

    python Tools/menu_pictures.py            # start the game, take them, write Content/Data/menu and Content/Splash
    python Tools/menu_pictures.py --convert  # only convert the pictures of the last run

The camera is the one of the menu (Source/SpeedSeatFlight/MenuScene.cpp), so a picture and the live view match.
"""
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
AGENT = os.environ.setdefault("SSF_AGENT", "hud")
SHOTS = os.path.join(PROJECT, "Saved", "Overhaul", "user", AGENT, "Saved", "Screenshots")
OUT = os.path.join(PROJECT, "Content", "Data", "menu")
SPLASH = os.path.join(PROJECT, "Content", "Splash")
CRAFTS = ("cessna", "eurofighter", "modellflugzeug", "jeep", "zufuss")


def main():
    if "--convert" not in sys.argv:
        rc = subprocess.run([sys.executable, os.path.join(HERE, "dev", "ssf.py"), "run", "--gfx", "4", "--", "-menushots", "-menupics", "-time=9.5"]).returncode
        if rc:
            sys.exit(rc)
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(SPLASH, exist_ok=True)
    for c in CRAFTS:
        im = Image.open(os.path.join(SHOTS, f"vehicle_{c}.png")).convert("RGB")
        im.save(os.path.join(OUT, f"vehicle_{c}.jpg"), quality=88, optimize=True)
        # the small one on the card: the part right of the menu, where the vehicle is
        w, h = im.size
        cx, cy, cw = 0.68 * w, 0.49 * h, 0.60 * w
        ch = cw * 112 / 200
        im.crop([round(v) for v in (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)]).resize((400, 224), Image.LANCZOS).save(os.path.join(OUT, f"vehicle_{c}_s.jpg"), quality=88, optimize=True)
    im = Image.open(os.path.join(SHOTS, "loading.png")).convert("RGB")
    im.save(os.path.join(OUT, "loading.jpg"), quality=88, optimize=True)

    # before the window opens Windows shows this one
    s = im.resize((800, 450), Image.LANCZOS)
    dark = Image.new("L", (1, 450))
    dark.putdata([max(0, min(215, (y - 270) * 2)) for y in range(450)])
    s.paste((3, 8, 18), mask=dark.resize((800, 450)))
    d = ImageDraw.Draw(s)
    font = ImageFont.truetype(os.path.join(PROJECT, "Content", "Data", "fonts", "SairaSemiCondensed-SemiBold.ttf"), 34)
    d.text((36, 382), "SPEEDSEAT", font=font, fill="white")
    d.text((36 + d.textlength("SPEEDSEAT ", font=font), 382), "FLIGHT", font=font, fill=(255, 170, 48))
    s.save(os.path.join(SPLASH, "Splash.bmp"))
    print("written:", OUT, SPLASH)


if __name__ == "__main__":
    main()
