"""Review UI in a hosted board with a SameSite session, without a running project."""
import base64
import unittest
from render_ui_catalog import portal

from playwright.sync_api import sync_playwright


PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")


class ReviewBrowser(unittest.TestCase):
    def test_hosted_review(self):
        check_review(portal.engine.board_html(), '<img src="frame.png">', {"frame.png": PNG})


def check_review(board, gallery, images):
    root = "https://panel.test/boards/example/"
    base = root + "api/features/example/artifacts/captures"

    def serve(route):
        url = route.request.url
        if url == root:
            return route.fulfill(body=board, content_type="text/html")
        if url.startswith("https://cdn.jsdelivr.net/"):
            return route.fulfill(content_type="application/javascript", body="""
                window.marked={parse:s=>'<ul><li>'+s+'</li></ul>'};
                window.DOMPurify={sanitize:s=>s};""")
        if "session=test" in route.request.all_headers().get("cookie", ""):
            if url == base:
                return route.fulfill(content_type="text/html", body=gallery)
            if url.startswith(base + "/") and url.split("/")[-1] in images:
                return route.fulfill(content_type="image/png", body=images[url.split("/")[-1]])
        return route.fulfill(status=401)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 800})
        page.context.add_cookies([dict(name="session", value="test", url=root, sameSite="Lax", secure=True)])
        page.route("**/*", serve)
        page.goto(root)
        page.evaluate("""images => {
          state.features = [{id:'example', decisions:[{}], trail:[{}], design:{mode:'visual',references:[]},
            depends_on:[{id:'previous'}], agent:{at:1},
            artifacts:[{id:'captures', label:'Capturas', file:true, images}],
            review:{kind:'proposal',steps:[],specs:[{name:'spec',requirements:[],body:'Texto del requisito'}]}}];
          selected='example';
          $('panel').classList.add('open');
          renderPanel(true);
        }""", list(images))
        summary = page.locator("#p-body").inner_text()
        assert summary.startswith("Qué se va a hacer"), summary
        assert "previous" not in summary and "Plan de implementación" not in summary, summary
        page.get_by_text("Más información", exact=True).click()
        assert "previous" in page.locator("#p-body").inner_text()
        tabs = page.locator("#tabs button").evaluate_all("els => els.map(el => el.dataset.tab)")
        assert tabs[-3:] == ["decisions", "repairs", "trail"], tabs
        page.locator(".spec summary").click()
        assert page.locator(".spec details li").evaluate("li => getComputedStyle(li).display") == "list-item"
        page.locator('[data-tab="art:captures"]').click()
        frame = page.frame_locator("#p-body iframe")
        frame.locator("img").first.wait_for(state="attached", timeout=8000)
        widths = frame.locator("img").evaluate_all("""imgs => Promise.all(imgs.map(async img => {
          img.loading='eager';
          await img.decode();
          return img.naturalWidth;
        }))""")
        assert len(widths) == len(images) and all(widths), widths
        browser.close()


if __name__ == "__main__":
    unittest.main()
