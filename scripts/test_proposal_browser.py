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
