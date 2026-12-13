"""Offline breaking-news tests; public APIs are mocked."""
import json
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch, Mock

if 'feedparser' not in sys.modules:
    try:
        import feedparser
    except ImportError:
        sys.modules['feedparser'] = types.ModuleType('feedparser')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bot


class BreakingNewsTests(unittest.TestCase):
    def test_move_threshold(self):
        result = bot.classify_price_move(96000, 100000, 99000)
        self.assertEqual(result['direction'], 'down')
        self.assertEqual(result['minutes'], 15)
        self.assertAlmostEqual(result['change_pct'], -4.0)
        self.assertIsNone(bot.classify_price_move(99900, 100000, 100000))
        self.assertEqual(bot.classify_price_move(105000, 102000, 100000)['direction'], 'up')

    def test_history_prevents_duplicate_market_alerts(self):
        history = [{"type": "market", "time": (bot.NOW - timedelta(hours=2)).isoformat()}]
        with patch.object(bot.requests, 'get') as getter:
            self.assertIsNone(bot.fetch_market_signal(history))
        getter.assert_not_called()

    def test_market_detection_with_mocked_exchange(self):
        ticker_time = datetime.now(timezone.utc) - timedelta(seconds=35)
        candles = [
            [int((ticker_time-timedelta(minutes=16)).timestamp()), 99900, 100100, 100000, 100000, 1],
            [int((ticker_time-timedelta(minutes=61)).timestamp()), 99800, 100100, 100000, 100000, 1],
        ]
        ticker = Mock(ok=True)
        ticker.json.return_value = {'time': ticker_time.isoformat(), 'price': '97000.00'}
        ticker.raise_for_status.return_value = None
        candle_reply = Mock(ok=True)
        candle_reply.json.return_value = candles
        candle_reply.raise_for_status.return_value = None
        with patch.object(bot.requests, 'get', side_effect=[ticker, candle_reply]) as p:
            item = bot.fetch_market_signal([])
        self.assertEqual(p.call_count, 2)
        self.assertEqual(item['type'], 'market')
        self.assertIn('Coinbase Exchange', item['summary'])
        caption = bot.render_market_post(item)
        self.assertIn('3.00%', caption)
        self.assertNotIn('https://', caption)
        self.assertNotIn('@hypecrypto_ru', caption)

    def test_routine_slot_reserved_before_evening(self):
        with patch.object(bot, 'NOW', datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)):
            history = [{'type': 'rss','time':'2026-12-13T00:01:00+00:00'},
                       {'type': 'rss','time':'2026-12-13T05:30:00+00:00'}]
            self.assertFalse(bot.can_publish_routine(history))
            self.assertEqual(bot.posts_today(history), 2)

    def test_choose_important_news_and_ignore_trivial(self):
        now = bot.NOW
        entries = [
            {'title': 'Minor NFT celebrity drop', 'summary':'A new NFT artwork has been made public.',
             'published': (now-timedelta(minutes=5)).isoformat(), 'id':'a'},
            {'title': 'Bitcoin ETF approval after federal regulator ruling',
             'summary':'The regulator issued a decision on an ETF affecting bitcoin trading.',
             'published': (now-timedelta(minutes=45)).isoformat(), 'id':'b'},
        ]
        self.assertEqual(bot.choose_news(entries, [])['id'], 'b')

    def test_urgent_priority_routes_around_rss_and_sends_one_photo(self):
        urgent = {'type':'market','source':'Coinbase Exchange','title':'BTC down',
                  'id':'m1','direction':'down','change_pct':-3.1,'minutes':15,
                  'reference_price':100000,'price':96900,'summary':'market state'}
        with tempfile.TemporaryDirectory() as d:
            with patch.dict(bot.os.environ, {'OPENAI_API_KEY':'fake','TELEGRAM_BOT_TOKEN':'fake'}), \
                 patch.object(sys, 'argv', ['bot.py']), \
                 patch.object(bot, 'POSTED_PATH', Path(d)/'data.json'), \
                 patch.object(bot, 'fetch_market_signal', return_value=urgent), \
                 patch.object(bot, 'fetch_candidates') as rss, \
                 patch.object(bot, 'generate_post') as ai_text, \
                 patch.object(bot, 'generate_image', return_value=b'jpeg') as im, \
                 patch.object(bot, 'send_to_telegram') as send:
                bot.main()
                self.assertEqual(send.call_count, 1)
                self.assertEqual(im.call_count, 1)
                rss.assert_not_called()
                ai_text.assert_not_called()
                history = json.loads((Path(d)/'data.json').read_text())['items']
                self.assertEqual(history[0]['type'], 'market')


if __name__ == '__main__':
    unittest.main()
