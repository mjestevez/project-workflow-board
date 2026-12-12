"""EJE-009: real Board event stream and computed graph animation in Chromium."""
import os
import sys
from unittest.mock import patch

from playwright.sync_api import sync_playwright

sys.argv.insert(1, os.environ.get("FEATURE_FLOW_DIR", "/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow"))
from test_feature_board import BoardCase, HttpBoard


class GraphBrowser(HttpBoard, BoardCase):
    def setUp(self):
        super().setUp()
        self.statuses = {"example": "paused", "other": "queued"}
        original = self.board.snapshot

        def snapshot():
            state = original()
            for feature in state["features"]:
                if feature["id"] in self.statuses:
                    feature["status"] = self.statuses[feature["id"]]
            return state

        mocked = patch.object(self.board, "snapshot", side_effect=snapshot)
        mocked.start()
        self.addCleanup(mocked.stop)
        self.serve()
        self.pw = sync_playwright().start()
        self.addCleanup(self.pw.stop)
        self.browser = self.pw.chromium.launch()
        self.addCleanup(self.browser.close)
        self.page = self.browser.new_page(reduced_motion="no-preference")
        self.page.route("https://**/*", lambda route: route.abort())
        self.page.goto(self.base + "/?t=t")
        self.page.locator('.wires path').first.wait_for(state='attached')
        self.page.wait_for_function("document.querySelectorAll('.wires path').length > 0")

    def styles(self):
        return self.page.locator('.wires path').evaluate_all('''paths => paths.map(p => {
            const s = getComputedStyle(p); return {kind: p.getAttribute('class') || 'normal',
                duration: s.animationDuration, name: s.animationName, offset: s.strokeDashoffset};
        })''')

    def check_variants(self):
        self.assertTrue({'normal', 'side', 'repair'} <= {p['kind'] for p in self.styles()})

    def check_motion(self, duration):
        self.check_variants()
        before = self.styles()
        self.assertTrue(all(p['name'] == 'wire' and p['duration'] == duration for p in before), before)
        self.page.wait_for_timeout(250)
        after = self.styles()
        self.assertTrue(all(a['offset'] != b['offset'] for a, b in zip(before, after)), (before, after))

    def change(self, statuses, selector):
        self.statuses.update(statuses)
        self.page.wait_for_selector(selector, timeout=6000)

    def test_EJE_009_idle(self):
        self.check_motion('3.2s')

    def test_EJE_009_queue(self):
        self.check_motion('3.2s')
        self.page.evaluate("window.wireBefore = document.querySelector('.wires path'); window.animationBefore = wireBefore.getAnimations()[0]")
        self.change({'example': 'queued', 'other': 'paused'}, '.chip[data-id="example"] .badge')
        self.page.wait_for_function("document.querySelector('.chip[data-id=example]').textContent.includes('en cola')")
        self.assertTrue(self.page.evaluate("wireBefore === document.querySelector('.wires path') && animationBefore === wireBefore.getAnimations()[0]"))
        self.check_motion('3.2s')

    def test_EJE_009_transition(self):
        self.check_motion('3.2s')
        self.change({'example': 'working', 'other': 'working'}, '.track.flowing')
        self.page.wait_for_function("document.querySelectorAll('.chip .badge').length >= 2 && [...document.querySelectorAll('.chip')].filter(e => e.textContent.includes('trabajando')).length >= 2")
        self.check_motion('0.8s')
        self.statuses['example'] = 'paused'
        self.page.wait_for_function("document.querySelector('.chip[data-id=example]').textContent.includes('en pausa')")
        self.assertEqual(self.page.locator('.track.flowing').count(), 1)
        self.check_motion('0.8s')
        self.change({'other': 'queued'}, '.track.idle')
        self.check_motion('3.2s')

    def test_EJE_009_reduced_motion(self):
        self.check_motion('3.2s')
        self.page.emulate_media(reduced_motion='reduce')
        self.page.wait_for_function("getComputedStyle(document.querySelector('.wires path')).animationName === 'none'")
        self.assertTrue(all(p['name'] == 'none' for p in self.styles()))
        before = self.styles()
        self.page.wait_for_timeout(250)
        self.assertEqual([p['offset'] for p in before], [p['offset'] for p in self.styles()])
        self.page.emulate_media(reduced_motion='no-preference')
        self.check_motion('3.2s')


if __name__ == '__main__':
    import unittest
    unittest.main()
