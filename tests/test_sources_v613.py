"""Offline regression tests for new feeds and headline-first quality controls."""
import unittest
from datetime import timedelta
from unittest.mock import Mock, patch
import bot


class SourceAndRankingTests(unittest.TestCase):
    def story(self, title, source='CoinDesk', summary=None, age=20, uid='a'):
        return {'title': title,
                'summary': summary or 'Verified crypto event reports from the original news source. Details describe the specific event.',
                'source': source, 'published': (bot.NOW - timedelta(minutes=age)).isoformat(),
                'id': uid, 'url': 'https://example.com/post'}

    def test_new_feeds_are_configured(self):
        self.assertIn('Cryptonews', bot.SOURCES)
        self.assertIn('SEC', bot.SOURCES)
        self.assertEqual(len(bot.SOURCES), 5)

    def test_official_source_restricted_to_crypto_headline(self):
        self.assertFalse(bot.crypto_focused_official_headline('SEC approves corporate filings rule'))
        self.assertTrue(bot.crypto_focused_official_headline('SEC approves new spot Bitcoin ETF rule'))
        self.assertTrue(bot.crypto_focused_official_headline('SEC charges digital asset issuer'))

    def test_headline_action_required_not_summary_keyword_soup(self):
        vanity = self.story('Bitcoin and Ethereum ETF market outlook with SEC updates',
                            summary='Bitcoin Ethereum SEC ETF hacked exploit, everyone is excited.',uid='vanity')
        with self.assertLogs(level='INFO') as logs:
            self.assertIsNone(bot.choose_news([vanity], []))
        self.assertIn('no_concrete_action_in_headline=1', ' '.join(logs.output))

    def test_factual_event_kept(self):
        event = self.story('SEC approves Bitcoin ETF after final regulator decision', uid='event')
        with self.assertLogs(level='INFO'):
            self.assertEqual(bot.choose_news([event], [])['id'], 'event')

    def test_uncertain_prediction_without_action_dropped(self):
        speculative = self.story('Bitcoin ETF could soon receive SEC approval after market speculation')
        with self.assertLogs(level='INFO') as logs:
            self.assertIsNone(bot.choose_news([speculative], []))
        self.assertIn('speculation_without_confirmed_event=1',' '.join(logs.output))

    def test_cross_publisher_headlines_have_small_bonus(self):
        first = self.story('SEC approves Bitcoin ETF following final ruling',source='CoinDesk',uid='first')
        second = self.story('SEC approves Bitcoin ETF following final ruling',source='Cryptonews',uid='second')
        single = bot.editorial_rank_bonus(first, [first])
        together = bot.editorial_rank_bonus(first, [first, second])
        self.assertEqual(together-single, 2)

    def test_many_sources_cannot_break_daily_cap(self):
        h = [{'type':'rss', 'time':bot.NOW.isoformat(),'id':f'used-{i}', 'title':f'Other article {i}'} for i in range(3)]
        event = self.story('SEC approves Bitcoin ETF after final regulator decision')
        self.assertIsNone(bot.choose_news([event],h))

    def test_existing_history_still_suppresses_duplicate(self):
        event = self.story('SEC approves Bitcoin ETF after final regulator decision',uid='same')
        h = [{'type':'rss', 'time':(bot.NOW-timedelta(days=1)).isoformat(),
              'id':'same','title':'Prior report'}]
        self.assertIsNone(bot.choose_news([event],h))

    def test_unrelated_official_feed_item_is_rejected_before_quality_stage(self):
        entry = {'title':'SEC announces new mortgage disclosure reporting rule',
                 'summary':'A major rulemaking decision has been made by the regulator, but it does not relate to crypto.',
                 'link':'https://www.sec.gov/newsroom/press-releases/2026-99',
                 'published_parsed':(bot.NOW-timedelta(minutes=20)).utctimetuple()}
        feed = Mock(entries=[entry],bozo=False)
        response = Mock(content=b'<rss/>')
        response.raise_for_status.return_value=None
        with patch.object(bot,'SOURCES', {'SEC':bot.SOURCES['SEC']}), \
             patch.object(bot.requests,'get', return_value=response), \
             patch.object(bot.feedparser,'parse',return_value=feed,create=True), \
             self.assertLogs(level='INFO') as captured:
            candidates = bot.fetch_candidates()
        self.assertEqual(candidates,[])
        self.assertIn('official_not_crypto_related=1',' '.join(captured.output))

if __name__ == '__main__':
    unittest.main()
