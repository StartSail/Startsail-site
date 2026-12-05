"""Publish crawlable calendar/gallery content from the existing source files.

The CSV stays the source of truth for dates, prices and availability. Run after
build_gallery has copied the website and generated thumbnails. No network calls.
"""
import csv
import io
import json
import re
import subprocess
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
BASE = 'https://startsail.ru/'
PAGES = ('index.html', 'school.html', 'iyt.html', 'events.html', 'gallery.html')
LABELS = {'training': 'Обучение', 'regatta': 'Регата', 'trip': 'Путешествие'}
GALLERY_LABELS = {'training': 'Обучение', 'regatta': 'Регаты',
                  'trip': 'Путешествия', 'sparta': 'Яхта Sparta'}


def json_for_html(value):
    # CSV titles are data, including when they contain an HTML end-script tag.
    return json.dumps(value, ensure_ascii=False, indent=2).replace('<', '\\u003c')


def event_id(event):
    # Same short, stable ID in the static HTML and the browser refresh.
    value = '|'.join(event[key] for key in ('date_start', 'type', 'title'))
    digest = 2166136261
    for char in value:
        digest = ((digest ^ ord(char)) * 16777619) & 0xffffffff
    day = datetime.strptime(event['date_start'], '%d.%m.%Y').date().isoformat()
    return f'event-{day}-{digest:08x}'


def read_events(path):
    raw = path.read_bytes()
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp1251')
    reader = csv.DictReader(io.StringIO(text), delimiter=';')
    required = {'date_start', 'date_end', 'title', 'type', 'location',
                'total_places', 'free_places', 'published', 'price'}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError('Calendar CSV is missing required column headers')
    events, ids = [], set()
    for number, row in enumerate(reader, 2):
        row = {key: (value or '').strip() for key, value in row.items() if key}
        if row.get('published', '').lower() != 'yes':
            continue
        start = datetime.strptime(row['date_start'], '%d.%m.%Y')
        end = datetime.strptime(row['date_end'], '%d.%m.%Y')
        total, free = int(row['total_places']), int(row['free_places'])
        if end < start or not row['title'] or not 0 <= free <= total:
            raise ValueError(f'Invalid published event on CSV line {number}')
        event = {key: row[key] for key in
                 ('date_start', 'date_end', 'title', 'type', 'location', 'price')}
        event.update(leader=row.get('leader') or row.get('principal', ''),
                     total_places=total, free_places=free, published=True)
        key = event_id(event)
        if key in ids:
            raise ValueError(f'Duplicate published event on CSV line {number}')
        ids.add(key)
        events.append(event)
    return sorted(events, key=lambda item: datetime.strptime(item['date_start'], '%d.%m.%Y'))


def replace_block(text, name, content):
    pattern = rf'(<!-- {name}:START -->).*?(<!-- {name}:END -->)'
    updated, count = re.subn(pattern, lambda match: match[1] + '\n' + content + '\n' + match[2],
                             text, flags=re.S)
    if count != 1:
        raise ValueError(f'Expected exactly one {name} block; got {count}')
    return updated


def price_label(price):
    return price if re.search(r'€|eur', price, re.I) or not price else price + ' €'


def event_card(event):
    start, end = event['date_start'], event['date_end']
    dates = f'{start[:5]}–{end[:5]}' if start[6:] == end[6:] else f'{start}–{end}'
    price = price_label(event['price'])
    role = 'Инструктор' if event['type'] == 'training' else 'Шкипер'
    subject = quote('Запись на ' + event['title'], safe='')
    return f'''<article class="event" id="{event_id(event)}">
 <div class="date"><div class="day">{escape(dates)}</div><div class="year">{escape(start[6:])}</div></div>
 <div><h2>{escape(event['title'])}</h2><div class="meta">
  <span class="pill">{escape(LABELS.get(event['type'], event['type']))}</span>
  <span class="pill">{escape(event['location'])}</span>
  <span class="pill">{role}: {escape(event['leader'])}</span>
 </div></div>
 <div class="side">
  {'<div class="price">Стоимость: ' + escape(price) + '</div>' if price else ''}
  <div class="places">Свободно {event['free_places']} из {event['total_places']}</div>
  <a class="btn" href="mailto:info@startsail.ru?subject={subject}" onclick="showMailFallback()">Записаться</a>
 </div>
</article>'''


