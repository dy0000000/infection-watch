"""Protect translation coverage, source-data integrity and standalone rendering."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / 'scripts'))
import update


LANGUAGES = ('ko', 'en', 'ja', 'zh-CN')
MARKERS = ('__DATA_JSON__', '__I18N_JSON__', '__APP_JS__')
PLACEHOLDER = re.compile(r'\{[^{}]+\}')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


class TranslationCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.locales = {
            lang: read_json(PROJECT / 'site/locales' / f'{lang}.json')
            for lang in LANGUAGES
        }
        cls.data = read_json(PROJECT / 'site/data.json')

    def assert_same_contract(self, reference, translated, path):
        self.assertIs(type(translated), type(reference), path)
        if isinstance(reference, dict):
            self.assertEqual(set(reference), set(translated), path)
            for key, value in reference.items():
                self.assert_same_contract(value, translated[key], f'{path}.{key}')
        elif isinstance(reference, list):
            self.assertEqual(len(reference), len(translated), path)
            for index, (left, right) in enumerate(zip(reference, translated)):
                self.assert_same_contract(left, right, f'{path}[{index}]')
        elif isinstance(reference, str):
            self.assertTrue(translated.strip(), f'Empty translation: {path}')
            self.assertEqual(
                Counter(PLACEHOLDER.findall(reference)),
                Counter(PLACEHOLDER.findall(translated)),
                f'Interpolation placeholders differ: {path}',
            )

    def test_all_four_languages_have_complete_matching_contracts(self):
        reference = self.locales['ko']
        for lang, locale in self.locales.items():
            with self.subTest(language=lang):
                self.assert_same_contract(reference, locale, lang)
                self.assertEqual(len(locale['csvHeaders']), 8)
                self.assertEqual(len(set(locale['csvHeaders'])), 8)

        soup = BeautifulSoup(
            (PROJECT / 'site/template.html').read_text(encoding='utf-8'),
            'html.parser',
        )
        selectable = [option['value'] for option in soup.select('#language option')]
        self.assertCountEqual(selectable, LANGUAGES)

    def test_every_data_metric_and_group_has_a_translation(self):
        metrics = set(self.data['metrics'])
        groups = {metric['group'] for metric in self.data['metrics'].values()}
        for lang, locale in self.locales.items():
            with self.subTest(language=lang):
                self.assertEqual(set(locale['metrics']), metrics)
                self.assertEqual(set(locale['groups']), groups)
                self.assertEqual(set(locale['units']), {'count', 'per1000', 'percent'})

    def test_template_and_literal_ui_calls_resolve_in_every_language(self):
        template = (PROJECT / 'site/template.html').read_text(encoding='utf-8')
        app = (PROJECT / 'site/app.js').read_text(encoding='utf-8')
        soup = BeautifulSoup(template, 'html.parser')
        markup_keys = {node['data-i18n'] for node in soup.select('[data-i18n]')}
        call_keys = {
            match[1] for match in re.findall(
                r'(?<![\w$])t\(\s*([\'"])([^\'"\n]+)\1', app
            )
        }
        self.assertTrue(markup_keys, 'No translatable markup found')
        self.assertTrue(call_keys, 'No literal translation calls found')
        for lang, locale in self.locales.items():
            with self.subTest(language=lang):
                self.assertFalse(
                    (markup_keys | call_keys) - locale['ui'].keys(),
                    f'Untranslated UI references in {lang}',
                )


class StandaloneRenderingTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        site = self.root / 'site'
        site.mkdir()
        for filename in ('template.html', 'app.js'):
            shutil.copyfile(PROJECT / 'site' / filename, site / filename)
        shutil.copytree(PROJECT / 'site/locales', site / 'locales')
        self.data = read_json(PROJECT / 'site/data.json')
        self.template = (site / 'template.html').read_text(encoding='utf-8')
        root_patch = patch.object(update, 'ROOT', self.root)
        root_patch.start()
        self.addCleanup(root_patch.stop)

    def render_page(self):
        # Rendering must remain usable offline, independently of collection.
        with patch.object(update.requests, 'get', side_effect=AssertionError('Unexpected network request')):
            update.render(self.data)
        html = (self.root / 'site/index.html').read_text(encoding='utf-8')
        return html, BeautifulSoup(html, 'html.parser')

    def test_render_preserves_source_data_and_embeds_all_viewer_assets(self):
        original = deepcopy(self.data)
        html, soup = self.render_page()
        self.assertEqual(self.data, original, 'Rendering mutated source statistics')
        self.assertEqual(json.loads(soup.select_one('script#data').string), original)
        translations = json.loads(soup.select_one('script#translations').string)
        self.assertEqual(set(translations), set(LANGUAGES))
        for lang in LANGUAGES:
            self.assertEqual(
                translations[lang],
                read_json(self.root / 'site/locales' / f'{lang}.json'),
            )
        self.assertEqual(len(soup.find_all('script')), 3)
        self.assertFalse(soup.select('script[src], link[rel="stylesheet"]'))
        self.assertEqual(soup.select_one('#data')['type'], 'application/json')
        self.assertEqual(soup.select_one('#translations')['type'], 'application/json')
        self.assertIn('applyLanguage', soup.find_all('script')[-1].string)
        for marker in MARKERS:
            self.assertNotIn(marker, html)

    def test_source_and_translation_text_cannot_escape_json_script_elements(self):
        hostile = '</ScRiPt><script id="injected">window.injected=true</script><img id="injected-image">'
        # Marker-like source text must also survive literally, not be expanded.
        payload = hostile + ' __APP_JS__ __I18N_JSON__ __DATA_JSON__ <한글> 日本語 简体中文'
        self.data['metrics']['flu_adm']['name'] = payload
        locale_path = self.root / 'site/locales/ja.json'
        locale = read_json(locale_path)
        locale['ui']['heading'] = payload
        locale_path.write_text(json.dumps(locale, ensure_ascii=False), encoding='utf-8')
        original = deepcopy(self.data)
        _, soup = self.render_page()
        self.assertEqual(len(soup.find_all('script')), 3)
        self.assertIsNone(soup.find(id='injected'))
        self.assertIsNone(soup.find(id='injected-image'))
        self.assertEqual(json.loads(soup.select_one('#data').string), original)
        self.assertEqual(
            json.loads(soup.select_one('#translations').string)['ja']['ui']['heading'],
            payload,
        )

    def test_invalid_template_does_not_replace_last_rendered_page(self):
        template_path = self.root / 'site/template.html'
        output_path = self.root / 'site/index.html'
        previous = 'previous valid page'
        for marker in MARKERS:
            for replacement in ('', marker + marker):
                with self.subTest(marker=marker, occurrences=bool(replacement)):
                    output_path.write_text(previous, encoding='utf-8')
                    template_path.write_text(
                        self.template.replace(marker, replacement), encoding='utf-8'
                    )
                    with self.assertRaises(ValueError):
                        update.render(self.data)
                    self.assertEqual(output_path.read_text(encoding='utf-8'), previous)

    def test_embedded_application_cannot_close_its_script_element(self):
        app_path = self.root / 'site/app.js'
        app_path.write_text('// accidental </SCRIPT> terminator', encoding='utf-8')
        with self.assertRaises(ValueError):
            update.render(self.data)
        self.assertFalse((self.root / 'site/index.html').exists())


if __name__ == '__main__':
    unittest.main()
