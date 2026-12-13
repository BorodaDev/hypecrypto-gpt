"""Offline examples of event evidence from headline + RSS lead summary."""
import unittest
from datetime import timedelta
import bot


class ContextEventTests(unittest.TestCase):
    def story(self, title, lead, uid='a', age=25, publisher='CoinDesk'):
        return {
            'id': uid, 'title': title, 'summary': lead,
            'source': publisher, 'published': (bot.NOW - timedelta(minutes=age)).isoformat(),
            'url': 'https://www.coindesk.com/news/example',
        }

    def test_exact_btc_price_threshold_in_title_and_rss_summary(self):
        item = self.story('Bitcoin below $80,000 for first time in six months',
                          'BTC traded below $80k in afternoon trading, a new six-month low for the market.')
        self.assertEqual(bot.event_evidence(item), 'price_milestone')
        self.assertEqual(bot.choose_news([item], [])['id'], 'a')

    def test_price_level_must_be_correlated_with_summary(self):
        item = self.story('Bitcoin below $80,000 for first time this year',
                          'BTC traded at $90,000 as traders debated possible future price moves.')
        self.assertIsNone(bot.event_evidence(item))
        self.assertIsNone(bot.choose_news([item], []))

    def test_price_prediction_is_not_a_confirmed_milestone(self):
        item = self.story('Bitcoin could drop below $80,000 tomorrow',
                          'Analysts predict BTC may trade below $80,000 next week.')
        self.assertIsNone(bot.event_evidence(item))

    def test_summary_explicit_action_when_headline_has_no_verb(self):
        item = self.story('New stablecoin restrictions for issuers in the United States',
                          'The US SEC adopted new restrictions on stablecoin issuers on Sunday. Details are in the regulator statement.')
        self.assertEqual(bot.event_evidence(item), 'summary_confirmed_action')
        # Ordinary RSS, never an urgent unsourced claim from summary alone.
        self.assertEqual(bot.choose_news([item], [])['type'], 'rss')

    def test_summary_with_subject_alias_btc_bitcoin(self):
        item = self.story('Bitcoin changes at large exchange after security incident',
                          'BTC trading was halted at Binance following a reported exploit on Sunday.')
        self.assertEqual(bot.event_evidence(item), 'summary_confirmed_action')

    def test_keyword_soup_never_becomes_an_event(self):
        item = self.story('Bitcoin and Ethereum ETF market notes',
                          'Bitcoin Ethereum SEC ETF hacked exploit, everyone is excited.')
        self.assertIsNone(bot.event_evidence(item))

    def test_unrelated_event_only_in_summary_rejected(self):
        item = self.story('Bitcoin ETF policy and oversight updates',
                          'The US SEC approved new filings for financial institutions on Sunday. General crypto updates were discussed.')
        self.assertIsNone(bot.event_evidence(item))

    def test_rumor_in_summary_not_a_confirmed_event(self):
        item = self.story('Stablecoin issuer regulatory update',
                          'The stablecoin issuer may launch a new product subject to approval.')
        self.assertIsNone(bot.event_evidence(item))

    def test_historical_event_in_summary_not_reclassified_as_recent(self):
        item = self.story('Bitcoin ETF history and regulation',
                          'The SEC approved a bitcoin ETF in 2024. The article revisits the older decision.')
        self.assertIsNone(bot.event_evidence(item))

    def test_old_freshness_rule_preserved(self):
        item = self.story('Bitcoin below $80,000 for first time in six months',
                          'BTC traded below $80k in afternoon trading, a new six-month low for the market.', age=800)
        self.assertIsNone(bot.choose_news([item], []))

    def test_daily_cap_preserved_for_new_summary_event(self):
        item = self.story('New stablecoin restrictions for issuers in the United States',
                          'The US SEC adopted new restrictions on stablecoin issuers on Sunday.')
        history = [{'type': 'rss', 'id': str(k), 'time': bot.NOW.isoformat()} for k in range(3)]
        self.assertIsNone(bot.choose_news([item], history))

    def test_headline_action_still_breaking(self):
        item = self.story('SEC approves Bitcoin ETF after emergency vote',
                          'The SEC approved spot Bitcoin ETF listings after a formal vote.')
        self.assertEqual(bot.event_evidence(item), 'headline_action')
        self.assertEqual(bot.choose_news([item], [])['type'], 'breaking_rss')

    def test_summary_only_does_not_bypass_routine_cooldown(self):
        item = self.story('New stablecoin restrictions for issuers in the United States',
                          'The US SEC adopted new restrictions on stablecoin issuers on Sunday.')
        history = [{'type': 'rss', 'id': 'another', 'title': 'Unrelated prior story',
                    'time': (bot.NOW - timedelta(minutes=20)).isoformat()}]
        self.assertIsNone(bot.choose_news([item], history))

    def test_same_id_and_title_duplicates_blocked(self):
        item = self.story('SEC approves Bitcoin ETF after emergency vote',
                          'The SEC approved spot Bitcoin ETF listings after a formal vote.')
        h = [{'type':'rss', 'id':'a', 'title':'Unrelated earlier article',
              'time':(bot.NOW-timedelta(days=1)).isoformat()}]
        self.assertIsNone(bot.choose_news([item],h))


if __name__ == '__main__':
    unittest.main()