def build_events(output, events):
    path = output / 'events.html'
    text = path.read_text(encoding='utf-8')
    cards = '\n'.join(event_card(event) for event in events)
    text = replace_block(text, 'EVENTS', cards or '<p class="message">Новые даты появятся в календаре. Напишите на <a href="mailto:info@startsail.ru">info@startsail.ru</a>, чтобы уточнить расписание.</p>')
    text, count = re.subn(r'(<script type="application/json" id="events-snapshot">).*?(</script>)',
                         lambda match: match[1] + json_for_html(events) + match[2], text, flags=re.S)
    if count != 1:
        raise ValueError('Missing calendar data snapshot')
    path.write_text(text, encoding='utf-8')

    # Prices and dates on the course page are generated from the same CSV.
    training = [event for event in events if event['type'] == 'training']
    links = []
    for event in training:
        dates = escape(event['date_start'] + '–' + event['date_end'])
        price = ' · ' + escape(price_label(event['price'])) if event['price'] else ''
        links.append(f'<li><a href="events.html#{event_id(event)}">{dates}</a>{price} · свободно {event["free_places"]} из {event["total_places"]}</li>')
    listing = '<ul class="course-dates">' + '\n'.join(links) + '</ul>' if links else '<p>Уточните новые даты по адресу <a href="mailto:info@startsail.ru">info@startsail.ru</a>.</p>'
    path = output / 'iyt.html'
    text = replace_block(path.read_text(encoding='utf-8'), 'COURSE-DATES', listing)
    path.write_text(text, encoding='utf-8')


def build_gallery_html(output, items):
    cards = []
    for item in items:
        label = ('Видео: ' if item['type'] == 'video' else 'Фото: ') + GALLERY_LABELS[item['category']] + ' — StartSail'
        src = escape(item['src'], quote=True)
        poster = item.get('poster')
        visual = (f'<img src="{escape(poster, quote=True)}" alt="{escape(label, quote=True)}" loading="lazy" decoding="async"/>'
                  if poster else f'<span class="video-placeholder">{escape(label)}</span>')
        play = '<span class="play-icon" aria-hidden="true">▶</span>' if item['type'] == 'video' else ''
        cards.append(f'<a class="photo" href="{src}" aria-label="{escape(label, quote=True)}">{visual}{play}</a>')
    path = output / 'gallery.html'
    text = replace_block(path.read_text(encoding='utf-8'), 'GALLERY', '\n'.join(cards))
    path.write_text(text, encoding='utf-8')


def last_modified(paths):
    result = subprocess.run(['git', '-C', str(ROOT), 'log', '-1', '--format=%cs', '--', *paths],
                            capture_output=True, text=True, check=True)
    return result.stdout.strip()


def build_sitemap(output):
    namespace = 'http://www.sitemaps.org/schemas/sitemap/0.9'
    ET.register_namespace('', namespace)
    urls = ET.Element('{' + namespace + '}urlset')
    for name in PAGES:
        url = ET.SubElement(urls, 'url')
        ET.SubElement(url, 'loc').text = BASE + ('' if name == 'index.html' else name)
        dependencies = [name, 'search-content.css', '.github/scripts/build_search.py']
        if name in ('events.html', 'iyt.html'):
            dependencies.append('events_calendar.csv')
        if name == 'gallery.html':
            dependencies += ['img/gallery', '.github/scripts/build_gallery.py']
        modified = last_modified(dependencies)
        if modified:
            ET.SubElement(url, 'lastmod').text = modified
    ET.indent(urls, space='  ')
    ET.ElementTree(urls).write(output / 'sitemap.xml', encoding='utf-8', xml_declaration=True)


def build_search(output, items):
    events = read_events(output / 'events_calendar.csv')
    build_events(output, events)
    build_gallery_html(output, items)
    build_sitemap(output)
    print(f'Search: {len(events)} published events, {len(items)} crawlable media links, {len(PAGES)} canonical pages.')
