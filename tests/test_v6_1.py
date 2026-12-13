"""v6.1 event classification and cooldown tests; no network, API charges, or Telegram."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import bot


class HypeCryptoPriorityTests(unittest.TestCase):
    def story(self, title, age=20, id='a', summary=None):
        return {
            'title': title,
            'summary': summary or 'Verified crypto market details from a trusted RSS feed about the reported event.',
            'published': (bot.NOW - timedelta(minutes=age)).isoformat(),
            'id': id,
            'source': 'CoinDesk',
        }

    def history(self, minutes, id='previous', kind='rss', title='Unrelated crypto headline'):
        return {'type': kind, 'time': (bot.NOW - timedelta(minutes=minutes)).isoformat(),
                'id': id, 'title': title}

    def test_regular_cooldown_is_two_and_half_hours(self):
        self.assertEqual(bot.NEWS_COOLDOWN, timedelta(minutes=150))
        self.assertFalse(bot.can_publish_routine([self.history(149)]))
        self.assertTrue(bot.can_publish_routine([self.history(151)]))

    def test_regular_waits_after_breaking_and_market(self):
        self.assertFalse(bot.can_publish_routine([self.history(40, kind='breaking_rss')]))
        self.assertFalse(bot.can_publish_routine([self.history(40, kind='market')]))
        self.assertTrue(bot.can_publish_routine([self.history(160, kind='breaking_rss')]))

    def test_urgent_rss_bypasses_routine_cooldown(self):
        urgent = self.story('Bitcoin ETF approved by SEC after emergency regulator decision', id='urgent')
        self.assertTrue(bot.is_breaking_rss(urgent))
        history = [self.history(10)]
        chosen = bot.choose_news([urgent], history)
        self.assertEqual(chosen['id'], 'urgent')
        self.assertEqual(chosen['type'], 'breaking_rss')

    def test_urgent_rss_uses_reserved_last_slot(self):
        urgent = self.story('Ethereum exchange hacked in major security breach', id='urgent')
        history = [self.history(180, id='one'), self.history(30, id='two')]
        with patch.object(bot, 'NOW', bot.NOW.replace(hour=9, minute=0)):
            # Dates remain the same and our 20-minute-old headline must be relative to patched NOW.
            urgent['published'] = (bot.NOW - timedelta(minutes=20)).isoformat()
            history = [self.history(180, id='one'), self.history(30, id='two')]
            self.assertFalse(bot.can_publish_routine(history))
            self.assertEqual(bot.choose_news([urgent], history)['type'], 'breaking_rss')

    def test_three_posts_is_hard_cap_even_for_urgent(self):
        # Freeze the clock at noon Moscow time. Without this, a midnight run
        # incorrectly expects posts from yesterday to count toward today.
        fixed_now = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)
        with patch.object(bot, 'NOW', fixed_now):
            urgent = self.story('Bitcoin ETF approved by SEC after emergency regulator decision', id='new')
            history = [self.history(180, id='one'), self.history(100, id='two'), self.history(5, id='three')]
            self.assertEqual(bot.posts_today(history), 3)
            self.assertIsNone(bot.choose_news([urgent], history))

    def test_routine_does_not_bypass_cooldown(self):
        routine = self.story('Bitcoin volatility grows during trading session', id='routine')
        self.assertFalse(bot.is_breaking_rss(routine))
        self.assertIsNone(bot.choose_news([routine], [self.history(30)]))
        self.assertEqual(bot.choose_news([routine], [self.history(190)])['id'], 'routine')

    def test_old_urgent_sounding_story_is_not_breaking(self):
        story = self.story('Ethereum exchange hacked in major security breach', age=180)
        self.assertFalse(bot.is_breaking_rss(story))

    def test_speculative_headline_not_breaking(self):
        story = self.story('Bitcoin ETF could be approved by SEC amid regulator speculation')
        self.assertFalse(bot.is_breaking_rss(story))

    def test_high_score_without_real_breaking_event_not_breaking(self):
        story = self.story('Bitcoin ETF regulation discussed by SEC')
        self.assertGreaterEqual(bot.news_score(story), 9)
        self.assertFalse(bot.is_breaking_rss(story))

    def test_duplicate_urgent_id_is_blocked(self):
        urgent = self.story('Bitcoin ETF approved by SEC after emergency regulator decision', id='used')
        self.assertIsNone(bot.choose_news([urgent], [self.history(200, id='used', title='Different story')]))

    def test_similar_urgent_title_blocked(self):
        urgent = self.story('Bitcoin ETF approved by SEC after emergency regulator decision', id='new')
        history = [self.history(200, id='old', title=urgent['title'])]
        self.assertIsNone(bot.choose_news([urgent], history))

    def test_urgent_before_routine_when_both_eligible(self):
        urgent = self.story('Ethereum exchange hacked after security breach', age=10, id='breaking')
        regular = self.story('Bitcoin ETF regulation discussed by SEC', age=2, id='routine')
        chosen = bot.choose_news([regular, urgent], [])
        self.assertEqual(chosen['id'], 'breaking')
        self.assertEqual(chosen['type'], 'breaking_rss')

    def test_market_reversal_can_alert_without_generic_market_cooldown(self):
        prior = self.history(10, kind='market', title='Bitcoin резко вырос за 15 минут')
        prior['direction'] = 'up'
        timestamp = datetime.now(timezone.utc) - timedelta(seconds=30)
        rows = [
            [int((timestamp-timedelta(minutes=16)).timestamp()), 99900, 100100, 100000, 100000, 1],
            [int((timestamp-timedelta(minutes=61)).timestamp()), 99900, 100100, 100000, 100000, 1],
        ]
        t = Mock()
        t.json.return_value = {'time': timestamp.isoformat(), 'price': '97000.00'}
        c = Mock()
        c.json.return_value = rows
        with patch.object(bot.requests, 'get', side_effect=[t, c]) as get:
            signal = bot.fetch_market_signal([prior])
        self.assertEqual(get.call_count, 2)
        self.assertEqual(signal['direction'], 'down')

    def test_same_direction_btc_shock_is_not_repeated(self):
        prior = self.history(10, kind='market', title='Bitcoin резко снизился за 15 минут')
        prior['direction'] = 'down'
        timestamp = datetime.now(timezone.utc) - timedelta(seconds=30)
        rows = [
            [int((timestamp-timedelta(minutes=16)).timestamp()), 99900, 100100, 100000, 100000, 1],
            [int((timestamp-timedelta(minutes=61)).timestamp()), 99900, 100100, 100000, 100000, 1],
        ]
        t = Mock()
        t.json.return_value = {'time': timestamp.isoformat(), 'price': '97000.00'}
        c = Mock()
        c.json.return_value = rows
        with patch.object(bot.requests, 'get', side_effect=[t, c]):
            self.assertIsNone(bot.fetch_market_signal([prior]))

    def test_recent_failed_attempt_does_not_consume_daily_slot(self):
        attempt = self.history(10, kind='attempt')
        self.assertEqual(bot.posts_today([attempt]), 0)

    def test_full_urgent_flow_ignores_routine_pause_and_writes_history(self):
        urgent = self.story('Bitcoin ETF approved by SEC after emergency regulator decision', id='breaking')
        previous = self.history(10)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'posted.json'
            path.write_text(json.dumps({'items': [previous]}), encoding='utf-8')
            with patch.dict(bot.os.environ, {'OPENAI_API_KEY': 'fake', 'TELEGRAM_BOT_TOKEN': 'fake'}), \
                 patch.object(sys, 'argv', ['bot.py']), \
                 patch.object(bot, 'POSTED_PATH', path), \
                 patch.object(bot, 'fetch_market_signal', return_value=None), \
                 patch.object(bot, 'fetch_candidates', return_value=[urgent]), \
                 patch.object(bot, 'generate_post', return_value='⚡ Проверка\n\nКороткая заметка'), \
                 patch.object(bot, 'generate_image', return_value=b'JPEG'), \
                 patch.object(bot, 'send_to_telegram') as send:
                bot.main()
                send.assert_called_once()
            saved = json.loads(path.read_text())['items']
            self.assertEqual(len(saved), 2)
            self.assertEqual(saved[-1]['type'], 'breaking_rss')
            self.assertEqual(saved[-1]['id'], 'breaking')

    def test_full_routine_flow_respects_pause(self):
        ordinary = self.story('Bitcoin volatility grows during trading session', id='routine')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'posted.json'
            path.write_text(json.dumps({'items': [self.history(10)]}), encoding='utf-8')
            with patch.dict(bot.os.environ, {'OPENAI_API_KEY': 'fake', 'TELEGRAM_BOT_TOKEN': 'fake'}), \
                 patch.object(sys, 'argv', ['bot.py']), \
                 patch.object(bot, 'POSTED_PATH', path), \
                 patch.object(bot, 'fetch_market_signal', return_value=None), \
                 patch.object(bot, 'fetch_candidates', return_value=[ordinary]), \
                 patch.object(bot, 'generate_post') as generate, \
                 patch.object(bot, 'send_to_telegram') as send:
                bot.main()
                generate.assert_not_called()
                send.assert_not_called()


if __name__ == '__main__':
    unittest.main()
