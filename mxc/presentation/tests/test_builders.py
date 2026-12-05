from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pptx import Presentation

from presentation.src import build_html as H, build_pptx as D


class BuilderTests(unittest.TestCase):
    def test_bilingual_slides_and_notes_both_validate_cleanly(self):
        en_slides = D.get_localized_slides('en')
        zh_slides = D.get_localized_slides('zh')
        D.validate_layout(en_slides)
        D.validate_layout(zh_slides)
        self.assertEqual(len(D.get_localized_notes('en')), len(en_slides))
        self.assertEqual(len(D.get_localized_notes('zh')), len(zh_slides))
        for k in en_slides:
            self.assertTrue(any('a' <= ch.lower() <= 'z' for ch in D.get_localized_notes('en')[k]))
            self.assertTrue(any(ord(ch) > 0x4E00 for ch in D.get_localized_notes('zh')[k]))

    def test_chinese_demo_studio_localizes_controls_and_explanations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(D, 'slides', {24: []}), patch.object(D, 'notes', {24: '中文备注'}):
                H.build(str(root / 'index.zh.html'), str(root), 1600, lang='zh')
            doc = (root / 'index.zh.html').read_text(encoding='utf-8')
            for expected in ('演示 1 · ProcessContainer', '运行步骤 1', '自动播放', '确认 ProcessContainer 策略可用', '最小权限范围'):
                self.assertIn(expected, doc)
            self.assertNotIn('Least-账号权限范围', doc)

    def test_cover_omits_duration_footer_and_renders_pages_qr_code(self):
        cover_texts = [op.get('text', '') for op in D.slides[0] if op['op'] == 'add_text_box']
        self.assertFalse(any('November 2026' in t or '45 minutes' in t for t in cover_texts))
        self.assertTrue(all(op.get('name') != 'footer_src' for ops in D.slides.values() for op in ops))
        for slide_idx, ops in D.slides.items():
            nums = [op for op in ops if op.get('name') == 'footer_num']
            self.assertEqual(len(nums), 1, f'Slide {slide_idx + 1} missing footer_num')
            self.assertEqual((nums[0]['x'], nums[0]['y']), (D.W - 940000, D.H - 430000))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            url = 'https://huangyingting.github.io/aidlc/mxc/'
            with patch.object(D, 'slides', {0: [], 1: []}), patch.object(D, 'notes', {}):
                H.build(str(root / 'index.html'), str(root), 1600, pages_url=url)
                D.build(str(root / 'deck.pptx'), str(root), pages_url=url)
            doc = (root / 'index.html').read_text(encoding='utf-8')
            self.assertEqual(doc.count('class="a pages-qr-card"'), 1)
            self.assertIn('href="https://huangyingting.github.io/aidlc/mxc/"', doc)
            self.assertIn('huangyingting.github.io/aidlc/mxc', doc)
            self.assertIn('<svg class="pages-qr-svg"', doc)
            self.assertIn('.pages-qr-svg{width:176px;height:176px;', doc)
            prs = Presentation(str(root / 'deck.pptx'))
            self.assertGreaterEqual(len(prs.slides[0].shapes), 5)

    @unittest.skipUnless(shutil.which('node'), 'node is required to syntax-check embedded JS')
    def test_embedded_javascript_has_valid_syntax(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, src in (('deck_only.js', H.DECK_JS), ('public.js', H.PUBLIC_JS), ('deck.js', H.JS)):
                js_path = Path(directory) / name
                js_path.write_text(src, encoding='utf-8')
                subprocess.run(['node', '--check', str(js_path)], check=True)


if __name__ == '__main__':
    unittest.main()
