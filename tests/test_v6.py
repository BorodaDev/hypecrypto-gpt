"""v6 editorial decisions and safety tests (no external network, no paid calls)."""
import calendar
import contextlib
import io
import json
import logging
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, Mock

import bot


class EditorialV6Tests(unittest.TestCase):
    def item(self, title, age_minutes=15, summary=None, key='a', source='CoinDesk'):
        return {
            'title': title,
            'summary': summary or 'Verified details of a relevant crypto-market development provided by a reputable news feed.',
            'source': source,
            'published': (bot.NOW - timedelta(minutes=age_minutes)).isoformat(),
            'id': key,
        }

    def test_one_effective_rss_age_limit(self):
        self.assertEqual(bot.MAX_AGE, bot.NEWS_MAX_AGE)
        self.assertEqual(bot.MAX_AGE, timedelta(hours=12))
        self.assertIsNone(bot.required_news_score(timedelta(hours=13)))
        self.assertEqual(bot.required_news_score(timedelta(minutes=40)), 5)
        self.assertEqual(bot.required_news_score(timedelta(hours=2)), 7)
        self.assertEqual(bot.required_news_score(timedelta(hours=5)), 9)
        self.assertEqual(bot.required_news_score(timedelta(hours=8)), 12)

    def test_dont_choose_old_low_scoring_headline(self):
        old = self.item('Bitcoin price changes amid uncertainty', 500, key='old')
        self.assertIsNone(bot.choose_news([old], []))

    def test_still_allow_exceptionally_important_older_news(self):
        old = self.item('Bitcoin ETF regulator approves new emergency exchange rules after hack exploit', 400, key='old')
        self.assertEqual(bot.choose_news([old], [])['id'], 'old')

    def test_freshness_prefers_newer_comparable_story(self):
        older = self.item('Bitcoin ETF ruling confirmed by regulator', 150, key='older')
        newer = self.item('Bitcoin ETF decision confirmed by regulator', 12, key='newer')
        self.assertEqual(bot.choose_news([older, newer], [])['id'], 'newer')

    def test_word_boundaries_stop_false_eth_keywords(self):
        self.assertEqual(bot.news_score({'title': 'Together for healthy news', 'summary': 'Routine news unrelated to cryptocurrencies.'}), 0)
        self.assertGreaterEqual(bot.news_score({'title': 'Ethereum protocol improves', 'summary': 'ETH cryptocurrency gets a software upgrade.'}), 4)

    def test_duplicate_id_prevents_republication(self):
        duplicated = self.item('Bitcoin ETF gets regulatory approval', 10, key='used')
        history = [{'id':'used','title':'Unrelated old title','source':'CoinDesk',
                    'time':(bot.NOW-timedelta(days=1)).isoformat(), 'type':'rss'}]
        self.assertIsNone(bot.choose_news([duplicated], history))

    def test_source_stage_counts_reasons(self):
        recent = (bot.NOW - timedelta(minutes=20)).utctimetuple()
        old = (bot.NOW - timedelta(days=2)).utctimetuple()
        entries = [
            {'title': 'Bitcoin ETF approval granted by regulator',
             'summary': 'Market participants received a formal ETF decision today and announced implementation details.',
             'link': 'https://www.coindesk.com/markets/example1',
             'published_parsed': recent},
            {'title': 'Bitcoin ETF decision from two days ago',
             'summary': 'The article is old and should not be considered suitable for publication in the channel.',
             'link': 'https://www.coindesk.com/markets/example2',
             'published_parsed': old},
        ]
        fake_feed = Mock(entries=entries, bozo=False)
        mock_response = Mock(content=b'<rss/>', ok=True)
        mock_response.raise_for_status.return_value = None
        original_sources = bot.SOURCES
        with patch.object(bot, 'SOURCES', {'CoinDesk': original_sources['CoinDesk']}), \
             patch.object(bot.requests, 'get', return_value=mock_response), \
             patch.object(bot.feedparser, 'parse', return_value=fake_feed, create=True), \
             self.assertLogs(level='INFO') as captured:
            news = bot.fetch_candidates()
        self.assertEqual(len(news), 1)
        self.assertIn('passed_rss_validation=1', '\n'.join(captured.output))
        self.assertIn('older_than_12h=1', '\n'.join(captured.output))

    def test_published_limit_is_still_three(self):
        history = [{'time':bot.NOW.isoformat(), 'id':str(i), 'type':'rss'} for i in range(3)]
        self.assertFalse(bot.can_publish_routine(history))
        self.assertEqual(bot.posts_today(history), 3)


if __name__ == '__main__':
    unittest.main()
