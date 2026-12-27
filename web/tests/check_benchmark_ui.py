"""Optional end-to-end test. Two independent browser profiles, one synthetic passage."""
import hashlib
import json
import os
from pathlib import Path
import threading

from playwright.sync_api import sync_playwright  # pylint: disable=import-error
from werkzeug.serving import make_server
from check_team_ui import Lab, Quiet, DESKTOP, MOBILE, shot  # pylint: disable=import-error

TEXT = "本研究测量了薄膜的拉伸强度。升温后，拉伸强度降低。"
BASE = Path(__file__).resolve().parents[1] / "static/benchmark"


def save(page, path):
    with page.expect_download() as event:
        page.click("#export")
    event.value.save_as(path)
    assert TEXT[:8] not in path.read_text(encoding="utf-8")


def label(page, role):
    page.wait_for_selector("#text p")
    page.evaluate("""() => {
        const n = document.querySelector('#text p span').firstChild;
        const k = n.textContent.indexOf('拉伸强度');
        getSelection().setBaseAndExtent(n,k,n,k+4);
    }""")
    page.click("#add")
    assert "拉伸强度" in page.inner_text("#terms")
    page.click('#roles button:text-is("方法")')
    page.select_option("#voice", "本文陈述")
    page.select_option("#structure", "单主干")
    page.click("#next")
    page.click(f'#roles button:text-is("{role}")')
    page.select_option("#voice", "本文陈述")
    page.select_option("#structure", "单主干")
    page.select_option("#relations", "承接")


def journey(browser, url, directory):
    catalog = json.loads((BASE / "catalog.json").read_text(encoding="utf-8"))
    size = TEXT.index("。") + 1
    case = dict(id="T", mode="research", lang="zh", title="合成样本", doi="10.test/a",
                widths=[size, len(TEXT) - size], hint=TEXT[:6], spaces=[], location="合成正文",
                digest=hashlib.sha256(TEXT.encode()).hexdigest())
    catalog.update(version="synthetic", papers=[case])
    issues = []
    requests = []
    for name in ("a", "b", "c"):
        page = browser.new_page(viewport=DESKTOP)
        page.set_default_timeout(5000)
        page.on("pageerror", lambda e: issues.append(str(e)))
        page.on("request", lambda r: requests.append(r.url))
        page.route("**/benchmark/catalog.json", lambda r: r.fulfill(json=catalog))
        page.goto(url)
        page.wait_for_selector("#roles button")
        if name == "a":
            label(page, "结果")
            page.click('#slots button:text-is("主要结果")')
            shot(page, "benchmark", mobile=False)
            page.set_viewport_size(MOBILE)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.set_viewport_size(DESKTOP)
        page.click("#setup")
        page.fill("#name", name)
        if name == "c":
            page.select_option("#kind", "decision")
            page.set_input_files("#first", directory / "a.json")
            page.set_input_files("#second", directory / "b.json")
        page.click("#enter")
        page.wait_for_selector("#match")
        page.fill("#passage", TEXT.replace("降低", "升高"))
        page.click("#verify")
        page.get_by_text("原句不一致", exact=False).wait_for()
        page.fill("#passage", "前文。" + TEXT + "后文。")
        page.click("#verify")
        label(page, "比较" if name == "b" else "结果")
        if name == "c":
            assert "比较" in page.inner_text("#comparison")
            assert "0 / 1" in page.inner_text("#count")
            page.fill("#note", "模拟仲裁，陈述实验发现")
        assert "1 / 1" in page.inner_text("#count")
        save(page, directory / f"{name}.json")
        page.close()
    assert not issues, issues
    assert all(r.startswith(url.split("/static/")[0] + "/") and "pilot.json" not in r for r in requests)


def main():
    lab = Lab()
    server = make_server("127.0.0.1", 0, lab.computer("blind"), threaded=True, request_handler=Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as engine:
            browser = engine.chromium.launch(executable_path=os.environ.get("REVIEWGIT_CHROMIUM"))
            journey(browser, f"http://127.0.0.1:{server.server_port}/static/benchmark/index.html", lab.root)
            browser.close()
        print("Practice, source matching, blind review and adjudication passed.")
    finally:
        server.shutdown()
        server.server_close()
        lab.close()


if __name__ == "__main__":
    main()
