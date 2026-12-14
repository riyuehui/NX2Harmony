import sys
from collections import deque
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parent
NAMES = sys.argv[1:] or ["blob_002273.png", "blob_002275.png"]


def region_stats(image, grid=8):
    w, h = image.size
    rgb = image.convert("RGB")
    luma = rgb.convert("L")
    print(f"{image.filename}: {w}x{h}, mean={ImageStat.Stat(luma).mean[0]:.3f}")
    mean_grid = []
    white_grid = []
    white_mask = bytearray(w * h)
    pixels = rgb.tobytes()
    white_count = 0
    min_x, min_y, max_x, max_y = w, h, -1, -1
    for y in range(h):
        row = y * w
        for x in range(w):
            p = (row + x) * 3
            if pixels[p] >= 235 and pixels[p + 1] >= 235 and pixels[p + 2] >= 235:
                white_mask[row + x] = 1
                white_count += 1
                min_x = min(min_x, x)
                min_y = min(min_y, y)
                max_x = max(max_x, x)
                max_y = max(max_y, y)
    print(f"  near-white={white_count}/{w*h} ({white_count*100.0/(w*h):.3f}%)")
    if max_x >= 0:
        print(f"  near-white bbox=({min_x},{min_y})-({max_x},{max_y}), normalized=({min_x/w:.4f},{min_y/h:.4f})-({(max_x+1)/w:.4f},{(max_y+1)/h:.4f})")
    for gy in range(grid):
        mean_row = []
        white_row = []
        y0, y1 = gy * h // grid, (gy + 1) * h // grid
        for gx in range(grid):
            x0, x1 = gx * w // grid, (gx + 1) * w // grid
            mean_row.append(ImageStat.Stat(luma.crop((x0, y0, x1, y1))).mean[0])
            count = 0
            for y in range(y0, y1):
                count += sum(white_mask[y*w+x0:y*w+x1])
            white_row.append(count * 100.0 / ((x1-x0)*(y1-y0)))
        mean_grid.append(mean_row)
        white_grid.append(white_row)
    print("  8x8 luma:")
    for row in mean_grid:
        print("   ", " ".join(f"{v:6.1f}" for v in row))
    print("  8x8 near-white %:")
    for row in white_grid:
        print("   ", " ".join(f"{v:6.2f}" for v in row))
    components(mask=white_mask, w=w, h=h)


def components(mask, w, h):
    seen = bytearray(w * h)
    largest = []
    for start, value in enumerate(mask):
        if not value or seen[start]:
            continue
        seen[start] = 1
        queue = deque([start])
        count = 0
        min_x, min_y, max_x, max_y = w, h, -1, -1
        while queue:
            pos = queue.popleft()
            y, x = divmod(pos, w)
            count += 1
            min_x = min(min_x, x)
            min_y = min(min_y, y)
            max_x = max(max_x, x)
            max_y = max(max_y, y)
            for dy in (-1, 0, 1):
                ny = y + dy
                if ny < 0 or ny >= h:
                    continue
                for dx in (-1, 0, 1):
                    nx = x + dx
                    if nx < 0 or nx >= w or (dx == 0 and dy == 0):
                        continue
                    nxt = ny*w + nx
                    if mask[nxt] and not seen[nxt]:
                        seen[nxt] = 1
                        queue.append(nxt)
        if count >= 4:
            largest.append((count, (min_x, min_y, max_x, max_y)))
    largest.sort(reverse=True)
    print(f"  components>=4px={len(largest)}; largest (pixels, bbox):")
    for count, box in largest[:8]:
        print(f"    {count} ({box[0]},{box[1]})-({box[2]},{box[3]})")


def compare(left_name, right_name):
    with Image.open(ROOT / left_name) as left_src, Image.open(ROOT / right_name) as right_src:
        left = left_src.convert("RGB")
        right = right_src.convert("RGB")
    if left.size != right.size:
        print(f"compare {left_name} -> {right_name}: size differs")
        return
    diff = ImageChops.difference(left, right).convert("L")
    stat = ImageStat.Stat(diff)
    threshold = diff.point(lambda value: 255 if value >= 20 else 0)
    print(f"compare {left_name} -> {right_name}: MAE={stat.mean[0]:.3f}, diff>=20 bbox={threshold.getbbox()}")
    w, h = diff.size
    for gy in range(8):
        row = []
        for gx in range(8):
            cell = diff.crop((gx*w//8, gy*h//8, (gx+1)*w//8, (gy+1)*h//8))
            row.append(ImageStat.Stat(cell).mean[0])
        print("   ", " ".join(f"{v:6.1f}" for v in row))


for name in NAMES:
    with Image.open(ROOT / name) as source:
        source.load()
        region_stats(source)

if len(NAMES) == 3:
    compare(NAMES[0], NAMES[1])
    compare(NAMES[2], NAMES[1])
    compare(NAMES[0], NAMES[2])
