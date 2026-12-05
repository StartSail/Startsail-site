# Search content maintenance

The website is published from GitHub Actions. `build_gallery.py` copies the
site, generates the media index, then calls `build_search.py` to publish calendar
cards, course dates, media links and the sitemap as static HTML/XML.

Keep editing `events_calendar.csv` as before: semicolon separator, DD.MM.YYYY
dates, Windows-1251 encoding, `published=yes` for public rows. UTF-8 is also
accepted by the build. Dates/prices/availability must not be copied manually
into the course HTML: the two marked regions are populated from this CSV.
The browser refreshes the CSV; build-time cards remain available without JS or
when the refresh fails. Mark past or cancelled entries `published=no` as needed.

Page titles, descriptions, canonical URLs and JSON-LD live in the five HTML
files. Keep the FAQ's visible answers and `FAQPage` JSON-LD in agreement. No
ratings, reviews, street address for the training base, or certificate acceptance
claims are inferred. IYT references were checked on 2026-12-05:

- https://www.iytworld.com/featured-schools/welcome-to-the-iyt-network-startsail/
- https://iytnet.com/index.php?Itemid=275&action=groups&cat=31&func=show&grp=1575&option=com_comprofiler&plugin=cbgroupjive&task=pluginclass

`robots.txt` already allows crawling, including OAI-SearchBot, via `User-agent: *`.
The sitemap includes only the five canonical HTML pages. Build-time `lastmod`
comes from the latest Git commit affecting the page or its relevant data.
Schema markup describes content; it does not guarantee search features or AI
recommendations. No special AI text file is required for Google Search.

Local checks (Python with Pillow and ffmpeg installed):

```sh
python -m unittest discover -s .github/scripts -p 'test_*.py'
python .github/scripts/build_gallery.py --output /tmp/startsail-preview
```

The output directory must not already exist. Review all five pages with and
without JavaScript, including calendar filters and the gallery viewer. Preserve
`CNAME`, the Yandex verification file, and the existing gallery date/sort logic.
