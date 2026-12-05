"""Tests for the shared deck framework, run against a minimal fixture deck."""
import base64
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from PIL import Image
from pptx import Presentation
from pptx.util import Emu, Pt

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from deckkit import deck_html as kit_html, deck_pptx as kit_pptx  # noqa: E402


def make_fixture_deck(appear_groups=None, round_surface_cards=False):
    """A tiny deck: one launcher on slide 2, empty Studio, no translations."""
    D = types.ModuleType('fixture_build_pptx')
    D.__dict__.update(EN_NOTES={}, ZH_TEXT_MAP={}, ZH_DEMO_LAUNCHERS={})
    kit_pptx.install(D.__dict__, appear_groups=appear_groups, round_surface_cards=round_surface_cards)
    H = types.ModuleType('fixture_build_html')
    H.__file__ = __file__  # no presentation/assets next to it, so no recordings are embedded
    H.__dict__.update(
        D=D, ZH_TEXT_MAP={}, ZH_DEMO_TEXT_MAP={}, ZH_DEMO_LAUNCHERS={}, REVEAL_ITEMS={},
        DEMO_LAUNCHERS={1: ('demo', '1', 'Launch the demo')},
        LIVE_DEMO='<section id="live-demo" class="live-demo" hidden></section>',
        STUDIO_JS='(function(){})();', DECK_CSS='.fixture{color:red}\n', DEFAULT_DEMO_JS="'demo'",
        STUDIO_TITLE={'en': 'Open the Studio (D)', 'zh': '打开工作台 (D)'},
        DOC_TITLE={'en': 'Fixture deck', 'zh': '示例'},
    )
    kit_html.install(H.__dict__)
    return D, H


D, H = make_fixture_deck()


