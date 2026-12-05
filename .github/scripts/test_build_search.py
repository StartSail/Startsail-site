import tempfile
import unittest
from pathlib import Path

from build_search import event_card, event_id, json_for_html, read_events, replace_block


HEADER = 'date_start;date_end;title;type;location;principal;total_places;free_places;published;price\n'


class CalendarPublishingTests(unittest.TestCase):
    def read_csv(self, body, encoding='cp1251'):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'events.csv'
            path.write_bytes((HEADER + body).encode(encoding))
            return read_events(path)

    def test_only_published_rows_are_validated_and_exported_in_date_order(self):
        events = self.read_csv(
            '13.02.2027;26.02.2027;Курс;training;Тиват;Павел;3;3;YES;2500\n'
            'invalid;invalid;Draft;training;;;;;no;\n'
            '09.01.2027;22.01.2027;Курс;training;Тиват;Павел;3;2;yes;2500\n')
        self.assertEqual([event['date_start'] for event in events], ['09.01.2027', '13.02.2027'])
        self.assertEqual(events[0]['leader'], 'Павел')
        self.assertEqual(events[0]['free_places'], 2)

    def test_quotes_semicolons_and_utf8_bom(self):
        events = self.read_csv('09.01.2027;22.01.2027;"Курс; ""Sparta""";training;Тиват;Павел;3;0;yes;2500\n', 'utf-8-sig')
        self.assertEqual(events[0]['title'], 'Курс; "Sparta"')
        self.assertEqual(events[0]['free_places'], 0)

    def test_invalid_dates_capacity_and_duplicates_fail_before_publishing(self):
        bad = [
            '22.01.2027;09.01.2027;Курс;training;Тиват;Павел;3;2;yes;2500\n',
            '31.02.2027;05.03.2027;Курс;training;Тиват;Павел;3;2;yes;2500\n',
            '09.01.2027;22.01.2027;Курс;training;Тиват;Павел;3;4;yes;2500\n',
            '09.01.2027;22.01.2027;Курс;training;Тиват;Павел;3;2;yes;2500\n' * 2,
        ]
        for body in bad:
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.read_csv(body)

    def test_calendar_text_cannot_inject_html_or_end_a_script(self):
        event = self.read_csv('09.01.2027;22.01.2027;</script><img src=x onerror=alert(1)>;training;Тиват;Павел;3;2;yes;2500\n')[0]
        self.assertNotIn('<img', event_card(event))
        self.assertIn('&lt;img', event_card(event))
        self.assertNotIn('</script>', json_for_html([event]))
        self.assertIn('\\u003c/script>', json_for_html([event]))

    def test_anchor_survives_price_and_availability_updates(self):
        event = self.read_csv('09.01.2027;22.01.2027;Курс;training;Тиват;Павел;3;2;yes;2500\n')[0]
        original = event_id(event)
        event.update(price='2600', free_places=1)
        self.assertEqual(original, event_id(event))

    def test_missing_build_marker_is_an_error(self):
        with self.assertRaises(ValueError):
            replace_block('<main></main>', 'EVENTS', 'data')


if __name__ == '__main__':
    unittest.main()
