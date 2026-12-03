"""Faithfully trace the supplied two-color logo into SVG paths; never alter the source.

Asset maintenance only, independent of website runtime. Requires Pillow, NumPy,
and scikit-image. Run with the existing development Python environment:
python validation/restore_logo.py
"""
from pathlib import Path
import hashlib
import json
import numpy as np
from PIL import Image
from skimage.measure import approximate_polygon, find_contours, label, regionprops

ROOT = Path(__file__).resolve().parents[1]


def vector_path(mask):
    components = label(mask)
    cleaned = np.zeros_like(mask)
    for region in regionprops(components):
        if region.area >= 12:
            cleaned[components == region.label] = True
    paths = []
    for contour in find_contours(np.pad(cleaned, 1), .5):
        points = approximate_polygon(contour - 1, tolerance=.55)
        if len(points) >= 4:
            paths.append('M' + 'L'.join(f'{x:.2f},{y:.2f}' for y, x in points) + 'Z')
    return ''.join(paths)


def main():
    source = ROOT / 'qial_log0-768x478.jpg'
    pixels = np.asarray(Image.open(source).convert('RGB')).astype(float)
    r, g, b = pixels[..., 0], pixels[..., 1], pixels[..., 2]
    dark = (b > r * 1.18) & (b > g * 1.18) & (r < 135)
    navy = '#' + ''.join(f'{round(value):02x}' for value in np.median(pixels[dark], axis=0))
    paths = f'<path fill="{navy}" d="{vector_path(dark)}"/>'
    output = ROOT / 'frontend/public/branding'
    logo = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 768 478"><title>QIAL</title>{paths}</svg>\n'
    light_paths = paths.replace(navy, '#f4f3fc')
    light_logo = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 768 478"><title>QIAL</title>{light_paths}</svg>\n'
    q_mark = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 550 478"><title>QIAL Q</title><defs><clipPath id="q"><path d="M0 0H495V150H550V478H0Z"/></clipPath></defs><g clip-path="url(#q)">{light_paths}</g></svg>\n'
    (output / 'qial-db-logo-restored.svg').write_text(logo)
    (output / 'qial-db-logo-light.svg').write_text(light_logo)
    (output / 'qial-q-restored.svg').write_text(q_mark)
    (output / 'qial-q-favicon.svg').write_text(q_mark)
    report = {'source': source.name, 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'method': 'Conservative contour trace of the original logo silhouette; source background and raster shadows omitted. No generative reconstruction.', 'navy': navy, 'contour_tolerance_source_pixels': .55, 'limitation': 'Faithful trace of supplied raster; not the original designer vector master.'}
    destination = ROOT / 'artifacts/phase3/logo-restoration.json'
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
