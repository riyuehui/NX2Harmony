import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parent
NAMES = sys.argv[1:] or ["flash_003575.png", "flash_003581.png", "bright_003697.png"]
images = {}


def percentiles(image, percentages):
    histogram = image.histogram()
    total = image.width * image.height
    results = []
    for percentage in percentages:
        threshold = total * percentage / 100.0
        cumulative = 0
        for value in range(256):
            cumulative += histogram[value]
            if cumulative >= threshold:
                results.append(value)
                break
    return results


for name in NAMES:
    with Image.open(ROOT / name) as source:
        rgb = source.convert("RGB").resize((512, 512), Image.Resampling.BILINEAR)
    luma = rgb.convert("L")
    images[name] = luma
    rgb_stats = ImageStat.Stat(rgb)
    luma_stats = ImageStat.Stat(luma)
    histogram = luma.histogram()
    total = luma.width * luma.height
    print(name)
    print("  rgb mean:", [round(value, 2) for value in rgb_stats.mean])
    print("  luma mean/std:", round(luma_stats.mean[0], 2), round(luma_stats.stddev[0], 2))
    print("  luma percentiles:", percentiles(luma, [1, 5, 25, 50, 75, 95, 99]))
    print("  near-black/near-white %:", round(sum(histogram[:8]) * 100.0 / total, 2), round(sum(histogram[248:]) * 100.0 / total, 2))
    grid = list(luma.resize((4, 4), Image.Resampling.BILINEAR).getdata())
    print("  4x4 luma grid:")
    for row in range(4):
        print("   ", [round(value, 1) for value in grid[row * 4:(row + 1) * 4]])


def compare(left_name, right_name):
    left_image = images[left_name]
    right_image = images[right_name]
    left = list(left_image.getdata())
    right = list(right_image.getdata())
    count = len(left)
    left_mean = sum(left) / count
    right_mean = sum(right) / count
    covariance = sum((x - left_mean) * (y - right_mean) for x, y in zip(left, right))
    left_variance = sum((x - left_mean) ** 2 for x in left)
    right_variance = sum((y - right_mean) ** 2 for y in right)
    correlation = covariance / math.sqrt(left_variance * right_variance)
    slope = covariance / left_variance
    intercept = right_mean - slope * left_mean
    residual_rms = math.sqrt(sum((y - (slope * x + intercept)) ** 2 for x, y in zip(left, right)) / count)
    mae = ImageStat.Stat(ImageChops.difference(left_image, right_image)).mean[0]
    print(f"compare {left_name} -> {right_name}")
    print("  correlation:", round(correlation, 5))
    print("  linear fit slope/intercept:", round(slope, 4), round(intercept, 3))
    print("  MAE / fitted residual RMS:", round(mae, 3), round(residual_rms, 3))


compare(NAMES[0], NAMES[1])
compare(NAMES[0], NAMES[2])
compare(NAMES[1], NAMES[2])
