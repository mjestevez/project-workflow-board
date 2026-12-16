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
    def start_browser(self, prototype=True, captures=True, comparison=None):
        self.artifact_fixture(prototype, captures, comparison)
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
        page.locator('[data-tab="visual"]').click()
        page.get_by_role("combobox", name="Vista").select_option(name)

    def test_visual_tab_tracks_available_artifacts(self):
        page = self.start_browser(comparison="full")
        page.evaluate("""() => {
            const f = feature();
            window.savedVisuals = {artifacts:f.artifacts, pairs:f.pairs};
            f.artifacts = f.artifacts.filter(a => a.id !== 'captures');
            f.pairs = [];
            renderPanel(true);
        }""")
        visual = page.locator('[data-tab="visual"]')
        self.assertEqual(visual.inner_text(), "Prototipo")
        visual.click()
        page.frame_locator("#p-body iframe").get_by_text("En pausa").wait_for()
        page.evaluate("Object.assign(feature(), savedVisuals); renderPanel(false)")
        self.assertEqual(visual.inner_text(), "Comparación")
        self.assertEqual(visual.get_attribute("aria-pressed"), "true")
        self.assertEqual(page.locator('#tabs [data-tab="compare"], #tabs [data-tab="art:captures"], #tabs [data-tab="art:prototype"]').count(), 0)
        page.locator(".pair iframe").wait_for()
        self.tab(page, "captures")
        page.frame_locator("#p-body iframe").locator("img").first.wait_for()
        self.tab(page, "prototype")
        page.frame_locator("#p-body iframe").get_by_text("En pausa").wait_for()

    def test_EJE_012_pareja(self):
        page = self.start_browser(comparison="full")
        for text in ("Prueba de recarga", "Orden correcto", "18 min", "12.400 tokens"):
            self.assertIn(text, page.locator("#p-body").inner_text())
        def reachable(selector):
            for item in page.locator(selector).all():
                item.scroll_into_view_if_needed()
                self.assertTrue(item.evaluate("""el => {
                    const {x,y,width,height} = el.getBoundingClientRect();
                    return x >= 0 && x+width <= innerWidth+1 && y >= 0 && y+height <= innerHeight+1
                      && el.contains(document.elementFromPoint(x+width/2,y+height/2));
                }"""), item.inner_text())

        for width in (390, 639, 641, 1440, 960):
            page.set_viewport_size({"width":width, "height":900})
            page.evaluate("document.documentElement.style.zoom = " + ("2" if width == 960 else "1"))
            reachable("#p-body h3, #p-foot [data-act]")
            page.locator('[data-tab="visual"]').press("Enter")
            reachable(".visual-mode select, .comparison select, .comparison figcaption:visible, .pair-switch button:visible, #p-foot [data-act]")
            for name in ("Pantalla", "Estado", "Tamaño"):
                select = page.get_by_role("combobox", name=name)
                select.press({"Pantalla": "r", "Estado": "p", "Tamaño": "s"}[name])
                self.assertEqual(select.input_value(), {"Pantalla":"Reloj", "Estado":"Pausa", "Tamaño":"stress"}[name])
                self.assertTrue(select.evaluate("el => el.matches(':focus-visible')"))
            page.frame_locator(".pair iframe").get_by_text("Detenido").wait_for()
            page.wait_for_function("document.querySelector('.pair img').naturalWidth > 0")
            self.assertIn("view-3.png", page.locator(".pair img").get_attribute("src"))
            page.evaluate("renderPanel(true)")
            self.assertEqual(select.input_value(), "stress")
            self.assertTrue(select.evaluate("el => el === document.activeElement"))
            if width <= 640:
                self.assertFalse(page.locator(".pair img").is_visible())
                page.locator('button[data-side="capture"]').click()
                self.assertTrue(page.locator(".pair img").is_visible())
                self.assertFalse(page.locator(".pair iframe").is_visible())
                page.locator('button[data-side="prototype"]').click()
                self.assertEqual(select.input_value(), "stress")
            else:
                self.assertTrue(page.locator(".pair img").is_visible())
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            page.locator('[data-tab="summary"]').click()

    def test_EJE_012_incompleta(self):
        page = self.start_browser(comparison="partial")
        self.assertEqual(page.locator('[data-tab="visual"]').inner_text(), "Evidencias")
        page.locator('[data-tab="visual"]').click()
        self.assertIn("no coinciden", page.locator("#p-body").inner_text())
        self.assertEqual(page.locator(".visual-mode select").input_value(), "captures")
        self.assertEqual(page.locator(".visual-mode option").count(), 2)
        for key in ("prototype", "captures"):
            self.tab(page, key)
            with page.expect_popup() as popup:
                page.locator("[data-artifact-action] a").click()
            popup.value.close()

    def test_EJE_012_aislamiento(self):
        page = self.start_browser(comparison="full")
        page.locator('[data-tab="visual"]').click()
        page.frame_locator(".pair iframe").locator('body[data-isolated="yes"]').wait_for()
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
