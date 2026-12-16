"""OPE-005. Isolated HTTPS portal, real forms and simulated agent operations."""
import os
import sys
import tempfile
import unittest
from contextlib import contextmanager
from functools import wraps
from pathlib import Path

from unittest.mock import patch

from playwright.sync_api import sync_playwright

from dump_portal_screens import portal, serve, submit

PASSWORD = "portal-test"
LOCAL = "panel-de-estadisticas-del-equipo"
MIXED = {
    "installed": ["codex", "claude"],
    "projects": {
        "inventario": {"name": "Inventario", "remote": "equipo/inventario", "branches": ["develop"]},
        LOCAL: {"origin": "local", "branches": ["main"]},
        "informes": {"remote": "equipo/" + "x" * 100, "branches": []},
    },
    "active": {"inventario": {"base": "develop", "executor": "codex"}},
}
AGENTS = {
    "installed": ["codex", "opencode"],
    "views": [None, ("codex", "login", "running", "https://example.test/auth", "37VF-QT24", True),
              ("codex", "login", "failed", "", "", False)],
}


@contextmanager
def site(browser, width, fixture):
    with tempfile.TemporaryDirectory() as root, serve(Path(root), PASSWORD, fixture) as origin:
        mobile = width == 390
        page = browser.new_page(ignore_https_errors=True, is_mobile=mobile, has_touch=mobile,
                                viewport={"width": width, "height": 844 if mobile else 900})
        try:
            page.set_default_timeout(5000)
            page.goto(origin)
            yield page
        finally:
            page.close()


def browsers(fixture):
    def decorate(test):
        @wraps(test)
        def run(self):
            for name, browser in self.engines.items():
                for width in (390, 1440):
                    with self.subTest(engine=name, width=width), site(browser, width, fixture) as page:
                        self.width = width
                        self.engine = name
                        test(self, page)
        return run
    return decorate


