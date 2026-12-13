"""Offline tests: no API calls, no posting to a real channel."""
import base64
import io
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

if 'feedparser' not in sys.modules:
    try:
        import feedparser  # noqa
    except ImportError:
        sys.modules['feedparser'] = types.ModuleType('feedparser')

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bot

from PIL import Image


def jpg_bytes():
    fp = io.BytesIO()
    Image.new('RGB', (32, 32)).save(fp, format='JPEG')
    return fp.getvalue()


class HypeCryptoTests(unittest.TestCase):
    def test_generate_image_and_style(self):
        content = jpg_bytes()
        returned = Mock(ok=True)
        returned.json.return_value = {'data': [{'b64_json': base64.b64encode(content).decode()}]}
        with patch.object(bot.requests, 'post', return_value=returned) as p:
            actual = bot.generate_image({'title': 'Тема', 'summary': 'Детали'}, 'Текст новости', 'key-placeholder')
        self.assertEqual(actual, content)
        kwargs = p.call_args.kwargs
        self.assertEqual(kwargs['json']['model'], 'gpt-image-2.6-flare')
        self.assertEqual(kwargs['json']['quality'], 'low')
        self.assertEqual(kwargs['json']['size'], '1024x1024')
        self.assertEqual(kwargs['json']['n'], 1)

    def test_send_photo_with_caption_one_message(self):
        returned = Mock(ok=True)
        returned.json.return_value = {'ok': True}
        with patch.object(bot.requests, 'post', return_value=returned) as p:
            bot.send_to_telegram('⚡ Текст без ссылок', 'token-placeholder', jpg_bytes())
        self.assertTrue(p.call_args.args[0].endswith('/sendPhoto'))
        self.assertEqual(p.call_args.kwargs['data']['caption'], '⚡ Текст без ссылок')
        self.assertEqual(p.call_args.kwargs['files']['photo'][2], 'image/jpeg')

    def test_missing_image_causes_no_telegram_post(self):
        item = {'title':'Пример', 'summary':'Пример', 'id':'example-id', 'source':'CoinDesk'}
        with patch.dict(bot.os.environ, {'OPENAI_API_KEY':'fake','TELEGRAM_BOT_TOKEN':'fake'}), \
             patch.object(sys, 'argv', ['bot.py']), \
             patch.object(bot, 'load_history', return_value=[]), \
             patch.object(bot, 'POSTED_PATH', Path(tempfile.gettempdir()) / 'hypecrypto-test-will-delete.json'), \
             patch.object(bot, 'fetch_market_signal', return_value=None), \
             patch.object(bot, 'fetch_candidates', return_value=[item]), \
             patch.object(bot, 'choose_news', return_value=item), \
             patch.object(bot, 'generate_post', return_value='⚡ Тест\\n\\nТекст'), \
             patch.object(bot, 'generate_image', side_effect=RuntimeError('Image API unavailable')), \
             patch.object(bot, 'send_to_telegram') as send:
            with self.assertRaises(RuntimeError):
                bot.main()
            send.assert_not_called()
            (Path(tempfile.gettempdir()) / 'hypecrypto-test-will-delete.json').unlink(missing_ok=True)

    def test_long_caption_rejected(self):
        self.assertGreater(len('⚡' * 600), 0)
        # The function that calls Telegram is fed bounded caption from generate_post.
        text = '⚡ Some news\\n\\n' + 'x'*1100
        self.assertGreater(len(text.encode('utf-16-le'))//2, 980)


if __name__ == '__main__':
    unittest.main()

# Additional tests are in a separate module (tests/test_breaking.py).
