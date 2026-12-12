"""Cross-screen checks using the production templates and an isolated project."""
import os
import sys
import unittest
from unittest.mock import Mock

from playwright.sync_api import sync_playwright

from render_ui_catalog import portal, render

sys.argv.insert(1, os.environ.get("FEATURE_FLOW_DIR", "../project-workflow-skills/plugins/project-workflow/skills/feature-flow"))
from test_feature_board import BoardCase, HttpBoard


class VisualSystem(HttpBoard, BoardCase):
    def test_OPE_002_return_only_when_hosted_board_is_closed(self):
        root = "https://panel.test/boards/example/"
        closed = False
        snapshot = self.board.snapshot()

        def serve(route):
            url = route.request.url
            if url == root:
                return route.fulfill(content_type="text/html", body=portal.engine.board_html())
            if url == "https://panel.test/":
                return route.fulfill(content_type="text/html", body="<h1>Tableros</h1>")
            if url == root + "api/state":
                return route.fulfill(status=404) if closed else route.fulfill(json=snapshot)
            if url == root + "api/close":
                return route.fulfill(json={**snapshot, "closing": "idle"})
            return route.fulfill(status=503)

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.set_default_timeout(5000)
            page.route("**/*", serve)
            page.add_init_script("window.EventSource = class { constructor() { window.stream = this; } }")
            page.goto(root)
            with page.expect_response(root + "api/state"):
                page.evaluate("stream.onerror()")
            self.assertEqual(page.url, root)
            page.locator("#close-board").click()
            page.locator('[data-close="idle"]').click()
            page.locator("#cancel-close").wait_for()
            self.assertEqual(page.url, root)
            closed = True
            page.evaluate("stream.onerror()")
            page.wait_for_url("https://panel.test/")
            self.assertEqual(page.locator("h1").inner_text(), "Tableros")
            browser.close()

    def test_components(self):
        self.artifact_fixture()
        self.serve()
        catalog = Mock(workflows={})
        catalog.projects.return_value = [("example", dict(remote="team/" + "a" * 100, branches=["main"]))]
        catalog.active.return_value = None
        catalog.agents.view.return_value = None
        catalog.agents.status.return_value = ("", "Sin instalar")
        catalog.agents.executable.return_value = None
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(reduced_motion="reduce")
            page.set_default_timeout(5000)
            page.route("https://**/*", lambda route: route.abort())

            def check_widths(has_version=True):
                for width in (320, 390, 430, 640, 760, 1440):
                    page.set_viewport_size({"width": width, "height": 850})
                    if has_version:
                        footer = page.locator("body > .version")
                        self.assertTrue(footer.evaluate("""el => {
                            const rect = el.getBoundingClientRect();
                            return getComputedStyle(el).position === "fixed" &&
                                rect.right === innerWidth - 12 && rect.bottom === innerHeight - 6;
                        }"""), page.title())
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width, page.title())
                    self.assertTrue(page.evaluate("""[...document.querySelectorAll('use')].every(
                        icon => document.querySelector(icon.getAttribute('href')))"""))

            for html in (portal.login_page(200), portal.dashboard(catalog, True),
                         portal.agents_page(catalog.agents, True), render()):
                page.set_content(html)
                check_widths(has_version="<footer" in html)
                if page.locator(".project-tools").count():
                    delete = page.get_by_role("button", name="Borrar proyecto example")
                    delete.click()
                    dialog = page.get_by_role("dialog", name="¿Borrar example?")
                    self.assertTrue(dialog.is_visible())
                    self.assertTrue(dialog.get_by_text("Cancelar").evaluate("el => el === document.activeElement"))
                    dialog.locator("input").fill("example")
                    page.keyboard.press("Escape")
                    self.assertTrue(delete.evaluate("el => el === document.activeElement"))
                    delete.click()
                    self.assertEqual(dialog.locator("input").input_value(), "")
                    dialog.get_by_text("Cancelar").click()
                    self.assertFalse(dialog.is_visible())
            page.locator("#confirm").click()
            page.keyboard.press("Escape")
            self.assertTrue(page.locator("#confirm").evaluate("el => el === document.activeElement"))
            page.locator(".chip").first.click()
            page.locator(".tab").last.click()
            page.locator("#detail .trail").wait_for()
            page.keyboard.press("Escape")
            style = """el => { const s = getComputedStyle(el);
                return [s.fontSize, s.borderRadius, s.minHeight, s.color, s.backgroundColor]; }"""
            danger = page.locator("#confirm").evaluate(style)
            self.assertEqual(danger[:3], ["13px", "8px", "40px"])
            page.goto(self.base + "/?t=t")
            page.locator(".chip").first.wait_for()
            page.locator("#close-board").click()
            page.locator("#dialog[open]").wait_for()
            page.keyboard.press("Escape")
            self.assertTrue(page.locator("#close-board").evaluate("el => el === document.activeElement"))
            check_widths()
            self.assertEqual(page.locator("#bot-stop").evaluate(style), danger)
            page.locator(".chip").first.click()
            page.locator("#panel.open").wait_for()
            check_widths()
            page.locator("#p-close").click()
            self.assertEqual(page.locator("#bot-open").evaluate(style)[3], "rgb(105, 202, 255)")
            page.locator("#bot-open").click()
            page.locator("#bot.open").wait_for()
            check_widths()
            browser.close()


if __name__ == "__main__":
    unittest.main()
