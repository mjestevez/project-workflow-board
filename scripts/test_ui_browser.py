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

            def check_widths():
                for width in (320, 390, 430, 640, 760, 1440):
                    page.set_viewport_size({"width": width, "height": 850})
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width, page.title())
                    self.assertTrue(page.evaluate("""[...document.querySelectorAll('use')].every(
                        icon => document.querySelector(icon.getAttribute('href')))"""))

            for html in (portal.login_page(200), portal.dashboard(catalog, True),
                         portal.agents_page(catalog.agents, True), render()):
                page.set_content(html)
                check_widths()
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
            page.locator("#bot-open").click()
            page.locator("#bot.open").wait_for()
            check_widths()
            browser.close()


if __name__ == "__main__":
    unittest.main()
