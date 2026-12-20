"""Create labelled contact sheets for manual visible-animal review; no model inference."""
from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageOps


def sheets(settings: dict, rows: list[dict], name: str) -> list[dict]:
    """Write contact sheets and exact ID/SHA-1 sidecars; does not mark anything reviewed."""
    spec = settings['visual_review']
    root = Path(settings['root'])
    output = root/spec['directory']/name
    output.mkdir(parents=True, exist_ok=True)
    width, height = spec['tile_width'], spec['tile_height']
    columns, page_size = spec['columns'], spec['page_size']
    pages = []
    for start in range(0, len(rows), page_size):
        batch = rows[start:start+page_size]
        canvas = Image.new('RGB', (columns*width, ((len(batch)+columns-1)//columns)*height), 'white')
        draw = ImageDraw.Draw(canvas)
        for i, row in enumerate(batch):
            x, y = i%columns*width, i//columns*height
            with Image.open(root/row['filename']) as image:
                thumb = ImageOps.contain(ImageOps.exif_transpose(image).convert('RGB'), (width-4,height-38))
                canvas.paste(thumb,(x,y))
            draw.text((x+3,y+height-35), f"{i+1}: {row['record_id']}", fill='black')
            draw.text((x+3,y+height-19), row['species'], fill='black')
        path = output/f'{start//page_size+1:03d}.jpg'
        canvas.save(path, quality=92)
        pages.append({'sheet':str(path), 'photos':batch})
    (output/'pages.json').write_text(json.dumps(pages, indent=2))
    print(json.dumps({'sheets':len(pages),'photos':len(rows),'directory':str(output)}))
    return pages


def main() -> None:
    """Select the configured full-species and random-sample review, or explicit IDs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources', default='scripts/data/nilgiris_sources.yaml')
    parser.add_argument('--name', default='initial')
    parser.add_argument('--ids', type=Path)
    args = parser.parse_args()
    settings = yaml.safe_load(Path(args.sources).read_text())
    rows = json.loads((Path(settings['root'])/settings['manifest']).read_text())
    if args.ids:
        ids = set(json.loads(args.ids.read_text()))
        rows = [r for r in rows if r['record_id'] in ids]
    else:
        with Path(settings['reference']).open() as stream:
            taxa = list(csv.DictReader(stream))
        spec = settings['visual_review']
        full = {t['scientific_name'] for t in taxa if t['class'] in spec['full_classes']} | set(spec['full_species'])
        selected = []
        rng = random.Random(spec['seed'])
        for species in sorted({r['species'] for r in rows}):
            group = sorted([r for r in rows if r['species']==species],key=lambda r:r['record_id'])
            selected.extend(group if species in full else rng.sample(group,min(spec['sample_per_species'],len(group))))
        rows = selected
    sheets(settings, rows, args.name)


if __name__ == '__main__':
    main()
