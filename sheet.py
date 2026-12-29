import glob, os
from PIL import Image, ImageDraw
files = sorted(glob.glob("out/*.png"))
W, H = 480, 270
sheet = Image.new("RGB", (W * 4, H * ((len(files) + 3) // 4)), "black")
for i, f in enumerate(files):
    name = os.path.basename(f)[:-4]
    t = open(f[:-4] + ".txt").read() if os.path.exists(f[:-4] + ".txt") else "?"
    im = Image.open(f).convert("RGB").resize((W, H))
    d = ImageDraw.Draw(im); d.rectangle((0, 0, 190, 18), fill="black"); d.text((5, 4), f"{name}  {t}s", fill="white")
    sheet.paste(im, ((i % 4) * W, (i // 4) * H))
sheet.save("sheet.jpg", quality=90)
