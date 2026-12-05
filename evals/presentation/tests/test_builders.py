import json
from pathlib import Path
import re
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
            with patch.object(D, 'slides', {23: []}), patch.object(D, 'notes', {23: '中文备注'}):
                H.build(str(root / 'index.zh.html'), str(root), 1600, lang='zh')
            doc = (root / 'index.zh.html').read_text(encoding='utf-8')
            for expected in ('演示一 · Skill 评测', '运行第 1 步', '自动播放', '调用模型之前，先检查所有评测文件', '这一步检查什么', '启动演示一 · Skill 评测'):
                self.assertIn(expected, doc)
            for leftover in ('Replay · recorded run', 'WHAT THIS STEP CHECKS', 'Prove the checks can fail'):
                self.assertNotIn(leftover, doc)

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
            url = 'https://huangyingting.github.io/aidlc/evals/'
            with patch.object(D, 'slides', {0: [], 1: []}), patch.object(D, 'notes', {}):
                H.build(str(root / 'index.html'), str(root), 1600, pages_url=url)
                D.build(str(root / 'deck.pptx'), str(root), pages_url=url)
            doc = (root / 'index.html').read_text(encoding='utf-8')
            self.assertEqual(doc.count('class="a pages-qr-card"'), 1)
            self.assertIn('href="https://huangyingting.github.io/aidlc/evals/"', doc)
            self.assertIn('huangyingting.github.io/aidlc/evals', doc)
            self.assertIn('<svg class="pages-qr-svg"', doc)
            self.assertIn('.pages-qr-svg{width:176px;height:176px;', doc)
            prs = Presentation(str(root / 'deck.pptx'))
            self.assertGreaterEqual(len(prs.slides[0].shapes), 5)

    def test_recording_covers_every_studio_step(self):
        path = Path(__file__).resolve().parents[1] / 'assets' / 'demo-recordings.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        guides = re.search(r'var STEP_GUIDES=\{(.*?)\n\};', H.STUDIO_JS, re.S).group(1)
        for demo in ('skill', 'agents', 'safety', 'lab'):
            block = re.search(demo + r':\[(.*?)\n \]', guides, re.S).group(1)
            step_count = block.count('{label:')
            recorded = data['steps'][demo]
            self.assertEqual(sorted(recorded, key=int), [str(n) for n in range(1, step_count + 1)], demo)
            for step, items in recorded.items():
                kinds = [item['event']['kind'] for item in items]
                self.assertEqual((kinds[0], kinds[-1]), ('step-start', 'step-done'), f'{demo} step {step}')
                self.assertNotIn('\x1b', json.dumps(items), f'{demo} step {step} keeps ANSI codes')

    @unittest.skipUnless(shutil.which('node'), 'node is required to syntax-check embedded JS')
    def test_embedded_javascript_has_valid_syntax(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, src in (('deck_only.js', H.DECK_JS), ('public.js', H.PUBLIC_JS), ('deck.js', H.JS)):
                js_path = Path(directory) / name
                js_path.write_text(src, encoding='utf-8')
                subprocess.run(['node', '--check', str(js_path)], check=True)


if __name__ == '__main__':
    unittest.main()
