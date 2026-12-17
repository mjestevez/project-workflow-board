"""Persistent proposal flow against a temporary project and a fake operator."""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import sync_playwright

sys.argv.insert(1, os.environ.get("FEATURE_FLOW_DIR", "/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow"))
from test_feature_board import BoardCase, HttpBoard, board_module, INDEX


class ProposalBrowser(HttpBoard, BoardCase):
    LONG = "Contenido de la propuesta con suficiente detalle para recorrer el historial. " * 35

    def test_confirm_and_queue_initiative_on_mobile(self):
        members = [dict(id=i, title=i.title(), summary="Registrar", motivation="Salud", scope="- Alta",
                        impact="Formulario", areas=["registro"], depends_on=[], visual=True, writes=["DESIGN.md"])
                   for i in ("salud", "comida")]
        members[-1].update(depends_on=["salud"], initiative_plan=dict(
            goal="Unificar", shared=["Selector común"], checks={"REG-ALL": "Dos opciones"}))
        proposal = dict(id="registrar", title="Registrar", summary="Resumen", scope="Dos altas", members=members)
        result = dict(reply="Registrar", state="confirm", options="", proposal=json.dumps(proposal))
        self.board.settings["paused"] = True
        self.serve()
        with patch.object(board_module, "execute", return_value=(result, "s1")), sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 390, "height": 800})
            page.set_default_timeout(6000)
            page.route("https://cdn.jsdelivr.net/**", lambda route: route.fulfill(status=200,
                       content_type="application/javascript", body="window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};"))
            page.goto(self.base + "/?t=t")
            page.get_by_test_id("propuestas.lista.agregar").click()
            page.get_by_text("¿Quieres registrar los 2 borradores juntos?").wait_for()
            self.assertIn("salud → comida", page.locator(".proposal-history").inner_text())
            self.assertIn("Archivo compartido", page.locator(".proposal-history").inner_text())
            page.get_by_test_id("conversacion.confirmacion.confirmar").click()
            page.get_by_test_id("propuestas.lista.borrador").click()
            page.get_by_text("Validación conjunta en comida").wait_for()
            page.get_by_role("button", name="Añadir iniciativa a la cola").click()
            page.locator('.chip[data-id="salud"].inqueue').first.wait_for()
            self.assertEqual(self.board.settings["queue"], ["salud", "comida"])
            browser.close()

    def test_migration_setup(self):
        pending = {"recorded": "1.0", "installed": "2.0", "pending": ["2.0"]}
        self.board.flow.cli.setdefault("commands", {})["migrate"] = ["migrate"]
        with patch.object(self.board, "workflow", side_effect=lambda *_: json.dumps(pending)):
            self.check_migration_dialog(pending)

    def check_migration_dialog(self, pending):
        self.serve()
        result = ({"reply": "¿Continuamos?", "level": "board", "action": ""}, "setup")
        with patch.object(board_module, "execute", return_value=result), sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 390, "height": 800})
            page.set_default_timeout(6000)
            page.route("https://cdn.jsdelivr.net/**", lambda route: route.fulfill(status=200, content_type="application/javascript", body="window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};"))
            page.goto(self.base + "/?t=t")
            page.get_by_text("Migración pendiente", exact=True).wait_for()
            self.assertIn("1.0", page.locator("#setup-detail").inner_text())
            self.assertIn("2.0", page.locator("#setup-detail").inner_text())
            page.keyboard.press("Escape")
            page.get_by_role("button", name="Migrar proyecto").click()
            page.locator("#setup #bot-text").wait_for()
            page.locator("#bot-close").click()
            page.get_by_text("Continuar conversación").click()
            pending["pending"] = []
            page.locator("#bot-text").fill("Sí")
            page.locator("#bot-send").click()
            page.locator("#setup").wait_for(state="hidden")
            browser.close()

    def test_local_setup(self):
        self.board.args.portal_project = True
        self.serve()
        access = []

        def fake(executor, prompt, *args, **kwargs):
            level = kwargs["access"]["level"]
            access.append(level)
            brief = "build-brief/SKILL.md" in prompt
            for name in ("CONTEXT.md", "docs/domain-model.md", "docs/risks-and-open-questions.md"):
                self.assertIn(name, prompt)
            if brief:
                self.assertIn("Never ask about or generate concept images", prompt)
            else:
                self.assertIn("harness-starter/SKILL.md", prompt)
                self.assertIn("include DESIGN.md and the visual inventory", prompt)
                self.assertIn("Missing companions alone never block", prompt)
            if level == "read":
                self.assertEqual(args[0]["properties"]["state"]["enum"], ["decision", "confirm"])
                if "Empieza la entrevista" in prompt:
                    return {"reply": "¿Qué alcance prefieres?", "state": "decision" if brief else "question",
                            "options": "Mínimo (recomendado)\nCompleto"}, "interview"
                summary = "Plan revisado" if "Añade pruebas" in prompt else "Plan inicial"
                return {"reply": summary, "state": "confirm", "options": ""}, "interview"
            self.assertEqual(level, "board")
            self.assertIsNone(kwargs["resume"])
            self.assertIn("Plan revisado", prompt)
            self.assertIn("No hagas preguntas", prompt)
            files = ("docs/build-brief.md",) if brief else ("AGENTS.md", "init.sh", "ENVIRONMENT.md", "DESIGN.md")
            for name in files:
                (self.root / name).write_text("# Setup")
            self.git("add", *files)
            self.git("commit", "-m", "docs: apply confirmed plan")
            return {"reply": "Guardado", "level": "board", "action": ""}, "applied"

        with patch.object(board_module, "execute", side_effect=fake), sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 390, "height": 800})
            page.set_default_timeout(6000)
            page.route("https://cdn.jsdelivr.net/**", lambda route: route.fulfill(status=200, content_type="application/javascript", body="window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};"))
            page.goto(self.base + "/?t=t")
            page.get_by_text("Crear brief", exact=True).wait_for()
            page.keyboard.press("Escape")
            page.get_by_role("button", name="Crear brief").click()
            page.get_by_text("Mínimo (recomendado)", exact=True).click()
            page.locator(".proposal-review").get_by_text("Cancelar preparación").click()
            page.get_by_role("button", name="Crear brief").wait_for()
            self.assertEqual(access, ["read", "read"])
            self.assertFalse((self.root / "docs/build-brief.md").exists())
            access.clear()
            for action, subject in (("Crear brief", "brief"), ("Preparar harness", "harness")):
                page.get_by_role("button", name=action, exact=True).click()
                self.assertFalse((self.root / "DESIGN.md").exists())
                page.get_by_text("Mínimo (recomendado)", exact=True).click()
                review = page.locator(".proposal-review")
                review.get_by_text("Plan inicial").wait_for()
                old = self.board.bot.view()["proposal"]["id"]
                page.locator("#bot-close").click()
                page.get_by_text("Continuar conversación").click()
                page.locator("#bot-text").fill("Añade pruebas")
                page.locator("#bot-send").click()
                review.get_by_text("Plan revisado").wait_for()
                with self.assertRaises(board_module.WorkflowError):
                    self.board.bot.confirm_setup(old)
                self.assertEqual(access[-3:], ["read"] * 3)
                page.get_by_role("button", name="Confirmar " + subject).click()
            page.locator("#setup").wait_for(state="hidden")
            self.assertEqual(access, ["read", "read", "read", "board"] * 2)
            self.assertTrue((self.root / "DESIGN.md").is_file())
            browser.close()

    def scroll_fixture(self, error=False):
        proposal = {"id": "scroll-example", "title": "Propuesta extensa", "summary": "Resumen",
                    "motivation": "Motivo", "scope": self.LONG, "impact": "Impacto",
                    "areas": ["activity"], "depends_on": [], "visual": True}
        calls = 0
        def fake(executor, prompt, schema, path, timeout, log, title="", resume=None, fields=(), **kwargs):
            nonlocal calls
            if "Inicia la conversación" in prompt:
                calls = 0
                return {"reply": self.LONG, "state": "decision", "options": "", "proposal": ""}, "s1"
            calls += 1
            if error:
                raise board_module.WorkflowError("Fallo al continuar " + self.LONG)
            if calls == 1:
                return {"reply": self.LONG, "state": "decision", "options": "Primera opción\nSegunda opción", "proposal": ""}, "s1"
            return {"reply": self.LONG, "state": "confirm", "options": "", "proposal": json.dumps(proposal)}, "s1"
        return fake

    def open_scroll_page(self, browser, width=960, large_text=False):
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.set_default_timeout(5000)
        page.route("https://cdn.jsdelivr.net/**", lambda route: route.fulfill(status=200, content_type="application/javascript", body="window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};"))
        page.goto(self.base + "/?t=t")
        if large_text:
            page.evaluate("document.documentElement.style.zoom = 2")
        page.get_by_test_id("propuestas.lista.agregar").click()
        page.get_by_test_id("conversacion.mensaje.idea").wait_for()
        page.wait_for_timeout(400)
        return page

    def assert_scroll_and_controls(self, page, response=True):
        body = page.locator("#bot-body")
        panel = page.get_by_test_id("conversacion.panel.propuesta")
        footer = page.locator("#bot .foot")
        before = footer.bounding_box()
        self.assertGreater(body.evaluate("e => e.scrollHeight - e.clientHeight"), 50)
        body.evaluate("e => e.scrollTop = 0")
        self.assertEqual(body.evaluate("e => e.scrollTop"), 0)
        body.evaluate("e => e.scrollTop = e.scrollHeight")
        self.assertLessEqual(body.evaluate("e => e.scrollHeight - e.clientHeight - e.scrollTop"), 1)
        after = footer.bounding_box()
        self.assertAlmostEqual(before["y"], after["y"], delta=1)
        box = panel.bounding_box()
        self.assertGreaterEqual(after["y"], box["y"])
        self.assertLessEqual(after["y"] + after["height"], box["y"] + box["height"] + 1)
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), page.viewport_size["width"])
        if response:
            for id in ("conversacion.respuesta.texto", "conversacion.respuesta.enviar", "conversacion.acciones.cancelar"):
                control = page.get_by_test_id(id)
                self.assertTrue(control.is_visible())
                rect = control.bounding_box()
                self.assertGreaterEqual(rect["y"], after["y"])
                self.assertLessEqual(rect["y"] + rect["height"], after["y"] + after["height"] + 1)

    def advance_decision(self, page):
        page.get_by_test_id("conversacion.respuesta.texto").fill("idea")
        page.get_by_test_id("conversacion.respuesta.enviar").click()
        page.get_by_test_id("conversacion.decision.opcion").first.wait_for()

    def test_EJE_004_scroll_start(self):
        self.serve()
        with patch.object(board_module, "execute", side_effect=self.scroll_fixture()), sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = self.open_scroll_page(browser)
            self.assert_scroll_and_controls(page)
            page.get_by_test_id("conversacion.respuesta.texto").fill("idea")
            page.get_by_test_id("conversacion.respuesta.enviar").click()
            page.get_by_test_id("conversacion.decision.opcion").first.wait_for()
            browser.close()

    def test_EJE_004_scroll_decision(self):
        self.serve()
        with patch.object(board_module, "execute", side_effect=self.scroll_fixture()), sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = self.open_scroll_page(browser)
            self.advance_decision(page)
            self.assert_scroll_and_controls(page)
            page.get_by_test_id("conversacion.decision.opcion").first.click()
            page.get_by_test_id("conversacion.confirmacion.alcance").wait_for()
            browser.close()

    def test_EJE_004_scroll_confirm(self):
        self.serve()
        with patch.object(board_module, "execute", side_effect=self.scroll_fixture()), sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for action in ("cancelar", "confirmar"):
                page = self.open_scroll_page(browser)
                self.advance_decision(page)
                page.get_by_test_id("conversacion.decision.opcion").first.click()
                page.get_by_test_id("conversacion.confirmacion.alcance").wait_for()
                self.assert_scroll_and_controls(page, response=False)
                page.get_by_test_id("conversacion.confirmacion." + action).click()
                page.get_by_test_id("conversacion.panel.propuesta").wait_for(state="hidden")
                page.close()
            self.assertIn("scroll-example", (self.root / INDEX).read_text())
            browser.close()

    def test_EJE_004_scroll_error(self):
        self.serve()
        with patch.object(board_module, "execute", side_effect=self.scroll_fixture(error=True)), sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = self.open_scroll_page(browser)
            page.get_by_test_id("conversacion.respuesta.texto").fill("idea")
            page.get_by_test_id("conversacion.respuesta.enviar").click()
            error = page.get_by_test_id("conversacion.error.mensaje")
            error.wait_for()
            self.assertIn("Fallo al continuar", error.inner_text())
            self.assert_scroll_and_controls(page, response=False)
            page.get_by_test_id("conversacion.acciones.cancelar").click()
            page.get_by_test_id("conversacion.panel.propuesta").wait_for(state="hidden")
            browser.close()

    def test_EJE_004_scroll_access(self):
        self.serve()
        with patch.object(board_module, "execute", side_effect=self.scroll_fixture()) as execute, sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for width in (320, 390):
                execute.side_effect = self.scroll_fixture()
                page = self.open_scroll_page(browser, width, large_text=True)
                self.assert_scroll_and_controls(page)
                text = page.get_by_test_id("conversacion.respuesta.texto")
                text.focus()
                self.assertTrue(text.evaluate("e => e.matches(':focus-visible')"))
                text.fill("idea")
                page.wait_for_function("!document.querySelector('#bot-send').disabled")
                page.get_by_test_id("conversacion.respuesta.enviar").focus()
                page.keyboard.press("Enter")
                option = page.get_by_test_id("conversacion.decision.opcion").first
                option.wait_for()
                self.assert_scroll_and_controls(page)
                page.wait_for_function("!document.querySelector('[data-testid=\"conversacion.decision.opcion\"]').disabled")
                for _ in range(20):
                    page.keyboard.press("Shift+Tab")
                    if option.evaluate("e => e === document.activeElement"):
                        break
                self.assertTrue(option.evaluate("e => e.matches(':focus-visible')"))
                page.keyboard.press("Enter")
                confirm = page.get_by_test_id("conversacion.confirmacion.cancelar")
                confirm.wait_for()
                self.assert_scroll_and_controls(page, response=False)
                for _ in range(20):
                    page.keyboard.press("Tab")
                    if confirm.evaluate("e => e === document.activeElement"):
                        break
                self.assertTrue(confirm.evaluate("e => e.matches(':focus-visible')"))
                page.keyboard.press("Enter")
                page.get_by_test_id("conversacion.panel.propuesta").wait_for(state="hidden")
                page.close()
                execute.side_effect = self.scroll_fixture(error=True)
                page = self.open_scroll_page(browser, width, large_text=True)
                page.get_by_test_id("conversacion.respuesta.texto").fill("idea")
                page.get_by_test_id("conversacion.respuesta.enviar").click()
                page.get_by_test_id("conversacion.error.mensaje").wait_for()
                self.assert_scroll_and_controls(page, response=False)
                cancel = page.get_by_test_id("conversacion.acciones.cancelar")
                page.wait_for_function("!document.querySelector('#bot-cancel').disabled")
                for _ in range(20):
                    page.keyboard.press("Tab")
                    if cancel.evaluate("e => e === document.activeElement"):
                        break
                self.assertTrue(cancel.evaluate("e => e.matches(':focus-visible')"))
                page.keyboard.press("Enter")
                page.get_by_test_id("conversacion.panel.propuesta").wait_for(state="hidden")
                page.close()
            browser.close()

    def test_EJE_004_empty_list_has_proposal_entry(self):
        self.write_index([])
        self.git("add", INDEX)
        self.git("commit", "-m", "test: empty backlog")
        self.serve()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 390, "height": 800})
            page.route("https://cdn.jsdelivr.net/**", lambda route: route.fulfill(status=200, content_type="application/javascript", body="window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};"))
            page.goto(self.base + "/?t=t")
            add = page.get_by_test_id("propuestas.lista.agregar")
            add.wait_for(timeout=5000)
            self.assertEqual(add.count(), 1)
            self.assertEqual(add.get_attribute("aria-label"), "Nueva propuesta")
            browser.close()

    def test_EJE_004_continuation_failure_is_visible_without_draft(self):
        self.serve()
        def fake(executor, prompt, schema, path, timeout, log, title="", resume=None, fields=(), **kwargs):
            if resume:
                raise board_module.WorkflowError("Fallo al continuar")
            return {"reply": "¿Qué propones?", "state": "decision", "options": "", "proposal": ""}, "s1"
        with patch.object(board_module, "execute", side_effect=fake), sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            page.route("https://cdn.jsdelivr.net/**", lambda route: route.fulfill(status=200, content_type="application/javascript", body="window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};"))
            page.goto(self.base + "/?t=t")
            page.get_by_test_id("propuestas.lista.agregar").click()
            page.get_by_test_id("conversacion.mensaje.idea").wait_for()
            page.get_by_test_id("conversacion.respuesta.texto").fill("Una idea")
            page.get_by_test_id("conversacion.respuesta.enviar").click()
            error = page.get_by_test_id("conversacion.error.mensaje")
            error.wait_for()
            self.assertIn("Fallo al continuar", error.inner_text())
            self.assertEqual(page.get_by_test_id("propuestas.lista.borrador").count(), 0)
            self.assertEqual(len(json.loads((self.root / INDEX).read_text())), 3)
            browser.close()

    def test_EJE_004_CON_004_proposal_flow_and_accessibility(self):
        calls = []
        proposal = {"id": "filter-activity", "title": "Filtrar actividad", "summary": "Filtrar por rol",
                    "motivation": "Encontrar eventos", "scope": "- Elegir un rol", "impact": "Nuevos requisitos",
                    "areas": ["activity"], "depends_on": [], "visual": True}

        def fake(executor, prompt, schema, path, timeout, log, title="", resume=None, fields=(), **kwargs):
            calls.append((prompt, resume))
            if "Inicia la conversación" in prompt:
                return {"reply": "¿Qué idea propones?", "state": "decision", "options": "", "proposal": ""}, "s1"
            if "User: idea" in prompt:
                return {"reply": "¿Dónde?", "state": "decision", "options": "Tablero\nTarjeta", "proposal": ""}, "s1"
            return {"reply": "Alcance acordado", "state": "confirm", "options": "", "proposal": json.dumps(proposal)}, "s1"

        self.serve()
        with patch.object(board_module, "execute", side_effect=fake), sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page_timeout = 5000
            page = browser.new_page(viewport={"width": 390, "height": 800})
            page.set_default_timeout(page_timeout)
            page.route("https://cdn.jsdelivr.net/**", lambda route: route.fulfill(status=200, content_type="application/javascript", body="window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};"))
            page.goto(self.base + "/?t=t")
            add = page.get_by_test_id("propuestas.lista.agregar")
            add.wait_for()
            self.assertEqual(add.count(), 1)
            add.focus()
            page.keyboard.press("Enter")
            page.get_by_test_id("conversacion.mensaje.idea").wait_for()
            page.get_by_test_id("conversacion.respuesta.texto").fill("idea")
            page.get_by_test_id("conversacion.respuesta.enviar").click()
            page.get_by_test_id("conversacion.decision.opcion").first.wait_for()
            page.get_by_test_id("conversacion.decision.opcion").first.click()
            page.get_by_test_id("conversacion.confirmacion.alcance").wait_for()
            self.assertNotIn("filter-activity", (self.root / INDEX).read_text())
            page.get_by_test_id("conversacion.confirmacion.confirmar").click()
            page.get_by_test_id("propuestas.lista.borrador").wait_for()
            self.assertEqual(json.loads((self.root / INDEX).read_text())[-1]["id"], "filter-activity")
            self.assertTrue(all(call[1] == "s1" for call in calls[1:]))
            add.click()
            page.get_by_test_id("conversacion.mensaje.idea").wait_for()
            page.get_by_test_id("conversacion.respuesta.texto").fill("idea")
            page.get_by_test_id("conversacion.respuesta.enviar").click()
            page.get_by_test_id("conversacion.decision.opcion").first.wait_for()
            page.get_by_test_id("conversacion.respuesta.texto").fill("Respuesta libre")
            page.get_by_test_id("conversacion.respuesta.enviar").click()
            page.get_by_test_id("conversacion.confirmacion.alcance").wait_for()
            self.assertIn("Respuesta libre", calls[-1][0])
            page.get_by_test_id("conversacion.confirmacion.cancelar").click()
            self.assertEqual(len(json.loads((self.root / INDEX).read_text())), 4)
            with patch.object(board_module, "execute", side_effect=board_module.WorkflowError("Fallo simulado")):
                add.click()
                page.get_by_test_id("conversacion.error.mensaje").wait_for()
                page.get_by_test_id("conversacion.acciones.cancelar").click()
            self.assertEqual(len(json.loads((self.root / INDEX).read_text())), 4)
            page.locator("#bot-open").click()
            page.locator("#bot-level").wait_for(state="visible")
            browser.close()


if __name__ == "__main__":
    unittest.main()
