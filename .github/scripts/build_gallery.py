"""Generate the gallery index and video posters, then copy the static website.
Run from the repository root: python .github/scripts/build_gallery.py --output _site
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from PIL import Image, ImageOps
from build_search import build_search

ROOT = Path(__file__).resolve().parents[2]
CATEGORIES = ('training', 'regatta', 'trip', 'sparta')
PHOTOS = {'.jpg', '.jpeg', '.png', '.webp'}
UTC = timezone.utc


def parse_date(value):
    if not value:
        return None
    value = str(value).strip().replace('\x00', '')
    # EXIF uses YYYY:MM:DD; ISO video timestamps use YYYY-MM-DD.
    value = re.sub(r'^(\d{4}):(\d{2}):(\d{2})', r'\1-\2-\3', value)
    try:
        date = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if date.year < 1900:
            return None
        return date.replace(tzinfo=UTC) if date.tzinfo is None else date.astimezone(UTC)
    except ValueError:
        return None


def media_date(path):
    try:
        if path.suffix.lower() in PHOTOS:
            with Image.open(path) as image:
                exif = image.getexif()
                details = exif.get_ifd(34665)
                for tag, offset in ((36867, 36881), (36868, 36882), (306, 36880)):
                    value = details.get(tag) or exif.get(tag)
                    zone = details.get(offset) or exif.get(offset) or ''
                    date = parse_date(str(value) + str(zone)) if value else None
                    if date:
                        return date, 'metadata'
        else:
            result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                'format_tags:stream_tags', '-of', 'json', str(path)],
                capture_output=True, text=True, check=True, timeout=30)
            data = json.loads(result.stdout)
            # A recording date (e.g. QuickTime) is preferable to the
            # container creation time, which can be reset by video exports.
            tags = [{key.lower(): value for key, value in item.get('tags', {}).items()}
                    for item in [data.get('format', {}), *data.get('streams', [])]]
            for key in ('com.apple.quicktime.creationdate', 'creation_date',
                        'date', 'creation_time'):
                for item in tags:
                    date = parse_date(item.get(key))
                    if date:
                        return date, 'metadata'
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as error:
        print(f'Metadata unavailable: {path.name}: {error}')
    return None


def filename_date(path):
    # Camera names (IMG_20261021_123456, PXL_20261021_123456789)
    # and YYYY-MM-DD, YYYY.MM.DD, YYYYMMDD.
    match = re.search(r'(?<!\d)(20\d{2})[-_.]?(\d{2})[-_.]?(\d{2})(?!\d)', path.stem)
    if match:
        date = parse_date('-'.join(match.groups()))
        if date:
            clock = re.match(r'[_ T-](\d{2})[:_-]?(\d{2})[:_-]?(\d{2})', path.stem[match.end():])
            if clock:
                try:
                    date = date.replace(hour=int(clock[1]), minute=int(clock[2]), second=int(clock[3]))
                except ValueError:
                    pass
            return date, 'filename'
    return None


def file_date(path):
    named = filename_date(path)
    # An explicit date at the beginning of a filename is a manual override
    # for either media type. Camera-style video filenames also take priority
    # over container metadata, which may describe transcoding, not filming.
    explicit = re.match(r'^20\d{2}[-_.]\d{2}[-_.]\d{2}(?!\d)', path.stem)
    if named and (explicit or path.suffix.lower() == '.mp4'):
        return named
    date = media_date(path) or named
    if date:
        return date
    # Full Git history, including renames, gives the original addition date.
    try:
        result = subprocess.run(['git', '-C', str(ROOT), 'log', '--follow', '--diff-filter=A',
            '--format=%cI', '--', path.relative_to(ROOT).as_posix()], capture_output=True, text=True)
        dates = result.stdout.splitlines()
    except OSError:
        dates = []
    date = parse_date(dates[-1]) if dates else None
    if date:
        return date, 'git'
    # For local testing before the file is committed.
    return datetime.fromtimestamp(path.stat().st_mtime, UTC), 'local'


def make_poster(path, target, is_video):
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        if is_video:
            for seek in ('1', '0'):
                result = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', seek,
                    '-i', str(path), '-map', '0:v:0', '-frames:v', '1',
                    '-vf', 'scale=800:800:force_original_aspect_ratio=decrease:force_divisible_by=2',
                    '-q:v', '4', str(target)], capture_output=True, timeout=60)
                if result.returncode == 0 and target.is_file() and target.stat().st_size:
                    return True
        else:
            with Image.open(path) as image:
                image = ImageOps.exif_transpose(image)
                image.thumbnail((800, 800))
                if 'A' in image.getbands() or 'transparency' in image.info:
                    rgba = image.convert('RGBA')
                    background = Image.new('RGB', rgba.size, '#F2F0ED')
                    background.paste(rgba, mask=rgba.getchannel('A'))
                    image = background
                image.convert('RGB').save(target, quality=83, optimize=True)
            return True
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f'Poster unavailable: {path.name}: {error}')
    target.unlink(missing_ok=True)
    return False


def url(path):
    return quote(path.as_posix(), safe='/')


def build_yacht_carousel(output, items):
    """Keep the three supplied photographs first, then gallery photos; plan stays last."""
    from html import escape
    from build_search import replace_block
    supplied = [
        ('sparta-course-01.jpg', 'Наша яхта Sparta под парусами у знака регаты'),
        ('sparta-course-02.jpg', 'Экипаж нашей яхты Salona 38 Sparta'),
        ('sparta-course-03.jpg', 'Яхта Sparta под жёлтым геннакером'),
    ]
    slides = []
    for filename, alt in supplied:
        relative = Path('img') / filename
        if (output / relative).is_file():
            slides.append((url(relative), alt))
        else:
            print(f'Optional yacht photograph not yet uploaded: {relative}')
    for item in items:
        if item['category'] == 'sparta' and item['type'] == 'photo':
            slides.append((item['src'], 'Наша яхта Salona 38 Sparta — фото из галереи'))
    unique = list(dict.fromkeys(slides))
    cards = []
    for index, (src, alt) in enumerate(unique):
        src, alt = escape(src, quote=True), escape(alt, quote=True)
        loading = 'eager' if index == 0 else 'lazy'
        cards.append(f'<figure class="yacht-slide"><a href="{src}" target="_blank" rel="noopener"><img src="{src}" alt="{alt}" loading="{loading}" decoding="async"/></a></figure>')
    page = output / 'school.html'
    page.write_text(replace_block(page.read_text(encoding='utf-8'), 'YACHT-PHOTOS', '\n'.join(cards)), encoding='utf-8')


def build(output):
    if output == ROOT or output.exists():
        raise SystemExit('Choose a new output directory (do not overwrite your sources).')
    output.mkdir(parents=True)
    for path in ROOT.iterdir():
        if path.name.startswith('.') or path == output or path.name in {'README-gallery.txt', '_site'}:
            continue
        if path.is_file():
            shutil.copy2(path, output / path.name)
        elif path.name == 'img':
            shutil.copytree(path, output / 'img', ignore=shutil.ignore_patterns('.gitkeep', '_thumbs'))
    items = []
    for category in CATEGORIES:
        folder = ROOT / 'img' / 'gallery' / category
        for path in sorted(folder.iterdir()) if folder.is_dir() else []:
            if not path.is_file() or path.name.startswith('.') or path.suffix.lower() not in PHOTOS | {'.mp4'}:
                continue
            relative = path.relative_to(ROOT)
            video = path.suffix.lower() == '.mp4'
            date, source = file_date(path)
            digest = hashlib.sha256(relative.as_posix().encode('utf-8')).hexdigest()[:20]
            thumb = Path('img/gallery/_thumbs') / (digest + '.jpg')
            poster = url(thumb) if make_poster(path, output / thumb, video) else (None if video else url(relative))
            items.append({'src': url(relative), 'category': category, 'type': 'video' if video else 'photo',
                          'date': date.isoformat(), 'dateSource': source, 'poster': poster})
            print(f'{date.isoformat()} [{source}] {relative}')
    # One chronological sequence for every category and media type.
    # Compare actual UTC instants, never file type or the date source.
    items.sort(key=lambda item: (datetime.fromisoformat(item['date']), item['src']), reverse=True)
    data = 'window.galleryItems = ' + json.dumps(items, ensure_ascii=True, indent=2) + ';\n'
    (output / 'gallery-data.js').write_text(data, encoding='utf-8')
    # Version the generated index URL so a new deployment cannot reuse an old index.
    page = output / 'gallery.html'
    version = hashlib.sha256(data.encode()).hexdigest()[:12]
    page.write_text(page.read_text(encoding='utf-8').replace('src="gallery-data.js"', f'src="gallery-data.js?v={version}"'), encoding='utf-8')
    build_yacht_carousel(output, items)
    build_search(output, items)
    print(f'Gallery: {len(items)} items. Website ready: {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    build(args.output.resolve())
