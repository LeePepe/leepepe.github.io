#!/usr/bin/env python3
"""Focused catalog and persisted observation regressions (stdlib + Node.js)."""
from contextlib import ExitStack
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_site


class DemoTests(unittest.TestCase):
    def test_demo_portal_removes_stacked_empty_shells_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            portal = root / 'demos/xhs-study-switch-ac/index.html'
            portal.parent.mkdir(parents=True)
            candidate = '<main><article data-variant="v01">Keep candidate</article></main>'
            portal.write_text(
                '<!doctype html><html><head><title>Fixture</title></head><body>\n'
                + '<div class="shell">\n</div>\n' * 22
                + '<div class="shell"><header class="site-header legacy">Old wrapped header</header></div>\n'
                + '<header class="site-header">Old bare header</header>\n'
                + candidate + '</body></html>'
            )
            with patch.object(build_site, 'REPO_ROOT', root):
                build_site.adapt_demo_portals()
                first = portal.read_bytes()
                build_site.adapt_demo_portals()
                self.assertEqual(portal.read_bytes(), first)
            source = first.decode()
            self.assertIsNone(re.search(r'<div class="shell">\s*</div>', source))
            self.assertEqual(source.count('<div class="shell">'), 1)
            self.assertEqual(source.count('<header class="site-header'), 1)
            self.assertEqual(source.count('href="/assets/blog.css"'), 1)
            self.assertNotIn('Old wrapped header', source)
            self.assertNotIn('Old bare header', source)
            self.assertIn(candidate, source)

    def test_learn_manifest_preserves_all_23_published_articles(self):
        manifest = build_site.REPO_ROOT / 'learn/articles-manifest.json'
        self.assertEqual(json.loads(manifest.read_text()), build_site.LEARN_ARTICLES)
        self.assertEqual(len(build_site.LEARN_ARTICLES), 23)
        self.assertEqual(build_site.load_learn_articles(), build_site.LEARN_ARTICLES)

    def test_learn_manifest_merges_partial_updates_and_incremental_articles(self):
        base = deepcopy(build_site.LEARN_ARTICLES)
        incremental = dict(base[-1], num='24', slug='new-published-article', sources=['concepts/new-published-article.md'])
        update = {'slug': base[0]['slug'], 'teaser': 'Updated published teaser'}
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / 'articles-manifest.json'
            self.assertEqual(build_site.load_learn_articles(manifest), base)
            manifest.write_text(json.dumps([update, incremental, {'slug': incremental['slug'], 'title': 'Updated title'}]))
            merged = build_site.load_learn_articles(manifest)
            self.assertEqual(len(merged), 24)
            self.assertEqual(merged[0], dict(base[0], teaser=update['teaser']))
            self.assertEqual(merged[1:23], base[1:])
            self.assertEqual(merged[-1], dict(incremental, title='Updated title'))
            self.assertEqual(build_site.load_learn_articles(manifest), merged)
            merged[0]['tags'].append('Do not mutate the base')
            self.assertEqual(build_site.LEARN_ARTICLES, base)
            for invalid in ({'articles': []}, [None], [{'slug': 'incomplete'}]):
                manifest.write_text(json.dumps(invalid))
                with self.assertRaises(ValueError):
                    build_site.load_learn_articles(manifest)

    def test_learn_index_and_post_navigation_share_newest_first_order(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root = Path(directory)
            articles = deepcopy(build_site.LEARN_ARTICLES)
            articles[8]['num'] = '9'
            incremental = dict(articles[-1], num='100', slug='older-published-article', updated='2020-01-01')
            (root / 'learn').mkdir()
            (root / 'learn/articles-manifest.json').write_text(json.dumps([
                {'slug': articles[0]['slug'], 'teaser': 'Persisted update'},
                {'slug': articles[8]['slug'], 'num': '9'}, incremental,
            ]))
            for name, value in {
                'REPO_ROOT': root, 'LEARN_DIR': root / 'learn',
                'THOUGHTS_DIR': root / 'thoughts', 'VAULT_THOUGHTS_DIR': root / 'no-thoughts',
            }.items():
                stack.enter_context(patch.object(build_site, name, value))
            stack.enter_context(patch.object(build_site, 'STRUCTURED_SERIES', []))
            stack.enter_context(patch.object(build_site, 'build_structured_series', return_value=[]))
            stack.enter_context(patch.object(build_site, 'parse_learn_article', return_value=([], '<p>Fixture</p>', 7)))
            for name in (
                'build_home_page', 'build_series_index_page', 'build_series_detail_pages',
                'build_archive_page', 'build_tags_page', 'build_about_page', 'build_vault_page',
                'build_demos_index_page', 'build_404_page', 'build_feed_xml',
            ):
                stack.enter_context(patch.object(build_site, name))
            stack.enter_context(patch('builtins.print'))
            build_site.main()
            index = (root / 'learn/index.html').read_text()
            items = sorted(articles + [incremental], key=lambda a: (a['updated'], int(a['num'])), reverse=True)
            self.assertEqual([a['num'] for a in items[:3]], ['23', '22', '21'])
            self.assertIn('Persisted update', index)
            positions = [index.index(f'href="/learn/{a["slug"]}/"') for a in items]
            self.assertEqual(positions, sorted(positions))
            for i, article in enumerate(items):
                source = (root / 'learn' / article['slug'] / 'index.html').read_text()
                nav = re.search(r'<nav class="post-nav".*?</nav>', source, re.S)[0]
                for direction, neighbor in (
                    ('prev', items[i - 1] if i > 0 else None),
                    ('next', items[i + 1] if i + 1 < len(items) else None),
                ):
                    if neighbor:
                        self.assertIn(f'class="{direction}" href="/learn/{neighbor["slug"]}/"', nav)
                    else:
                        self.assertNotIn(f'class="{direction}"', nav)

    def test_vault_directory_resolves_either_supported_name(self):
        with tempfile.TemporaryDirectory() as directory:
            personal = Path(directory)
            fallback = personal / 'knowledge'
            fallback.mkdir()
            self.assertEqual(build_site.resolve_vault_dir(personal), fallback.resolve())
            preferred = personal / 'knowledge-vault'
            preferred.symlink_to(fallback, target_is_directory=True)
            self.assertEqual(build_site.resolve_vault_dir(personal), fallback.resolve())
            preferred.unlink()
            preferred.mkdir()
            self.assertEqual(build_site.resolve_vault_dir(personal), preferred.resolve())
            fallback.rmdir()
            self.assertEqual(build_site.resolve_vault_dir(personal), preferred.resolve())

    def test_xhs_ops_surfaces_have_accessible_contrast_in_both_themes(self):
        root = build_site.REPO_ROOT
        source = (root / 'demos/xhs-ai-account-ops/index.html').read_text()
        css = re.search(r'<style>(.*?)</style>', source, re.S)[1]
        provider = (root / 'assets/colors.css').read_text()
        strata = (root / 'assets/strata-theme.css').read_text()

        def declarations(text):
            return dict(re.findall(r'([\w-]+)\s*:\s*([^;{}]+);', text))

        def rule(selector):
            return declarations(re.search(re.escape(selector) + r'\s*\{([^}]+)\}', css)[1])

        def luminance(color):
            digits = color.lstrip('#')
            if len(digits) == 3:
                digits = ''.join(c * 2 for c in digits)
            rgb = [int(digits[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            return sum((c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) * weight
                       for c, weight in zip(rgb, (.2126, .7152, .0722)))

        for theme in ('light', 'dark'):
            tokens = declarations(re.search(r'\{([^}]+)\}', provider)[1])
            aliases = declarations(re.search(r'\{([^}]+)\}', strata)[1])
            if theme == 'dark':
                tokens.update(declarations(re.search(r'\[data-lp-theme="dark"\]\s*\{([^}]+)\}', provider)[1]))
                aliases.update(declarations(re.search(r'\[data-lp-theme="dark"\]\s*\{([^}]+)\}', strata)[1]))
            tokens.update(aliases)
            tokens.update(rule(':root'))

            def resolve(color):
                while color.startswith('var('):
                    color = tokens[color[4:-1]]
                return color

            pairs = [
                ('.pill', '.pill'), ('.pill.green', '.pill.green'), ('.pill.amber', '.pill.amber'),
                ('.btn', '.btn'), ('.btn', '.btn:hover'),
                ('.btn[aria-pressed="true"], .btn.primary', '.btn[aria-pressed="true"], .btn.primary'),
                ('.btn.star[aria-pressed="true"]', '.btn.star[aria-pressed="true"]'),
                ('.candidate-btn', '.candidate-btn'),
                ('.candidate-btn[aria-selected="true"]', '.candidate-btn[aria-selected="true"]'),
                ('.cover-meta', '.cover-frame'), ('.notes', '.notes'), ('.close-btn', '.close-btn'),
            ]
            for foreground, background in pairs:
                with self.subTest(theme=theme, foreground=foreground, background=background):
                    a = luminance(resolve(rule(foreground)['color']))
                    b = luminance(resolve(rule(background)['background']))
                    self.assertGreaterEqual((max(a, b) + .05) / (min(a, b) + .05), 4.5)
        for selector in ('.pill', '.filter-group', '.btn', '.btn:hover', '.weight-bar', '.candidate-btn', '.cover-frame', '.notes', '.close-btn'):
            with self.subTest(selector=selector):
                self.assertTrue(rule(selector)['background'].startswith('var('))

    def test_home_sidebar_describes_live_vault_without_retired_screenshots(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(build_site, 'REPO_ROOT', root):
                build_site.build_home_page([], [], [], [], {})
            source = (root / 'index.html').read_text()
            self.assertNotIn('实测截图', source)
            self.assertIn('色彩样板', source)
            self.assertIn('交互舞台', source)

    def test_scans_active_gallery_metadata_not_helpers_or_nested_rounds(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sources = {
                'new-goal/index.html': '<title>A &amp; B</title><article data-variant="v01" data-category="pulse">macOS</article>',
                'another/index.html': '<script id="gallery-config" type="application/json">' + json.dumps({'cards': [{'category': 'voice', 'id': 'v02', 'platform': 'mobile', 'round': 3}]}) + '</script>',
                '_helper/index.html': '<article data-category="x" data-variant="v01"></article>',
                'retired/index.html': '<script id="gallery-config">{"active":false,"cards":[{"category":"old","id":"v01"}]}</script>',
                'new-goal/round/index.html': '<article data-category="x" data-variant="v01"></article>',
                '_sync_notes.html': '<title>Extraction helper</title>',
            }
            for name, text in sources.items():
                target = root / 'demos' / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)
            with patch.object(build_site, 'REPO_ROOT', root):
                projects = build_site.scan_demo_projects()
            self.assertEqual([p['goal'] for p in projects], ['another', 'new-goal'])
            self.assertEqual(projects[0]['platforms'], ['mobile'])
            self.assertEqual(projects[1]['title'], 'A & B')
            self.assertEqual(projects[1]['categories'], ['pulse'])
            self.assertEqual(projects[1]['platforms'], ['macos'])

    def test_group_id_fallback_malformed_config_and_round_deduplication(self):
        cases = {
            'broken': '<script id="gallery-config">{invalid</script>',
            'empty': '<script id="gallery-config">{"cards":[]}</script>',
            'nonobject': '<script id="gallery-config">null</script>',
            'unusable': '<script id="gallery-config">{"cards":[null,{"id":"x"},{"category":"pulse","id":"v02","round":[]},{"category":"","id":"v03"}]}</script>',
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for goal, prefix in cases.items():
                target = root / 'demos' / goal / 'index.html'
                target.parent.mkdir(parents=True)
                target.write_text(prefix + '<article data-group="pulse" data-id="v01" data-round="5"></article>' * 2 + '<article data-group="pulse" data-id="v01" data-round="4"></article><article data-group="pulse" data-id="current"></article>')
            target = root / 'demos' / 'config' / 'index.html'
            target.parent.mkdir(parents=True)
            target.write_text('<script id="gallery-config">{"cards":[{"group":"roi","variant":"v02","round":5,"platform":"macos"},{"group":"roi","variant":"v02","round":5},{"group":"roi","variant":"current","reference":true}]}</script>')
            with patch.object(build_site, 'REPO_ROOT', root):
                projects = {p['goal']: p for p in build_site.scan_demo_projects()}
            for goal in cases:
                self.assertEqual([(c['category'], c['id'], c['round']) for c in projects[goal]['cards']], [('pulse', 'v01', '5'), ('pulse', 'v01', '4')])
            self.assertEqual(len(projects['config']['cards']), 1)
            self.assertEqual(projects['config']['cards'][0]['id'], 'v02')

    def test_legacy_hyphenated_state_and_throwing_storage_are_read_only(self):
        javascript = build_site.DEMOS_SCRIPT + r'''
const value = JSON.stringify({a:{category:'pulse',id:'v01',selected:true,notes:'完整\\n笔记'}});
const storage = {getItem:key => key === 'design-gallery-legacy' ? value : null};
const denied = {getItem:() => {throw new Error('denied')}, get length(){throw new Error('denied')}};
console.log(JSON.stringify({legacy:module.exports.readEntries({goal:'legacy'},storage), denied:module.exports.readEntries({goal:'aidash-cards-redesign'},denied)}));
'''
        result = json.loads(subprocess.check_output(['node', '-e', javascript], text=True))
        self.assertTrue(result['legacy'][0]['selected'])
        self.assertEqual(result['legacy'][0]['notes'], '完整\\n笔记')
        self.assertEqual(result['denied'], [])

    def test_reimported_markdown_titles_and_unsafe_palette_render_safely(self):
        manifest = json.loads((build_site.REPO_ROOT / 'vault/manifest.json').read_text())
        for collection in ('cards', 'patterns'):
            for item in manifest[collection]:
                if item['id'] in ('IP-006', 'IP-007', 'MP-007', 'TC-001', 'LN-001', 'MI-007'):
                    item['name'] = '**说法**：CRON <script>bad</script>'
        next(card for card in manifest['cards'] if card['id'] == 'VS-005')['semantic_palette'] = [{'hex':'red;\" onmouseover=\"alert(1)', 'role':'unsafe'}]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'vault').mkdir()
            (root / 'vault/manifest.json').write_text(json.dumps(manifest))
            with patch.object(build_site, 'REPO_ROOT', root):
                build_site.build_vault_page()
            source = (root / 'vault/index.html').read_text()
            self.assertNotIn('<h3>**说法**', source)
            self.assertIn('<h3>零术语人话表达 (Plain-Language Microcopy)</h3>', source)
            self.assertNotIn('style="--swatch:red;', source)
            self.assertNotIn('id="vault-shots"', source)

    def test_reads_both_storage_formats_and_keeps_every_full_note(self):
        saved = {
            'aidash-cards-r2:selection:select-scheduled-pulse': 'v02',
            'aidash-cards-r2:star:skills-context-roi:v03': '1',
            'aidash-cards-r2:star:skills-context-roi:v04': '0',
            'aidash-cards-r2:note:skills-context-roi:v04': 'First line\n完整观察 <script> stays text',
            'aidash-cards-r2:note:scheduled-pulse:v01': '   ',
            'design-gallery:voxpocket-holistic-redesign': json.dumps({
                '["voice",2,"v01"]': {'category': 'voice', 'round': 2, 'id': 'v01', 'selected': True, 'notes': 'Round 2\n全文'},
                '["voice",3,"v01"]': {'category': 'voice', 'round': 3, 'id': 'v01', 'starred': True, 'notes': 'Round 3 notes'},
                'broken': None,
            }),
            'design-gallery:broken': '{invalid',
        }
        javascript = build_site.DEMOS_SCRIPT + '\n' + r'''
const values = SAVED;
const keys = Object.keys(values), storage = {length: keys.length, key: i => keys[i], getItem: key => values[key] || null};
const projects = [{goal:'aidash-cards-redesign',categories:['scheduled-pulse','skills-context-roi']}, {goal:'voxpocket-holistic-redesign',categories:['voice']}];
console.log(JSON.stringify({summaries: projects.map(p => module.exports.summarize(p,module.exports.readEntries(p, storage))), broken: module.exports.readEntries({goal:'broken'}, storage), denied: module.exports.readEntries(projects[0], null), unchanged: JSON.stringify(values) === JSON.stringify(SAVED)}));
'''.replace('SAVED', json.dumps(saved))
        result = json.loads(subprocess.check_output(['node', '-e', javascript], text=True))
        aidash, voice = result['summaries']
        self.assertEqual(aidash['counts'], {'notes': 1, 'starred': 1, 'selected': 1})
        self.assertIn('选择：v02', aidash['text'])
        self.assertIn('收藏：v03', aidash['text'])
        self.assertIn(saved['aidash-cards-r2:note:skills-context-roi:v04'], aidash['text'])
        self.assertEqual(voice['counts'], {'notes': 2, 'starred': 1, 'selected': 1})
        self.assertIn('r2/v01', voice['text'])
        self.assertIn('r3/v01', voice['text'])
        self.assertIn('Round 2\n全文', voice['text'])
        self.assertEqual(result['broken'], [])
        self.assertEqual(result['denied'], [])
        self.assertTrue(result['unchanged'])


if __name__ == '__main__':
    unittest.main()
