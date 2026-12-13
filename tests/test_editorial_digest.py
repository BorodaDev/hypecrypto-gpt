"""Regression tests: generic high-scoring digests must not become HypeCrypto posts."""
import unittest
from datetime import timedelta
import bot

class EditorialDigestTests(unittest.TestCase):
    def article(self,title,summary,age=20,key="example"):
        return dict(title=title, summary=summary, source="Cointelegraph", id=key,
                    published=(bot.NOW-timedelta(minutes=age)).isoformat())

    def test_exact_failing_example_is_rejected_even_when_high_scoring(self):
        a=self.article("Here's what happened in crypto today",
                       "Bitcoin, blockchain, DeFi, Web3 and SEC regulation updates. This is a market roundup.")
        self.assertGreaterEqual(bot.news_score(a),9)
        self.assertTrue(bot.is_generic_roundup(a))
        with self.assertLogs(level="INFO") as logs:
            self.assertIsNone(bot.choose_news([a],[]))
        self.assertIn("generic_roundup_no_concrete_event=1"," ".join(logs.output))

    def test_other_generic_headlines_blocked(self):
        for title in ["Crypto Market Wrap: Bitcoin ETF, Ethereum, DeFi",
                      "Crypto News Today: Bitcoin, SEC and Solana",
                      "Главные новости крипты: Bitcoin, DeFi и ETF",
                      "Week in crypto: bitcoin, ethereum and ETF",
                      "Daily recap: Bitcoin ETF moves market"]:
            with self.subTest(title=title):
                a=self.article(title,"Bitcoin, Ethereum, ETF, regulation and hacks were discussed.")
                self.assertTrue(bot.is_generic_roundup(a))
                self.assertIsNone(bot.choose_news([a],[]))

    def test_specific_major_event_still_eligible(self):
        a=self.article("Bitcoin ETF approved by SEC after emergency regulator decision",
                       "Regulators have approved the proposed Bitcoin ETF after formal review.")
        self.assertFalse(bot.is_generic_roundup(a))
        self.assertEqual(bot.choose_news([a],[])["id"],"example")
        self.assertTrue(bot.is_breaking_rss(a))

    def test_summary_mentions_daily_recaps_but_specific_headline_is_kept(self):
        a=self.article("Solana bridge hacked as attacker drains funds",
                       "The report also links to the daily recap, but the headline reports a concrete exploit.")
        self.assertFalse(bot.is_generic_roundup(a))
        self.assertIsNotNone(bot.choose_news([a],[]))

    def test_daily_cap_and_cooldown_not_modified(self):
        self.assertEqual(bot.MAX_POSTS_PER_MOSCOW_DAY,3)
        self.assertEqual(bot.NEWS_COOLDOWN,timedelta(minutes=150))

if __name__=="__main__": unittest.main()