class PortalMobile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.engines = {}
        for engine in (pw.chromium, pw.webkit):
            path = os.environ.get("PORTAL_" + engine.name.upper())
            browser = engine.launch(executable_path=path)
            cls.addClassCleanup(browser.close)
            cls.engines[engine.name] = browser

    @browsers({})
    def test_OPE_005_access(self, page):
        submit(page, "incorrecta", 401)
        self.assertIn("incorrectos", page.get_by_role("alert").inner_text())
        self.assertEqual(page.evaluate("document.activeElement.id"), "username")
        for section in ("Agentes", "Tableros"):
            submit(page, PASSWORD, 303)
            self.assertEqual(page.locator(".navigation [aria-current]").inner_text(), "Tableros")
            page.get_by_role("link", name="Agentes", exact=True).click()
            self.assertEqual(page.locator(".navigation [aria-current]").inner_text(), "Agentes")
            if section == "Tableros":
                page.get_by_role("link", name=section).click()
            page.get_by_role("button", name="Cerrar sesión").click()
            page.locator("#username").wait_for()

    @browsers(MIXED)
    def test_OPE_005_catalog(self, page):
        submit(page, PASSWORD, 303)
        page.get_by_role("link", name="Añadir proyecto").click()
        self.assertTrue(page.locator("#alta").evaluate("el => el === document.activeElement"))
        active = page.locator(".project-card").first
        self.assertIn("develop · codex", active.inner_text())
        self.assertEqual(active.get_by_role("link").get_attribute("href"), "/boards/inventario/")
        self.assertEqual(active.locator("form").get_attribute("action"), "/projects/inventario/close")
        local = page.get_by_test_id("portal.proyecto-local.ficha")
        self.assertEqual(local.locator("select").count(), 3)
        local.locator("[name=executor]").select_option("claude")
        self.assertTrue(local.locator(".launch").is_enabled())
        remote = page.get_by_test_id("portal.remoto.ficha")
        for card, count in ((local, 0), (remote, 1)):
            self.assertEqual(card.locator("[name=push]").count(), count)
            self.assertEqual(card.locator("[title='Actualizar ramas']").count(), count)
        self.assertTrue(remote.locator(".launch").is_disabled())
        self.assertEqual(remote.locator("[name=branch] option:checked").text_content(), "Sin ramas")
        remote.locator("[name=executor]").select_option("claude")
        remote.locator("[name=push]").check()
        with patch.object(portal.Catalog, "branches", return_value=["main"]):
            remote.locator(".blockers").get_by_role("button", name="Actualizar ramas").click()
            remote.locator(".launch:enabled").wait_for()
        self.assertEqual(remote.locator("[name=executor]").input_value(), "claude")
        self.assertTrue(remote.locator("[name=push]").is_checked())
        self.assertEqual(remote.locator("[name=branch]").input_value(), "main")

    @browsers({"installed": []})
    def test_OPE_005_create(self, page):
        submit(page, PASSWORD, 303)
        page.get_by_test_id("portal.catalogo.vacio").wait_for()
        page.get_by_test_id("portal.alta.url").wait_for()
        field = page.get_by_test_id("portal.alta.nombre-remoto")
        for value, hint in [("mi proyecto", "espacios"), ("-demo", "Empieza"), ("a"*64, "63"), ("á", "tildes")]:
            field.fill(value)
            self.assertIn(hint, field.evaluate("e => e.validationMessage"))
        field.fill("mi-proyecto")
        self.assertTrue(field.evaluate("e => e.checkValidity()"))
        for name in ("local", "local", "otro"):
            if name != "otro":
                page.get_by_role("link", name="Proyecto local", exact=True).click()
            else:
                self.assertIn("Ya existe", page.get_by_role("alert").inner_text())
                self.assertTrue(page.locator("[name=name]").evaluate("e => e === document.activeElement"))
            page.get_by_test_id("portal.alta.nombre-local").fill(name)
            page.get_by_test_id("portal.alta.crear-local").click()
        page.reload()
        self.assertEqual(page.locator(".project-card .panel-title h2").all_inner_texts(), ["local", "otro"])
        self.assertEqual(page.locator(".launch:disabled").count(), 2)
        self.assertEqual(page.locator('.blockers a[href="/agents"]').count(), 2)

    @browsers(MIXED)
    def test_OPE_005_dialog(self, page):
        submit(page, PASSWORD, 303)
        trigger = page.get_by_role("button", name="Borrar proyecto " + LOCAL)
        trigger.click()
        dialog = page.get_by_role("dialog")
        self.assertTrue(dialog.evaluate("""el => el.matches(':modal') &&
            el.querySelector('button[type=button]') === document.activeElement"""))
        # A modal blocks programmatic focus outside it, too.
        trigger.evaluate("el => el.focus()")
        self.assertTrue(dialog.evaluate("el => el.contains(document.activeElement)"))
        dialog.locator("input").fill(LOCAL)
        page.set_viewport_size({"width": self.width, "height": 280})
        page.wait_for_function("""() => {
            const rect = document.querySelector('dialog[open]').getBoundingClientRect();
            return rect.height > 0 && rect.top >= 0 && rect.bottom <= visualViewport.height + 1;
        }""")
        self.assertTrue(dialog.locator("input").evaluate("el => el === document.activeElement"))
        for control in ("input", "p", "button[type=submit]", "button[type=button]"):
            item = dialog.locator(control)
            item.scroll_into_view_if_needed()
            self.assertTrue(item.evaluate("""el => {
                const b = el.getBoundingClientRect();
                return el.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2));
            }"""), control)
        dialog.get_by_role("button", name="Cancelar").click()
        self.assertTrue(trigger.evaluate("e => e === document.activeElement"))
        page.reload()
        trigger.wait_for()

    @browsers(AGENTS)
    def test_OPE_005_agents(self, page):
        submit(page, PASSWORD, 303)
        page.get_by_role("link", name="Agentes").click()
        self.assertIn("Instalar", page.locator(".claude").inner_text())
        self.assertEqual(page.locator(".opencode input").count(), 3)
        codex = page.locator(".codex")
        codex.get_by_text("Conectar").click()
        self.assertEqual(codex.locator("strong").inner_text(), "37VF-QT24")
        self.assertEqual(codex.get_by_text("Abrir autorización").get_attribute("href"), "https://example.test/auth")
        codex.locator("input").fill("demo")
        self.assertIn("Cancelar", codex.inner_text())
        self.assertIn("Enviar o continuar", codex.inner_text())
        self.assertTrue(page.locator(".claude button").is_disabled())
        self.assertTrue(page.locator(".opencode input").first.is_disabled())
        self.assertEqual(page.locator("#agent-busy a").get_attribute("href"), "#agent-codex")
        codex.get_by_text("Actualizar estado").click()
        self.assertIn("ha fallado", codex.get_by_role("status").inner_text())
        self.assertTrue(codex.get_by_role("button", name="Conectar", exact=True).is_enabled())

    def measure(self, page, state):
        output = os.environ.get("PORTAL_CAPTURES")
        if output:
            page.screenshot(path=Path(output) / f"{self.engine}-{self.width}-{state}.png", full_page=True)
        if self.width == 390:
            page.add_style_tag(content="""body { --safe-left: 12px; --safe-right: 12px;
                --safe-top: 24px; --safe-bottom: 20px; }""")
        for width in ((320, 390, 429, 431, 759, 761, 899, 901) if self.width == 390 else (1440,)):
            page.set_viewport_size({"width": width, "height": 844})
            problems = page.evaluate("""() => {
                const errors = [];
                const body = getComputedStyle(document.body);
                const left = parseFloat(body.paddingLeft);
                const right = innerWidth - parseFloat(body.paddingRight);
                if (document.documentElement.scrollWidth > innerWidth) errors.push('horizontal');
                const scope = document.querySelector('dialog[open]') || document;
                const controls = scope.querySelectorAll('button,a,input:not([type=hidden],[type=checkbox]),select,.check');
                for (const el of controls) {
                    const r = el.getBoundingClientRect();
                    if (!r.width) continue;
                    const touch = matchMedia('(pointer:coarse)').matches || innerWidth <= 900;
                    if (touch && Math.min(r.width,r.height) < 44 || r.left < left - 1 || r.right > right + 1)
                        errors.push([el.outerHTML.slice(0,95), r.x,r.width,r.height]);
                    if (el.closest('dialog') || r.bottom > innerHeight || r.top < 0) continue;
                    if (!el.contains(document.elementFromPoint(r.x+r.width/2, r.y+r.height/2)))
                        errors.push(['covered',el.outerHTML.slice(0,95)]);
                }
                return errors;
            }""")
            self.assertFalse(problems, (state, width, problems))
        page.set_viewport_size({"width": self.width, "height": 844})
        page.evaluate("document.documentElement.style.zoom='2'")
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), state)
        page.evaluate("document.documentElement.style.zoom=''")

    @browsers({**MIXED, **AGENTS})
    def test_OPE_005_layout(self, page):
        self.measure(page, "inicio")
        submit(page, "incorrecta", 401)
        self.measure(page, "error")
        submit(page, PASSWORD, 303)
        self.measure(page, "mixto")
        page.get_by_role("button", name="Borrar proyecto " + LOCAL).click()
        self.measure(page, "borrado")
        page.keyboard.press("Escape")
        page.get_by_role("link", name="Proyecto local", exact=True).click()
        page.get_by_test_id("portal.alta.nombre-local").fill("inventario")
        page.get_by_test_id("portal.alta.crear-local").click()
        self.measure(page, "error-local")
        page.get_by_role("link", name="Agentes").click()
        self.measure(page, "disponibles")
        page.locator(".codex").get_by_text("Conectar").click()
        self.measure(page, "conexion")
        page.get_by_text("Actualizar estado").click()
        self.measure(page, "error-agente")
        with site(self.engines[self.engine], self.width, {"installed": []}) as empty:
            submit(empty, PASSWORD, 303)
            self.measure(empty, "vacio")


if __name__ == "__main__":
    # The approved verification plan uses short scenario selectors.
    unittest.main(argv=[arg.replace("PortalMobile.test_", "PortalMobile.test_OPE_005_")
                        if arg.startswith("PortalMobile.test_") and "OPE_005" not in arg else arg
                        for arg in sys.argv])
