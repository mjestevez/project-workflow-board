"""Artifact opening through the real board server in Chromium."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.argv.insert(1, os.environ.get("FEATURE_FLOW_DIR", "/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow"))
from test_feature_board import BoardCase, HttpBoard
from dump_portal_screens import serve, submit


class ArtifactBrowser(HttpBoard, BoardCase):
    def start_browser(self, prototype=True, captures=True, project=False, live=True):
        self.artifact_fixture(prototype, captures, project)
        self.serve()
        pw = sync_playwright().start()
        self.addCleanup(pw.stop)
        browser = pw.chromium.launch(headless=True)
        self.addCleanup(browser.close)
        page = browser.new_page(viewport={"width": 390, "height": 800})
        page.set_default_timeout(10000)
        page.route("https://cdn.jsdelivr.net/**", lambda route: route.fulfill(status=200, content_type="application/javascript", body="window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};"))
        if not live:
            # Tests that simulate updates must not race the initial event stream snapshot.
            page.add_init_script("window.EventSource = class {};")
        page.goto(self.base + "/?t=t")
        page.locator('.chip[data-id="example"]').click()
        return page

    def tab(self, page, name):
        page.locator(f'[data-tab="art:{name}"]').click()

    def test_tabs_track_available_artifacts(self):
        page = self.start_browser(live=False)
        page.evaluate("""() => {
            const f = feature();
            window.savedArtifacts = f.artifacts;
            f.artifacts = f.artifacts.filter(a => a.id === "prototype");
            renderPanel(true);
        }""")
        self.tab(page, "prototype")
        self.assertEqual(page.locator('[data-tab="art:captures"]').count(), 0)
        page.evaluate("feature().artifacts = savedArtifacts; renderPanel(true)")
        self.assertEqual(page.locator('[data-tab="art:prototype"]').get_attribute("aria-pressed"), "true")
        self.tab(page, "captures")
        page.evaluate('feature().artifacts = []; renderPanel(true)')
        self.assertEqual(page.locator('[data-tab="summary"]').get_attribute("aria-pressed"), "true")

    def test_project_review_has_separate_tabs_on_mobile_and_desktop(self):
        page = self.start_browser(project=True)
        body = page.locator("#p-body")
        self.assertIn("Pausa persistente", body.inner_text())
        self.assertTrue(page.locator(".preview-app").is_visible())
        extra = ("Diseño del proyecto", "Prueba de recarga", "Orden correcto", "18 min", "12.400 tokens")
        for text in extra:
            self.assertNotIn(text, body.inner_text())
        body.get_by_text("Más información", exact=True).click()
        for text in extra:
            self.assertIn(text, page.locator("#p-body").inner_text())
        self.assertEqual(page.locator(".preview-app").get_attribute("href"), "https://demo.test/clock")
        page.locator(".design-note summary").click()
        page.wait_for_function("document.querySelector('.design-note img').naturalWidth > 0")
        for width in (320, 390, 641, 1440, 960):
            page.set_viewport_size(dict(width=width, height=900))
            page.evaluate("document.documentElement.style.zoom = " + ("2" if width == 960 else "1"))
            self.assertEqual(page.locator('[data-tab="visual"]').count(), 0)
            for name, label in (("prototype", "Prototipo"), ("captures", "Capturas")):
                button = page.locator(f'[data-tab="art:{name}"]')
                self.assertEqual(button.inner_text(), label)
                button.press("Enter")
                self.assertEqual(button.get_attribute("aria-pressed"), "true")
                self.assertEqual(page.locator(".visual-mode,.comparison").count(), 0)
                frame = page.frame_locator("#p-body iframe")
                if name == "prototype":
                    frame.get_by_text("18:05").wait_for()
                else:
                    frame.locator("figure img").first.wait_for()
                    self.assertEqual(frame.locator("figure img").count(), 4)
                self.assertEqual(page.locator("#p-body iframe").count(), 1)
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                page.evaluate("renderPanel(false)")
                self.assertTrue(button.evaluate("el => el === document.activeElement"))

    def test_prototype_isolation(self):
        page = self.start_browser(project=True)
        self.tab(page, "prototype")
        page.frame_locator("#p-body iframe").locator('body[data-isolated="yes"]').wait_for()
        self.assertNotEqual(page.title(), "intrusión")
        base = "/api/features/example/artifacts/"
        self.assertEqual(self.http("GET", base + "prototype/%2e%2e/screenshots/image.png")[0], 409)
        self.assertEqual(self.http("GET", base + "unknown/image.png")[0], 409)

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
        active = {"example": {"port": int(self.base.rsplit(":", 1)[1]), "token": "t"}}
        with tempfile.TemporaryDirectory() as directory:
            with serve(Path(directory), password, {"active": active}) as origin, sync_playwright() as pw:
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
