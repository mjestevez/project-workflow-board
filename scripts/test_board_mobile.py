"""EJE-010: the real board event stream with isolated projects and local browsers."""
from contextlib import contextmanager
from itertools import product
import json
import os
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright

sys.argv.insert(1, os.environ.get("FEATURE_FLOW_DIR", "../project-workflow-skills/plugins/project-workflow/skills/feature-flow"))
from test_feature_board import BoardCase, HttpBoard, INDEX, board_module
from dump_portal_screens import board_fixture, run_steps

SCREENS = Path(__file__).resolve().parent / "fixtures/board-mobile.json"
PLAN = json.loads(SCREENS.read_text(encoding="utf-8"))
REVIEW = PLAN["fixtures"]["mixed"]["features"]["example"]
PERMISSION = PLAN["fixtures"]["permission"]["features"]["example"]



class BoardMobile(HttpBoard, BoardCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.engines = {}
        for engine in (pw.chromium, pw.webkit):
            browser = engine.launch(executable_path=os.environ.get("PORTAL_" + engine.name.upper()))
            cls.addClassCleanup(browser.close)
            cls.engines[engine.name] = browser

    def setUp(self):
        super().setUp()
        self.overrides = {}
        original = self.board.snapshot

        def snapshot():
            state = original()
            for item in state["features"]:
                item.update(self.overrides.get(item["id"], {}))
            return state

        mocked = patch.object(self.board, "snapshot", side_effect=snapshot)
        mocked.start()
        self.addCleanup(mocked.stop)
        self.serve()

    @contextmanager
    def page(self, browser, width):
        page = browser.new_page(viewport={"width": width, "height": 844}, is_mobile=width <= 640,
                                has_touch=width <= 640, reduced_motion="reduce")
        try:
            page.set_default_timeout(6000)
            page.route("https://**/*", lambda route: route.abort())
            page.add_init_script("window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};")
            page.goto(self.base + "/?t=t")
            page.wait_for_selector("#live.on")
            page.wait_for_selector("#views [aria-pressed=true]")
            yield page
        finally:
            page.close()

    def test_EJE_010_cards(self):
        for engine, browser in self.engines.items():
            for width in (390, 1440):
                self.overrides = {"other": dict(status="queued", queue_position=1)}
                with self.subTest(engine=engine, width=width), self.page(browser, width) as page:
                    selector = page.locator("#views")
                    self.assertEqual(selector.locator("[aria-pressed=true]").inner_text(),
                                     "Tarjetas" if width <= 640 else "Grafo")
                    selector.get_by_text("Tarjetas").click()
                    card = page.locator('.chip[data-id="example"]')
                    card.wait_for()
                    box = page.locator(".chip").first.bounding_box()
                    self.assertLessEqual(box["y"] + box["height"], 844)
                    self.assertIn("En cola · 1", page.locator('.chip[data-id="other"]').inner_text())
                    close = page.locator("#close-board").bounding_box()
                    operator = page.locator("#bot-open").bounding_box()
                    self.assertLessEqual(close["x"] + close["width"], operator["x"])
                    self.assertEqual(close["y"], operator["y"])
                    toggle = page.locator("#stages section").filter(has=card).locator(".stage-toggle")
                    toggle.click()
                    self.assertTrue(card.is_hidden())
                    selector.get_by_text("Grafo").click()
                    selector.get_by_text("Tarjetas").click()
                    self.assertEqual(toggle.get_attribute("aria-expanded"), "false")
                    self.assertTrue(card.is_hidden())
                    toggle.press("Enter")
                    self.assertTrue(card.is_visible())
                    card.focus()
                    self.overrides["example"] = dict(node="plan", status="working",
                        agent={"who": "Planner", "what": "Preparando tareas", "at": time.time()})
                    page.wait_for_selector('#stages [data-node="plan"] .chip.working:focus')
                    for view in ("Grafo", "Tarjetas"):
                        selector.get_by_text(view).click()
                        if view == "Grafo":
                            page.locator(".wires path").first.wait_for(state="attached")
                            self.assertGreater(page.locator(".wires path").first.evaluate("p => p.getTotalLength()"), 0)
                        self.assertEqual(card.count(), 1)
                        self.assertIn("Planner", card.inner_text())
                        self.assertIn("trabajando", card.inner_text())
                        self.assertEqual(card.evaluate("c => c.closest('[data-node]').dataset.node"), "plan")
                        card.click()
                        page.locator("#panel.open").wait_for()
                        self.assertIn("example", page.locator("#p-sub").inner_text())
                        page.keyboard.press("Escape")
                        self.assertTrue(card.evaluate("el => el === document.activeElement"))
                    page.set_viewport_size({"width": 1440 if width == 390 else 320, "height": 720})
                    self.assertEqual(selector.locator("[aria-pressed=true]").inner_text(), "Tarjetas")
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), page.viewport_size["width"])

    def test_EJE_010_model_catalog(self):
        for browser in self.engines.values():
            with self.page(browser, 320) as page:
                page.locator('.tab[data-view="controls"]').click()
                model = page.locator("#agent-model")
                effort = page.locator("#agent-effort")
                model.select_option("gpt-6.3-astra")
                page.wait_for_function("() => !savingSettings && state.settings.model_settings.model === 'gpt-6.3-astra'")
                effort.select_option("ultra")
                page.wait_for_function("() => !savingSettings")
                page.reload()
                page.locator('.tab[data-view="controls"]').click()
                self.assertEqual(model.input_value(), "gpt-6.3-astra")
                self.assertEqual(effort.input_value(), "ultra")
                model.select_option("gpt-6-luna")
                page.wait_for_function("() => !savingSettings")
                self.assertEqual(effort.input_value(), "max")
                self.assertEqual(effort.locator('[value="ultra"]').count(), 0)
                cache = self.board.codex_home / "models_cache.json"
                cache.parent.mkdir(exist_ok=True)
                board_module.write_json(cache, {"models":[{"slug":"new-model", "visibility":"list"}]})
                model.locator('[value="new-model"]').wait_for(state="attached")
                cache.unlink()
                model.locator('[value="gpt-6.3-astra"]').wait_for(state="attached")
            self.board.args.executor = "claude"
            with self.page(browser, 390) as page:
                page.locator('.tab[data-view="controls"]').click()
                model = page.locator("#agent-model")
                self.assertEqual(model.locator("option").count(), 14)
                model.select_option(label="Fable 5.2")
                page.wait_for_function("() => !savingSettings && state.settings.model_settings.model === 'fable'")
                model.select_option(label="Haiku 4.5")
                page.wait_for_function("() => !savingSettings && $('agent-effort').disabled")
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            self.board.args.executor = "codex"

    def test_model_controls(self):
        for engine, browser in self.engines.items():
            for width in (320, 1440):
                with self.subTest(engine=engine, width=width), self.page(browser, width) as page:
                    page.locator('[data-view="controls"].tab').click()
                    model, effort = page.locator("#agent-model"), page.locator("#agent-effort")
                    switch = page.get_by_role("switch", name="Boost")
                    self.assertEqual(switch.get_attribute("aria-checked"), "false")
                    self.assertEqual(model.input_value(), "gpt-6.2-sol")
                    self.assertEqual(effort.input_value(), "high")
                    model.select_option("gpt-6-luna")
                    effort.select_option("low")
                    switch.click()
                    page.locator('#agent-mode[aria-checked="true"]').wait_for()
                    page.reload()
                    page.locator('[data-view="controls"].tab').click()
                    page.locator('#agent-mode[aria-checked="true"]').wait_for()
                    self.assertEqual(model.input_value(), "gpt-6-luna")
                    self.assertEqual(effort.input_value(), "low")
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                    switch.press("Space")
                    page.locator('#agent-mode[aria-checked="false"]').wait_for()
                    model.select_option("gpt-6.2-sol")
                    effort.select_option("high")
                    page.wait_for_function("() => !savingSettings")

    def test_EJE_010_queue(self):
        self.overrides["example"] = dict(status="working", detail="Preparando tareas")
        for engine, browser in self.engines.items():
            for width in (390, 1440):
                with self.subTest(engine=engine, width=width), self.page(browser, width) as page:
                    page.locator("#views").get_by_text("Controles").click()
                    self.assertIn("Preparando tareas", page.locator("#feed").inner_text())
                    if width == 390:
                        self.assertTrue(page.evaluate("$('queue-toggle').getBoundingClientRect().bottom <= innerHeight"))
                    quota = page.locator("#quota-toggle")
                    self.assertIn(str(page.evaluate("state.pause_at")) + " %", quota.inner_text())
                    for expected in ("false", "true"):
                        quota.click()
                        page.locator(f'#quota-toggle[aria-pressed="{expected}"]').wait_for()
                    current = int(page.locator("#task-limit").inner_text())
                    page.locator("#limit-up").click()
                    page.wait_for_function("n => document.getElementById('task-limit').value == n", arg=current + 1)
                    page.locator("#queue-toggle").click()
                    page.locator('#queue-toggle[data-paused="true"]').wait_for()
                    self.assertIn("En pausa", page.locator("#queue-summary").inner_text())
                    page.locator("#close-board").click()
                    page.locator('[data-close="dismiss"]').click()
                    self.assertFalse(page.locator("#dialog").is_visible())
                    self.assertTrue(page.locator("#live.on").is_visible())
                    page.locator("#queue-toggle").click()
                    page.locator('#queue-toggle[data-paused="false"]').wait_for()
                    page.locator("#limit-down").click()
                    page.wait_for_function("n => document.getElementById('task-limit').value == n", arg=current)


    @contextmanager
    def controlled(self, browser):
        # Keep the initial real snapshot, then control response order and state changes
        # without running an executor. test_cards checks the live EventSource itself.
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                                has_touch=True, reduced_motion="reduce")
        try:
            page.set_default_timeout(6000)
            page.route("https://**/*", lambda route: route.abort())
            page.add_init_script("""window.EventSource = class {};
                window.marked = {parse:s=>s}; window.DOMPurify = {sanitize:s=>s};""")
            page.goto(self.base + "/?t=t")
            page.locator(".chip").first.wait_for()
            page.evaluate("""() => {
              window.posts = [];
              const original = window.fetch;
              window.fetch = async (url, opts) => {
                if (opts?.method !== 'POST') return original(url, opts);
                posts.push([url.split('?')[0], JSON.parse(opts.body)]);
                return new Promise(resolve => {
                  window.reply = (error, fields = {}) => resolve({ok: !error,
                    json: async () => error ? {error} : {...state, ...fields}});
                });
              };
              window.change = (fields, id='example') => {
                const data = structuredClone(state);
                Object.assign(data.features.find(item => item.id === id), fields);
                update(data, true);
              };
            }""")
            yield page
        finally:
            page.close()

    def open_task(self, page, fields):
        page.evaluate("fields => change(fields)", fields)
        page.locator('.chip[data-id="example"]').click()
        page.locator("#panel.open").wait_for()

    def test_EJE_010_drawer_focus_and_graph_position(self):
        for browser in self.engines.values():
            with self.controlled(browser) as page:
                page.evaluate("fields => change(fields)", REVIEW)
                page.evaluate("window.initial = state; update({...state, features:[]}, true)")
                page.locator('[data-view="graph"].tab').click()
                page.evaluate("update(initial, true)")
                card = page.locator('.chip[data-id="example"]')
                self.assertTrue(card.evaluate("e => e.getBoundingClientRect().right <= innerWidth && e.getBoundingClientRect().left >= 0"))
                page.locator("#graph-jump").click()
                self.assertTrue(card.evaluate("e => e === document.activeElement"))
                page.evaluate("$('graph').scrollLeft = 32")
                page.locator('.tab[data-view="cards"]').click()
                page.locator('.tab[data-view="graph"]').click()
                self.assertEqual(page.evaluate("$('graph').scrollLeft"), 32)
                for width in (760, 761, 1024, 1440):
                    page.set_viewport_size({"width": width, "height": 844})
                    card.click()
                    page.keyboard.press("Shift+Tab")
                    self.assertFalse(page.evaluate("!!document.activeElement.closest('main,body > header')"))
                    page.locator("#task-operator").click()
                    self.assertTrue(page.evaluate("$('panel').inert && $('graph').closest('main').inert"))
                    page.keyboard.press("Escape")
                    self.assertEqual(page.evaluate("document.activeElement.id"), "task-operator")
                    page.keyboard.press("Escape")
                    self.assertTrue(card.evaluate("e => e === document.activeElement"))

    def test_EJE_010_detail(self):
        for engine, browser in self.engines.items():
            with self.subTest(engine=engine), self.controlled(browser) as page:
                page.evaluate("""review => {
                    const first = state.features.find(f => f.id === 'example');
                    const many = Array.from({length: 18}, (_, i) => ({...first, id:'task-'+i, title:'Tarea '+i}));
                    update({...state, features:[...many, {...first,...review}]}, true);
                }""", REVIEW)
                card = page.locator('.chip[data-id="example"]')
                for view in ("Tarjetas", "Grafo"):
                    page.locator("#views").get_by_text(view).click()
                    card.scroll_into_view_if_needed()
                    before = page.evaluate("[scrollY, $('graph').scrollLeft]")
                    self.assertGreater(sum(before), 0)
                    card.click()
                    for tab, text in [("agent", "Prepar"), ("decisions", "Respetar"), ("repairs", "reparaciones"),
                                      ("trail", "Plan"), ("summary", "Exportar")]:
                        page.locator(f'[data-tab="{tab}"]').click()
                        self.assertIn(text.lower(), page.locator("#p-body").inner_text().lower())
                    page.locator("#p-close").click()
                    self.assertTrue(card.evaluate("e => e === document.activeElement"))
                    self.assertEqual(page.evaluate("[scrollY, $('graph').scrollLeft]"), before)
                card.click()
                page.evaluate("change({node:'plan', status:'working'})")
                page.locator("#p-close").click()
                self.assertTrue(card.evaluate("""e => e === document.activeElement &&
                    e.closest('[data-node]').dataset.node === 'plan' && e.getBoundingClientRect().right <= innerWidth"""))

    def test_approval_summaries(self):
        for engine, browser in self.engines.items():
            with self.subTest(engine=engine), self.controlled(browser) as page:
                proposal = dict(kind="proposal", overview="Exportar pedidos", scope="Solo pedidos activos",
                                excluded="Sin históricos", questions="¿Incluir impuestos?", specs=[], steps=["Crear API"])
                self.open_task(page, dict(status="approval", stage="design", review=proposal,
                                          preflight=[dict(name="docker", status="available")],
                                          efficiency=dict(active=60, waiting=40, blocked=0, uncached=123, cache=95,
                                                          interventions=1, guards=0, retries=[], versions={})))
                body = page.locator("#p-body")
                more = body.get_by_text("Más información", exact=True)
                for text in [proposal["overview"], proposal["scope"], proposal["excluded"], proposal["questions"]]:
                    self.assertIn(text, body.inner_text())
                self.assertNotIn("Crear API", body.inner_text())
                self.assertNotIn("Entorno del proyecto", body.inner_text())
                more.click()
                self.assertIn("Crear API", body.inner_text())
                page.evaluate("""change({stage:'implementation', review:{kind:'delivery', outcome:'Descarga disponible',
                    approach:'Endpoint CSV', try:'Pulsa Exportar', tests:{Límites:'Solo en local', Suites:'API 4/5'},
                    visual:{Pendientes:'Revisar contraste'}}, metrics:{roles:{}},
                    review_notes:{manual:['Abrir el CSV'], coverage:{scenarios:{passed:9,total:10},
                      suites:[{suite:'API', regressions:['CSV']}, {suite:'PDF', status:'unknown'}]}}})""")
                visible = body.inner_text()
                for text in ["Descarga disponible", "Pulsa Exportar", "9 de 10", "Revisar fallos en API",
                             "Sin verificar · PDF", "Solo en local", "Revisar contraste", "Abrir el CSV"]:
                    self.assertIn(text, visible)
                hidden = ["Endpoint CSV", "API 4/5", "Entorno del proyecto", "Eficiencia de la tarea", "Métricas"]
                for text in hidden:
                    self.assertNotIn(text, visible)
                more.click()
                body.get_by_text("Eficiencia de la tarea", exact=True).click()
                page.evaluate("change({repairs:2})")
                for text in hidden + ["95 % en caché"]:
                    self.assertIn(text, body.inner_text())
                self.assertTrue(body.evaluate("el => el.scrollWidth <= el.clientWidth"))

    def test_environment_panel(self):
        for engine, browser in self.engines.items():
            with self.subTest(engine=engine), self.controlled(browser) as page:
                self.open_task(page, dict(status="blocked", detail="Falta Docker", environment_block=["docker"],
                                          preflight=[dict(name="docker", status="missing")],
                                          efficiency=dict(active=60, waiting=40, blocked=15, uncached=123, cache=95,
                                                          interventions=1, guards=0, retries=[], versions={})))
                page.get_by_text("Entorno del proyecto", exact=True).click()
                page.get_by_text("docker · falta", exact=True).wait_for()
                page.get_by_text("Eficiencia de la tarea", exact=True).click()
                page.get_by_text("95 % en caché", exact=False).wait_for()
                page.get_by_text("Comprobar y reanudar", exact=True).click()
                self.assertEqual(page.evaluate("posts[0][0]"), "/api/features/example/recheck")

    def test_EJE_010_actions(self):
        cases = [("ready", "start", "working"), ("ready", "enqueue", "queued"),
                 ("working", "pause", "paused"), ("paused", "resume", "working"),
                 ("error", "retry", "working")]
        for engine, browser in self.engines.items():
            with self.subTest(engine=engine), self.controlled(browser) as page:
                for status, action, result in cases:
                    self.open_task(page, {"status": status, "paused_by_user": True})
                    selector = '[data-pause="step"]' if action == "pause" else f'[data-act="{action}"]'
                    page.locator(selector).click()
                    page.evaluate("s => document.querySelector(s).click()", selector)
                    self.assertTrue(page.locator("#p-foot button").first.is_disabled())
                    self.assertEqual(page.evaluate("posts.splice(0).map(([url]) => url)"), [f"/api/features/example/{action}"])
                    page.evaluate("""status => reply(null,{features:state.features.map(f =>
                        f.id==='example' ? {...f,status} : f)})""", result)
                    page.locator("#panel.open").wait_for(state="hidden")
                    page.locator(f'.chip.{result}[data-id="example"]').wait_for()

    def test_EJE_010_review(self):
        for engine, browser in self.engines.items():
            with self.subTest(engine=engine), self.controlled(browser) as page:
                self.open_task(page, REVIEW)
                field = page.locator("#feedback")
                revise = page.locator('[data-act="revise"]')
                revise.click()
                self.assertIn("Escribe", page.locator("#msg").inner_text())
                self.assertEqual(page.evaluate("posts.length"), 0)
                page.locator("#views button").first.evaluate("button => button.focus()")
                self.assertTrue(field.evaluate("e => e === document.activeElement"))
                field.fill("Añadir código de almacén")
                page.evaluate("change({updated:123})")
                self.assertTrue(field.evaluate("e => e === document.activeElement"))
                page.locator('[data-tab="agent"]').click()
                revise.click()
                page.evaluate("reply('No se pudo enviar')")
                page.locator("#msg").wait_for()
                self.assertEqual(field.input_value(), "Añadir código de almacén")
                self.assertTrue(field.is_editable())
                page.locator("#p-close").click()
                page.evaluate("change({status:'approval'}, 'other')")
                page.locator('.chip[data-id="other"]').click()
                self.assertEqual(field.input_value(), "")
                page.locator("#p-close").click()
                self.open_task(page, REVIEW)
                self.assertEqual(field.input_value(), "Añadir código de almacén")
                field.fill("Añadir otro almacén")
                revise.click()
                page.evaluate("reply()")
                self.open_task(page, REVIEW)
                self.assertEqual(field.input_value(), "")
                page.locator('[data-act="approve"]').click()
                self.assertEqual(page.evaluate("posts.map(([url,data]) => [url.split('/').pop(),data.feedback])"),
                                 [["revise", "Añadir código de almacén"], ["revise", "Añadir otro almacén"], ["approve", ""]])
                page.evaluate("reply()")

    def test_decision_summary(self):
        for engine, browser in self.engines.items():
            with self.subTest(engine=engine), self.controlled(browser) as page:
                question = "¿Qué ejemplares cuentan?"
                options = ["Solo los confirmados (recomendado)", "Todos, incluidos los desconocidos", "Los conocidos"]
                self.open_task(page, dict(status="blocked", detail=question, options=options,
                    summary="### Decisión pendiente\nEl criterio determina los huecos.",
                    preflight=[dict(name="docker", status="available")],
                    depends_on=[dict(id="inventario", done=True)], overlaps={"otra":["api/export.py"]}))
                body = page.locator("#p-body")
                visible = body.inner_text()
                self.assertTrue(visible.startswith(question), visible)
                self.assertIn("El criterio determina los huecos.", visible)
                self.assertEqual(visible.lower().count("recomendada"), 1)
                for text in ["Decisión pendiente", "(recomendado)", "Entorno del proyecto", "inventario", "api/export.py"]:
                    self.assertNotIn(text, visible)
                self.assertEqual(body.locator("[data-answer]").count(), 3)
                body.get_by_text("Más información", exact=True).click()
                self.assertIn("api/export.py", body.inner_text())
                page.evaluate("change({detail:'¿Qué criterio usamos?'})")
                self.assertNotIn("api/export.py", body.inner_text())
                body.locator("[data-answer]").first.click()
                self.assertTrue(body.locator("[data-answer]").last.is_disabled())
                self.assertEqual(page.evaluate("posts[0][1].feedback"), options[0])
                page.evaluate("reply()")

    def test_EJE_010_permission(self):
        for engine, browser in self.engines.items():
            with self.subTest(engine=engine), self.controlled(browser) as page:
                self.open_task(page, {**PERMISSION, "command": "", "options": ["Primera", "Otra"]})
                page.locator('[data-answer="Otra"]').click()
                page.evaluate("reply()")
                self.open_task(page, PERMISSION)
                self.assertEqual(page.locator(".cmd").text_content(), PERMISSION["command"])
                self.assertEqual(page.locator("[data-answer]").count(), 0)
                command = "python3 -c " + "x" * 3000
                page.evaluate("command => change({command, detail:'¿Das permiso? La descarga ya terminó.'})", command)
                self.assertEqual(page.locator(".decision h3").inner_text(), "¿Das permiso?")
                self.assertIn("La descarga ya terminó.", page.locator("#p-body").inner_text())
                self.assertEqual(page.locator(".cmd").text_content(), command)
                self.assertTrue(page.locator(".cmd").evaluate(
                    "el => el.scrollHeight > el.clientHeight && el.scrollWidth <= el.clientWidth"))
                self.assertLessEqual(page.locator('[data-act="allow"]').bounding_box()["y"], 800)
                field = page.locator("#feedback")
                field.fill("Sin permiso")
                page.evaluate("change({command:'otra orden'})")
                self.assertEqual(field.input_value(), "")
                page.evaluate("change({command:'otra orden más'})")
                field.fill("No la ejecutes")
                field.press("Enter")
                page.evaluate("reply()")
                self.open_task(page, PERMISSION)
                page.locator('[data-act="allow"]').click()
                self.assertEqual(page.evaluate("posts.map(([url,data]) => [url.split('/').pop(),data.feedback])"),
                                 [["answer", "Otra"], ["answer", "No la ejecutes"], ["allow", ""]])
                page.evaluate("reply()")

    def test_EJE_010_operator_task(self):
        for engine, browser in self.engines.items():
            with self.subTest(engine=engine), self.controlled(browser) as page:
                text = page.locator("#bot-text")
                page.locator("#bot-open").click()
                text.fill("Revisar la cola")
                page.locator("#bot-close").click()
                self.open_task(page, dict(title="Exportar pedidos", status="blocked", detail="Falta el CSV"))
                consult = page.locator("#task-operator")
                consult.click()
                for part in ("Exportar pedidos", "example", "Falta el CSV"):
                    self.assertIn(part, text.input_value())
                page.locator("#bot-close").click()
                page.evaluate("change({status:'error', detail:'Formato incorrecto'})")
                consult.click()
                self.assertIn("Formato incorrecto", text.input_value())
                text.fill("¿Qué formato acepta?")
                page.locator("#bot-close").click()
                page.locator("#p-close").click()
                page.locator("#bot-open").click()
                self.assertEqual(text.input_value(), "Revisar la cola")
                page.locator("#bot-close").click()
                page.locator('.chip[data-id="example"]').click()
                consult.click()
                self.assertEqual(text.input_value(), "¿Qué formato acepta?")
                self.assertEqual(page.evaluate("posts.length"), 0)
                page.locator("#bot-send").click()
                self.assertEqual(page.evaluate("posts.map(([,d]) => [d.feature,d.text])"),
                                 [["example", "¿Qué formato acepta?"]])
                page.evaluate("reply()")

    def test_EJE_010_operator(self):
        for engine, browser in self.engines.items():
            with self.subTest(engine=engine), self.controlled(browser) as page:
                page.locator("#bot-open").click()
                page.locator("#bot-level").select_option("read")
                text = page.locator("#bot-text")
                self.assertEqual(page.evaluate("[59,3600,172800].map(n => ago(Date.now()/1000-n))"),
                                 ["hace 59 s", "hace 1 h", "hace 2 días"])
                text.fill("Solo para el operador")
                page.evaluate("update({...state, bot:{...state.bot,mode:'proposal',proposal_state:'decision'}},false)")
                self.assertEqual(text.input_value(), "")
                page.evaluate("update({...state, bot:{...state.bot,mode:'assistant',proposal_state:null}},false)")
                self.assertEqual(text.input_value(), "Solo para el operador")
                text.fill("Revisa la cola")
                text.press("Enter")
                page.evaluate("reply('No se pudo enviar')")
                self.assertEqual(text.input_value(), "Revisa la cola")
                self.assertIn("No se pudo", page.locator("#bot-msg").inner_text())
                page.locator("#bot-send").click()
                page.evaluate("reply(null,{bot:{...state.bot,busy:true,steps:['Revisando']}})")
                page.locator("#bot-stop").click()
                page.evaluate("reply(null,{bot:{...state.bot,busy:false}})")
                for choice in ("0", "1"):
                    page.evaluate("""update({...state,bot:{...state.bot,request:{level:'board',action:'Pausar cola'}}},false)""")
                    self.assertIn("Pausar cola", page.locator(".request").inner_text())
                    self.assertIn("permiso general", page.locator(".request").inner_text())
                    page.locator(f'[data-allow="{choice}"]').click()
                    page.evaluate("reply(null,{bot:{...state.bot,request:null}})")
                    self.assertEqual(page.locator("#bot-level").input_value(), "read")
                self.assertEqual(page.evaluate("posts.map(([url,data]) => [url.split('/').pop(),data.allow ?? data.level])"),
                                 [["send", "read"], ["send", "read"], ["stop", None], ["answer", False], ["answer", True]])

    def test_EJE_010_proposal(self):
        item = dict(id="avisos", title="Avisos", summary="Resumen", motivation="Avisar", scope="Avisar a tiempo",
                    impact="Nuevos requisitos", areas=["activity"], depends_on=[], visual=True)

        def fake(executor, prompt, *args, **kwargs):
            if "Inicia la conversación" in prompt:
                return dict(reply="¿Qué propones?", state="decision", options="", proposal=""), "test"
            return dict(reply="Revisa", state="confirm", options="", proposal=json.dumps(item)), "test"

        original = json.loads((self.root / INDEX).read_text())
        with patch.object(board_module, "execute", side_effect=fake):
            for engine, browser in self.engines.items():
                item["id"] = "avisos-" + engine
                for empty in (False, True):
                    if empty:
                        self.write_index([])
                        self.git("add", INDEX)
                        self.git("commit", "-m", "test: empty board")
                    with self.subTest(engine=engine, empty=empty), self.page(browser, 390) as page:
                        if empty:
                            page.get_by_test_id("tablero.tarjetas.vacio").wait_for()
                        page.get_by_test_id("propuestas.lista.agregar").click()
                        page.get_by_test_id("conversacion.mensaje.idea").wait_for()
                        page.locator("#bot-text").fill("Avisos")
                        page.locator("#bot-send").click()
                        page.get_by_test_id("conversacion.confirmacion.alcance").wait_for()
                        self.assertNotIn(item["id"], (self.root / INDEX).read_text())
                        action = "confirmar" if empty else "cancelar"
                        page.get_by_test_id("conversacion.confirmacion." + action).click()
                        page.locator("#bot.open").wait_for(state="hidden")
                        self.assertEqual(item["id"] in (self.root / INDEX).read_text(), empty)
                    if empty:
                        self.write_index(original)
                        self.git("add", INDEX)
                        self.git("commit", "-m", "test: restore initial drafts")

    def measure(self, page, frame, width, height, zoom=1):
        page.set_viewport_size({"width": width, "height": height})
        page.evaluate("scale => document.documentElement.style.zoom = scale", zoom)
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        issues = page.evaluate("""() => {
          const errors = [];
          const panel = document.querySelector('.panel.open');
          if (document.documentElement.scrollWidth > innerWidth + 1) errors.push('document width');
          if (panel && panel.getBoundingClientRect().bottom > innerHeight + 1) errors.push('panel height');
          const root = panel || document;
          for (const el of root.querySelectorAll('button, select, textarea, a.action, summary')) {
            if (!el.getClientRects().length || getComputedStyle(el).visibility === 'hidden') continue;
            const r = el.getBoundingClientRect();
            const name = el.id || el.textContent.trim().slice(0,30);
            if (!el.closest('.track-wrap') && (r.left < -1 || r.right > innerWidth + 1)) errors.push(name+' outside');
            if (matchMedia('(pointer:coarse), (max-width:640px)').matches &&
                (r.height < 43.9 || r.width < 43.9)) errors.push(name+' '+r.width+'x'+r.height);
          }
          for (const el of root.querySelectorAll('.steps time, .trail time, .cmd, .actions, .board-setting, .chip')) {
            if (el.scrollWidth > el.clientWidth + 1 && el.clientWidth) errors.push(el.className+' overflow');
          }
          return errors;
        }""")
        self.assertEqual(issues, [], (frame, width, height, zoom, issues))

    def test_EJE_010_layout(self):
        captures = os.environ.get("BOARD_CAPTURES")
        if captures:
            Path(captures).mkdir(parents=True, exist_ok=True)
        for engine, browser in self.engines.items():
            for frame, mobile in product(PLAN["frames"], (True, False)):
                name = frame["frame"]
                fixture = PLAN["fixtures"][frame["fixture"]]
                with self.subTest(engine=engine, frame=name, mobile=mobile), board_fixture(fixture) as origin:
                    viewport = {"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900}
                    page = browser.new_page(viewport=viewport, has_touch=mobile, is_mobile=mobile, reduced_motion="reduce")
                    try:
                        page.set_default_timeout(8000)
                        page.route("https://**/*", lambda route: route.abort())
                        page.add_init_script("window.marked={parse:s=>s};window.DOMPurify={sanitize:s=>s};")
                        if "reject" in frame:
                            page.route("**/api/features/*/revise?*", lambda r: r.fulfill(
                                status=409, json={"error": "No se pudo enviar. Vuelve a intentarlo."}))
                        run_steps(page, origin, frame["steps"], "")
                        if name == "tablero/tarjetas":
                            page.locator("#stages .chip.working").wait_for()
                            self.assertIn("1 en curso · 1 en cola", page.locator("#queue-summary").inner_text())
                        sizes = [(390, 844), (639, 800), (640, 800), (641, 800), (844, 390), (320, 720)]
                        for width, height in sizes if mobile else [(1440, 900)]:
                            self.measure(page, name, width, height)
                            if captures and width in (390, 1440):
                                path = Path(captures) / f"{engine}-{width}-{name.replace('/', '-')}.png"
                                page.screenshot(path=path, full_page=not page.locator(".panel.open").count())
                        if not mobile:
                            continue
                        self.measure(page, name, 390, 844, 2)
                        # Simulate display insets and a virtual keyboard reducing the visible area.
                        page.evaluate("""() => {
                          for (const style of document.querySelectorAll('style')) {
                            style.textContent = style.textContent.replace(/env\\(safe-area-inset-[a-z]+\\)/g,'12px');
                          }
                        }""")
                        self.measure(page, name, 390, 350)
                        field = page.locator(".panel.open textarea:visible")
                        if field.count():
                            field.focus()
                            field.scroll_into_view_if_needed()
                            self.assertTrue(field.evaluate("""e => e === document.activeElement &&
                                e.getBoundingClientRect().bottom <= innerHeight+1"""))
                        for button in page.locator(".panel.open .foot button:visible, .panel.open .close").all():
                            button.scroll_into_view_if_needed()
                            self.assertTrue(button.evaluate("""e => {
                              const r=e.getBoundingClientRect();
                              return r.top >= -1 && r.bottom <= innerHeight+1 &&
                                e.contains(document.elementFromPoint(r.left+r.width/2, r.top+r.height/2));
                            }"""), button.inner_text())
                    finally:
                        page.close()


if __name__ == "__main__":
    # Keep the short selectors from the approved verification plan.
    unittest.main(argv=[arg.replace("BoardMobile.test_", "BoardMobile.test_EJE_010_")
                        if arg.startswith("BoardMobile.test_") and "EJE_010" not in arg else arg
                        for arg in sys.argv])
