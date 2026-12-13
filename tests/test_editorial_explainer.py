"""Regression: educational explainers should never consume breaking-news slots."""
import unittest
from datetime import timedelta
import bot


class ExplainerTests(unittest.TestCase):
    def sample(self, title, summary=None, age=20, uid="newarticle"):
        return {
            "id": uid, "title": title, "source": "Decrypt", "url": "https://decrypt.co/sample",
            "summary": summary or ("Bitcoin, Ethereum, Zcash, quantum computing, ETF and SEC are mentioned "
                                  "as examples in a general educational article."),
            "published": (bot.NOW - timedelta(minutes=age)).isoformat(),
        }

    def test_exact_failing_article_rejected(self):
        item = self.sample("What Are Hash-Based Signatures? Crypto's Back-to-Basics Quantum Fix")
        self.assertTrue(bot.is_educational_explainer(item))
        self.assertGreaterEqual(bot.news_score(item), 5)
        with self.assertLogs(level="INFO") as logs:
            self.assertIsNone(bot.choose_news([item], []))
        self.assertIn("educational_explainer_no_recent_event=1", " ".join(logs.output))

    def test_other_explainers_filtered(self):
        headlines = [
            "What Is Bitcoin? A Beginner's Guide to Crypto",
            "How Does Ethereum Staking Work? DeFi Explained",
            "Bitcoin ETF Explained: Everything You Need To Know",
            "Understanding Solana: A Guide to Layer 2 networks",
            "Crypto's Back-to-Basics Quantum Fix",
            "Что такое блокчейн: простыми словами",
        ]
        for title in headlines:
            with self.subTest(title=title):
                item = self.sample(title)
                self.assertTrue(bot.is_educational_explainer(item))
                self.assertIsNone(bot.choose_news([item], []))

    def test_recent_concrete_news_not_filtered(self):
        events = [
            "Bitcoin plunges 5% after major liquidations hit derivatives market",
            "SEC approves new Bitcoin ETF after regulator vote",
            "Solana bridge hacked as attacker drains funds",
            "Ethereum developers released upgrade details after mainnet outage",
        ]
        for title in events:
            with self.subTest(title=title):
                self.assertFalse(bot.is_educational_explainer(self.sample(title)))

    def test_news_wins_over_high_scoring_explainer(self):
        guide = self.sample("What Are Hash-Based Signatures? Crypto's Back-to-Basics Quantum Fix", uid="guide")
        event = self.sample("SEC approves new Bitcoin ETF after regulator vote", uid="actual")
        with self.assertLogs(level="INFO"):
            selection = bot.choose_news([guide, event], [])
        self.assertIsNotNone(selection)
        self.assertEqual(selection["id"], "actual")

    def test_no_change_daily_cap_or_cooldown(self):
        self.assertEqual(bot.MAX_POSTS_PER_MOSCOW_DAY, 3)
        self.assertEqual(bot.NEWS_COOLDOWN, timedelta(minutes=150))

    def test_prompt_prevents_unfounded_project_claims(self):
        self.assertIn("НЕ утверждай, что их разработчики", bot.SYSTEM_INSTRUCTIONS)
        self.assertIn("конкретном подтверждённом событии", bot.SYSTEM_INSTRUCTIONS)


if __name__ == "__main__":
    unittest.main()
