import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parent
names = sys.argv[1:] or ["flicker_000325_a.png", "flicker_000325_b.png", "flicker_000325_c.png"]
images = {}
for name in names:
    with Image.open(ROOT / name) as source:
        images[name] = source.convert("RGB")
    image = images[name]
    w, h = image.size
    luma = image.convert("L")
    print("%s size=%dx%d" % (name, w, h))
    print("  column luma means, y=%d..%d:" % (h // 8, h * 7 // 8))
    values = []
    for x in range(0, min(w, 100), 4):
        cell = luma.crop((x, h // 8, min(x + 4, w), h * 7 // 8))
        values.append((x, ImageStat.Stat(cell).mean[0]))
    print("   ", " ".join("%d:%.1f" % item for item in values))


def best_shifts(left_name, right_name):
    left = images[left_name].convert("L")
    right = images[right_name].convert("L")
    w, h = left.size
    # A fixed central scene patch avoids the suspected left-edge artifact and letterboxing.
    x0, x1 = max(80, w // 5), min(w - 100, w * 4 // 5)
    y0, y1 = h // 5, h * 4 // 5
    reference = left.crop((x0, y0, x1, y1))
    results = []
    for dy in range(-6, 7):
        for dx in range(-80, 81):
            box = (x0 + dx, y0 + dy, x1 + dx, y1 + dy)
            if box[0] < 0 or box[1] < 0 or box[2] > w or box[3] > h:
                continue
            candidate = right.crop(box)
            mae = ImageStat.Stat(ImageChops.difference(reference, candidate)).mean[0]
            results.append((mae, dx, dy))
    results.sort()
    print("best shifts %s -> %s (right sample = left scene + dx,dy):" % (left_name, right_name))
    for mae, dx, dy in results[:8]:
        print("  dx=%3d dy=%2d MAE=%7.3f" % (dx, dy, mae))

for i in range(len(names)):
    for j in range(i + 1, len(names)):
        best_shifts(names[i], names[j])
