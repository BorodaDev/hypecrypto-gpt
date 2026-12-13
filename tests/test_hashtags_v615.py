"""Offline checks for topic hashtags in HypeCrypto v6.1.5."""
import unittest
import bot

class HashtagTests(unittest.TestCase):
    def test_btc(self):
        self.assertEqual(bot.choose_hashtags({"title": "Bitcoin plunges as selling intensifies"}),
                         ["#Bitcoin", "#BTC"])
    def test_eth(self):
        self.assertEqual(bot.choose_hashtags({"title": "Ethereum price surges"}),
                         ["#Ethereum", "#ETH"])
    def test_solana_hack(self):
        self.assertEqual(bot.choose_hashtags({"title": "Solana exploit drains funds"}),
                         ["#Solana", "#Криптобезопасность"])
    def test_regulation(self):
        self.assertEqual(bot.choose_hashtags({"title": "SEC approves crypto ETF"}),
                         ["#ETF", "#Регулирование"])
    def test_multiple_assets(self):
        self.assertEqual(bot.choose_hashtags({"title": "Bitcoin and Ethereum ETFs approved"}),
                         ["#Bitcoin", "#Ethereum"])
    def test_sol_token_boundary(self):
        self.assertEqual(bot.choose_hashtags({"title": "Solstice exchange shuts down"}),
                         ["#Криптобиржи"])
    def test_summary_mentions_not_used(self):
        self.assertEqual(bot.choose_hashtags({"title": "New blockchain regulation approved",
                                               "summary": "Bitcoin and Solana mentioned as examples"}),
                         ["#Регулирование", "#Блокчейн"])
    def test_unknown(self):
        self.assertEqual(bot.choose_hashtags({"title": "Major announcement"}), ["#Криптовалюты"])
    def test_caption_format(self):
        caption=bot.add_topic_hashtags("⚡ Bitcoin вырос\n\nBTC прибавил 4% за сутки.", {"title":"Bitcoin rises"})
        self.assertEqual(caption, "⚡ Bitcoin вырос\n\nBTC прибавил 4% за сутки.\n\n#Bitcoin #BTC")
        self.assertLessEqual(bot.telegram_caption_length(caption),1024)
    def test_no_extra_tags(self):
        self.assertLessEqual(len(bot.choose_hashtags({"title": "Solana Ethereum Bitcoin and Web3"})),2)
    def test_market(self):
        item={"title": "Bitcoin резко снизился за 15 минут", "type":"market"}
        caption=bot.add_topic_hashtags("⚡ BTC упал\n\nКотировка снизилась.",item)
        self.assertTrue(caption.endswith("#Bitcoin #BTC"))
    def test_long_caption_keeps_one_tag(self):
        # 994 chars + separator + #Криптобезопасность would exceed 1024.
        text="а"*1005
        caption=bot.add_topic_hashtags(text,{"title":"Solana hack drains funds"})
        self.assertTrue(caption.endswith("#Solana"))
        self.assertLessEqual(bot.telegram_caption_length(caption),1024)
    def test_oversized_rejected(self):
        with self.assertRaises(RuntimeError):
            bot.add_topic_hashtags("а"*1020, {"title":"Bitcoin price rises"})
    def test_gpt_injected_tag_rejected(self):
        with self.assertRaises(RuntimeError):
            bot.add_topic_hashtags("Готовый пост #Bitcoin", {"title":"Bitcoin rises"})

if __name__ == '__main__':
    unittest.main()