class FrameworkTests(unittest.TestCase):
    def test_notes_share_content_and_cannot_terminate_the_script(self):
        zh_note = '\u8bb2\u8005\u5907\u6ce8\n</script><script>alert("zh")</script>'
        en_note = 'Speaker note\n</script><script>alert("en")</script>'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(D, 'slides', {0: []}), patch.object(D, 'notes', {0: zh_note}), patch.object(D, 'EN_NOTES', {0: en_note}):
                H.build(str(root / 'index.html'), str(root), 1600, lang='en', alt_href='index.zh.html')
                H.build(str(root / 'index.zh.html'), str(root), 1600, lang='zh', alt_href='index.html')
                D.build(str(root / 'deck.pptx'), str(root), lang='en')
                D.build(str(root / 'deck.zh.pptx'), str(root), lang='zh')
            doc_en = (root / 'index.html').read_text(encoding='utf-8')
            doc_zh = (root / 'index.zh.html').read_text(encoding='utf-8')
            self.assertEqual(json.loads(re.search(r'window\.SLIDE_NOTES=(.*?);</script>', doc_en).group(1)), {'0': en_note})
            self.assertEqual(json.loads(re.search(r'window\.SLIDE_NOTES=(.*?);</script>', doc_zh).group(1)), {'0': zh_note})
            self.assertNotIn(en_note, doc_en)
            self.assertNotIn(zh_note, doc_zh)
            self.assertIn('data-base-href="index.zh.html"', doc_en)
            self.assertIn('data-base-href="index.html"', doc_zh)
            self.assertEqual(Presentation(root / 'deck.pptx').slides[0].notes_slide.notes_text_frame.text, en_note)
            self.assertEqual(Presentation(root / 'deck.zh.pptx').slides[0].notes_slide.notes_text_frame.text, zh_note)

    def test_paragraph_spacing_and_links_survive_both_renderers(self):
        with patch.object(D, 'slides', {}):
            D.tb(0, 0, 0, 3000000, paras=[
                {'text': 'Reference', 'href': 'https://example.com/?a=1&b=2', 'spaceAfterPt': 9},
                {'text': 'Explanation'},
            ], space_after=4)
            operation = D.slides[0][0]
            markup = H.text_html(operation)
            self.assertIn('margin-bottom:12.0px;', markup)
            self.assertIn('href="https://example.com/?a=1&amp;b=2"', markup)
            presentation = Presentation()
            slide = presentation.slides.add_slide(presentation.slide_layouts[6])
            frame = slide.shapes.add_textbox(0, 0, Emu(3000000), Emu(2000000)).text_frame
            D.write_text(frame, operation)
            self.assertEqual(frame.paragraphs[0].space_after, Pt(9))
            self.assertEqual(frame.paragraphs[0].runs[0].hyperlink.address, 'https://example.com/?a=1&b=2')
            D.tb(1, 0, 0, 3000000, paras=[{'text': 'Reference', 'href': 'https://example.com'}])
            self.assertIn('href="https://example.com"', H.text_html(D.slides[1][0]))

    def test_multiline_code_preserves_indentation(self):
        code = '{\n  "nested": {\n    "enabled": true\n  }\n}'
        with patch.object(D, 'slides', {}):
            D.tb(0, 0, 0, 3000000, code, font=D.MF)
            operation = D.slides[0][0]
            markup = H.text_html(operation)
            self.assertIn('white-space:pre-wrap;', markup)
            self.assertIn('    &quot;enabled&quot;: true', markup)
            presentation = Presentation()
            slide = presentation.slides.add_slide(presentation.slide_layouts[6])
            frame = slide.shapes.add_textbox(0, 0, Emu(3000000), Emu(2000000)).text_frame
            D.write_text(frame, operation)
            self.assertEqual(frame.text.replace('\v', '\n'), code)

    def test_image_cache_respects_requested_resolution(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'wide.png'
            Image.new('RGB', (400, 200)).save(path)
            cache = {}
            for maxw in (100, 200):
                uri = H.data_uri(str(path), maxw, cache)
                image = Image.open(io.BytesIO(base64.b64decode(uri.split(',', 1)[1])))
                self.assertEqual(image.size, (maxw, maxw // 2))

    def test_svg_remains_vector_in_html_and_is_contained_in_pptx(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200"/>'
            (root / 'wide.svg').write_bytes(svg)
            Image.new('RGB', (400, 200)).save(root / 'wide.png')
            uri = H.data_uri(str(root / 'wide.svg'), 1600, {})
            self.assertEqual(base64.b64decode(uri.split(',', 1)[1]), svg)
            with patch.object(D, 'slides', {}):
                D.img(0, 'wide.svg', 0, 0, 2000000, 2000000, 'Chart', fit='contain')
                operation = D.slides[0][0]
                self.assertIn('contain-img', H.slide_html(0, [operation], str(root), 1600))
                presentation = Presentation()
                slide = presentation.slides.add_slide(presentation.slide_layouts[6])
                D.add_picture(slide, operation, str(root))
                picture = slide.shapes[0]
                self.assertEqual((picture.left, picture.top, picture.width, picture.height), (0, 500000, 2000000, 1000000))
                self.assertEqual((picture.crop_top, picture.crop_bottom), (0, 0))

    def test_layout_rejects_overlap_and_out_of_bounds(self):
        with patch.object(D, 'slides', {}):
            D.tb(0, 0, 0, 3000000, 'First', cy=500000)
            D.tb(0, 0, 200000, 3000000, 'Second', cy=500000)
            with self.assertRaisesRegex(ValueError, 'textbox overlap'):
                D.validate_layout()
        with patch.object(D, 'slides', {}):
            D.rect(0, D.W - 100000, 0, 200000, 500000)
            with self.assertRaisesRegex(ValueError, 'invalid bounds'):
                D.validate_layout()

    def test_public_pages_build_omits_notes_studio_hud_but_keeps_demo_buttons(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            url = 'https://example.github.io/aidlc/fixture/'
            with patch.object(D, 'slides', {0: [], 1: []}), patch.object(D, 'notes', {0: 'secret note'}), patch.object(D, 'EN_NOTES', {0: 'secret note'}):
                H.build(str(root / 'local.html'), str(root), 1600, pages_url=url, presenter_tools=True)
                H.build(str(root / 'pages.html'), str(root), 1600, pages_url=url, presenter_tools=False)
            local_doc = (root / 'local.html').read_text(encoding='utf-8')
            pages_doc = (root / 'pages.html').read_text(encoding='utf-8')
            for marker in ('id="deck-hud"', 'id="hud-notes-btn"', 'id="hud-demo-btn"', 'id="notes-drawer"', 'window.SLIDE_NOTES', 'secret note', 'toggleNotes'):
                self.assertIn(marker, local_doc)
                self.assertNotIn(marker, pages_doc)
            for kept in ('class="live-demo-trigger"', 'id="live-demo"', 'window.RECORDED_DEMO'):
                self.assertIn(kept, local_doc)
                self.assertIn(kept, pages_doc)
            self.assertIn('isLocalOrigin', local_doc)

    def test_install_requires_deck_settings(self):
        with self.assertRaisesRegex(NameError, 'EN_NOTES'):
            kit_pptx.install({'ZH_TEXT_MAP': {}})
        with self.assertRaisesRegex(NameError, 'STUDIO_JS'):
            kit_html.install({'D': D, 'ZH_TEXT_MAP': {}})

    def test_each_deck_gets_its_own_state(self):
        other, _ = make_fixture_deck()
        with patch.object(D, 'slides', {}):
            D.tb(0, 0, 0, 3000000, 'Only in the first deck')
            self.assertEqual(other.slides, {})
            self.assertEqual(len(D.slides[0]), 1)

    def test_deck_settings_reach_the_html(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(D, 'slides', {0: [], 1: []}), patch.object(D, 'notes', {}):
                H.build(str(root / 'index.html'), str(root), 1600)
            doc = (root / 'index.html').read_text(encoding='utf-8')
        self.assertIn('<title>Fixture deck</title>', doc)
        self.assertIn('title="Open the Studio (D)"', doc)
        self.assertIn('.fixture{color:red}', doc)
        self.assertIn("return 'demo';", doc)
        self.assertIn('data-demo="demo"', doc)

    def test_appear_groups_and_surface_cards_shape_the_pptx(self):
        deck, _ = make_fixture_deck(appear_groups={0: (1, (0, 1))}, round_surface_cards=True)
        deck.rect(0, 0, 0, 2000000, 1000000)
        deck.rect(0, 0, 2000000, 2000000, 1000000)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / 'deck.pptx'
            deck.build(str(out), directory)
            slide = Presentation(out).slides[0]
        self.assertEqual(slide._element.xml.count('nodeType="clickEffect"'), 2)
        self.assertTrue(all(shape.auto_shape_type == 5 for shape in slide.shapes))

    @unittest.skipUnless(shutil.which('node'), 'node is required to syntax-check embedded JS')
    def test_shared_javascript_has_valid_syntax(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, src in (('deck.js', H.DECK_JS), ('presenter.js', H.PRESENTER_JS), ('all.js', H.JS)):
                js_path = Path(directory) / name
                js_path.write_text(src, encoding='utf-8')
                subprocess.run(['node', '--check', str(js_path)], check=True)


if __name__ == '__main__':
    unittest.main()
