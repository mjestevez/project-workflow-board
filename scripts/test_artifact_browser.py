"""Artifact opening through the real board server in Chromium."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import sync_playwright

sys.argv.insert(1, os.environ.get("FEATURE_FLOW_DIR", "/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow"))
from test_feature_board import BoardCase, HttpBoard
from dump_portal_screens import portal, serve, submit


class ArtifactBrowser(HttpBoard, BoardCase):
    def start_browser(self, prototype=True, captures=True):
        self.artifact_fixture(prototype, captures)
        self.serve()
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        browser = pw.chromium.launch(headless=True)
        self.addCleanup(browser.close)
        page = browser.new_page(viewport={"width": 390, "height": 800})
        page.set_default_timeout(10000)
        page.route("https://cdn.jsdelivr.net/**", lambda route: route.fulfill(status=200, content_type="application/javascript", body="window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};"))
        page.goto(self.base + "/?t=t")
        page.locator('.chip[data-id="example"]').click()
        return page

    def tab(self, page, name):
        page.locator(f'[data-tab="art:{name}"]').click()

    def test_EJE_008_prototipo(self):
        page = self.start_browser()
        self.tab(page, "prototype")
        action = page.get_by_test_id("prototipo.acciones.abrir")
        action.wait_for()
        page.keyboard.press("Tab")
        action.focus()
        self.assertTrue(action.evaluate("el => el.matches(':focus-visible')"))
        with page.expect_popup() as popup:
            page.keyboard.press("Enter")
        opened = popup.value
        opened.wait_for_load_state()
        self.assertIn("prototype completo", opened.locator("h1").inner_text())
        self.assertFalse(page.is_closed())
        self.assertEqual(opened.evaluate("window.opener"), None)

    def test_EJE_008_capturas(self):
        page = self.start_browser()
        self.tab(page, "captures")
        with page.expect_popup() as popup:
            page.get_by_test_id("capturas.acciones.abrir").click()
        opened = popup.value
        opened.wait_for_load_state()
        self.assertIn("screenshots completo", opened.locator("h1").inner_text())
        opened.wait_for_function("document.querySelector('img').complete && document.querySelector('img').naturalWidth > 0")
        self.assertFalse(page.is_closed())

    def test_EJE_008_capturas_sesion_portal(self):
        self.artifact_fixture()
        self.serve()
        password = "temporary-password"
        with tempfile.TemporaryDirectory() as directory, patch.object(
                portal.Catalog, "active", return_value={"port": int(self.base.rsplit(":", 1)[1]), "token": "t"}):
            with serve(Path(directory), password) as origin, sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                context = browser.new_context(ignore_https_errors=True, viewport={"width": 390, "height": 800})
                page = context.new_page()
                page.route("https://cdn.jsdelivr.net/**", lambda route: route.fulfill(status=200, content_type="application/javascript", body="window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};"))
                page.goto(origin + "/")
                submit(page, password, 303)
                page.goto(origin + "/boards/example/")
                page.locator('.chip[data-id="example"]').click()
                self.tab(page, "captures")
                with page.expect_popup() as popup:
                    page.get_by_test_id("capturas.acciones.abrir").click()
                opened = popup.value
                opened.wait_for_load_state()
                self.assertIn("screenshots completo", opened.locator("h1").inner_text())
                opened.wait_for_function("document.querySelector('img').complete && document.querySelector('img').naturalWidth > 0")
                self.assertFalse(page.is_closed())
                self.assertEqual(opened.evaluate("window.opener"), None)
                isolated = browser.new_context(ignore_https_errors=True)
                self.assertEqual(isolated.request.get(opened.url).status, 401)
                isolated.close()
                context.close()
                browser.close()

    def test_EJE_008_ausencia(self):
        page = self.start_browser(prototype=False, captures=True)
        self.tab(page, "prototype")
        self.assertEqual(page.get_by_test_id("prototipo.acciones.abrir").count(), 0)
        self.assertTrue(page.locator('.shots img').first.is_visible())
        self.tab(page, "captures")
        page.get_by_test_id("capturas.acciones.abrir").wait_for()
        self.assertTrue(page.get_by_test_id("capturas.acciones.abrir").is_visible())
        folder = Path(self.board.load("example")["path"]) / "docs/features/example"
        (folder / "prototype/prototype.html").write_text("<html>prototipo</html>")
        (folder / "screenshots/captures.html").unlink()
        page.reload()
        page.locator('.chip[data-id="example"]').click()
        self.tab(page, "captures")
        self.assertEqual(page.get_by_test_id("capturas.acciones.abrir").count(), 0)
        self.assertTrue(page.locator('.shots img').first.is_visible())
        self.tab(page, "prototype")
        page.get_by_test_id("prototipo.acciones.abrir").wait_for()
        self.assertTrue(page.get_by_test_id("prototipo.acciones.abrir").is_visible())

    def test_EJE_008_contenido(self):
        page = self.start_browser()
        for name in ("prototype", "captures"):
            self.tab(page, name)
            frame = page.frame_locator('iframe')
            self.assertIn("completo", frame.locator("h1").inner_text())
        page.locator('[data-tab="summary"]').click()
        self.assertTrue(page.locator('#p-body').is_visible())


if __name__ == "__main__":
    unittest.main()
