"""Playwright regression + optional screenshots. No real project or paid model."""
import os
from pathlib import Path
import threading
from unittest.mock import patch

from playwright.sync_api import sync_playwright  # pylint: disable=import-error
from werkzeug.serving import make_server
from test_team import Lab, Quiet  # pylint: disable=import-error
from tree_fixture import seed  # pylint: disable=import-error
from check_team_ui import click, idle  # pylint: disable=import-error

WIDTH = {"width": 1440, "height": 960}
PHONE = {"width": 390, "height": 844}
ANSWER = "两组分别报告首次和第三次修复后的恢复率，不能据此判断哪种薄膜的修复性能更好。"


def shot(page, name, full=False):
    directory = os.environ.get("REVIEWGIT_CAPTURE_DIR")
    page.mouse.move(2, 2)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if directory:
        path = Path(directory)
        path.mkdir(exist_ok=True, parents=True)
        page.screenshot(path=path / (name + ".png"), full_page=full, animations="disabled")


def editor(page):
    with page.expect_popup() as event:
        click(page, "tree:edit")
    edit = event.value
    edit.set_viewport_size({"width": 1140, "height": 930})
    edit.locator("#tr-text").wait_for()
    return edit


def edit_action(edit, key):
    edit.locator(f'[data-edit="{key}"]').click()


def saved(edit):
    edit.wait_for_function("document.querySelector('#tr-status').textContent.includes('已保存')")


def journey(page, data, calls):
    idle(page)
    assert page.locator(".tr-mark").inner_text() == data["selected"]
    shot(page, "project-tree")
    click(page, "tree:compare:here")
    assert page.locator(".tr-cols .tr-card").count() == 2
    for text in data["variants"].values():
        assert text in page.locator(".tr-cols").inner_text()
    shot(page, "tree-compare")
    page.locator(".tr-cols .tr-card").filter(has_text="林晓").get_by_text("差异与讨论").click()
    idle(page)
    assert "沈航" in page.locator("#tr-page").inner_text()
    click(page, "tree:back")
    first = editor(page)
    other = editor(page)
    other.locator("#tr-text").fill("试试平行方案。")
    other.locator("#tr-note").fill("第二份草稿")
    saved(other)
    other.close()
    first.locator("#tr-template").select_option("比较研究")
    first.locator(".tr-inputs summary").click()
    first.locator(".tr-cite input").first.check()
    edit_action(first, "ask")
    assert "两篇" in first.locator("#tr-ai-error").inner_text() and not calls
    first.locator(".tr-cite input").last.check()
    first.locator("#tr-question").fill("保留原来的实验条件，只改最后的结论。")
    saved(first)
    first.locator("#tr-note").evaluate("e=>document.activeElement.blur()")
    first.evaluate("scrollTo(0,0)")
    shot(first, "tree-editor", True)
    first.locator(".tr-inputs summary").click()
    edit_action(first, "ask")
    first.locator('[data-edit="accept"]').wait_for()
    assert first.locator("#tr-text").input_value() == data["selected"]
    assert calls[-1]["history"] == [] and "82%" in calls[-1]["context"]
    first.evaluate("scrollTo(0,0)")
    shot(first, "tree-rewrite", True)
    edit_action(first, "accept")
    assert first.locator("#tr-text").input_value() == ANSWER
    edit_action(first, "undo")
    assert first.locator("#tr-text").input_value() == data["selected"]
    edit_action(first, "chat")
    for i, question in enumerate(("两个恢复率可以直接比较吗？", "压缩成一句话。"), 1):
        first.locator("#tr-question").fill(question)
        edit_action(first, "ask")
        first.locator(".tr-message:not(.mine)").nth(i-1).wait_for()
        saved(first)
    assert len(calls[-1]["history"]) == 2 and not calls[-2]["history"]
    assert "平行方案" not in str(calls) and "保留原来" not in str(calls[-1])
    first.evaluate("scrollTo(0,0)")
    shot(first, "tree-chat", True)
    first.reload()
    first.locator(".tr-message:not(.mine)").nth(1).wait_for()
    first.locator('[data-edit^="suggest:"]').last.click()
    edit_action(first, "accept")
    saved(first)
    page.reload()
    idle(page)
    assert "第二份草稿" in page.locator("#tr-nav").inner_text()
    page.locator("#tr-nav .tr-leaf").filter(has_text="保留原来的").first.click()
    idle(page)
    assert "压缩成一句话" in page.locator("#tr-page").inner_text()
    page.set_viewport_size({"width": 1440, "height": 1300})
    shot(page, "tree-thread")
    click(page, "tree:back")
    page.set_viewport_size(PHONE)
    page.locator(".tr-para.on").evaluate("e=>e.scrollIntoView({block:'center'})")
    shot(page, "tree-mobile")
    click(page, "tree:compare:here")
    assert page.locator(".tr-cols").evaluate("n=>n.scrollWidth<=n.clientWidth")
    page.set_viewport_size(WIDTH)
    edit_action(first, "use")
    first.locator("#body").wait_for()
    assert first.locator("#body").input_value() == data["text"].replace(data["selected"], ANSWER)
    click(first, "submit")
    assert "审核" in first.locator("#stage").inner_text()
    first.close()
    page.reload()
    idle(page)
    click(page, "tree:compare:here")
    # Two other authors + two parallel drafts. The same submission counts only once.
    assert page.locator('[data-compare="0"] option').count() == 4
    click(page, "tree:back")
    check_conflict(page)
    check_fallback(page)


def check_conflict(page):
    a = editor(page)
    a.locator("#tr-text").fill("保留第一种表述。")
    saved(a)
    b = page.context.new_page()
    b.goto(a.url)
    b.locator("#tr-text").fill("另一窗口已经修改。")
    saved(b)
    edit_action(a, "use")
    a.locator("#tr-ai-error").get_by_text("另一个窗口", exact=False).wait_for()
    assert a.locator("#tr-text").input_value() == "保留第一种表述。"
    edit_action(a, "fork")
    saved(a)
    assert a.url != b.url
    a.reload()
    assert a.locator("#tr-text").input_value() == "保留第一种表述。"
    b.reload()
    assert b.locator("#tr-text").input_value() == "另一窗口已经修改。"
    a.close()
    b.close()


def check_fallback(page):
    page.evaluate("window.open=()=>null")
    page.locator('[data-act="tree:edit"]').click()
    page.locator("#tr-question").fill("未发送的问题也可找回")
    saved(page)
    edit_action(page, "home")
    page.locator("#tr-nav .tr-leaf").filter(has_text="未发送的问题").first.wait_for()
    click(page, "tree:quiet")
    assert not page.locator("#tr-nav").is_visible()
    click(page, "tree:quiet")


def main():
    lab = Lab()
    app = lab.computer("tree")
    client = app.test_client()
    data = seed(client)
    server = make_server("127.0.0.1", 0, app, threaded=True, request_handler=Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    calls, errors = [], []

    def fake(payload):
        calls.append(payload)
        if payload["mode"] == "chat" and not payload["history"]:
            return {"reply": "不能直接比较。温度和时长相同，但甲组报告首次修复，乙组报告第三次修复。"}
        return {"reply": ANSWER}

    try:
        with (patch.dict(os.environ, REVIEWGIT_DSH_BRIDGE_KEY="isolatedtestonly"*2),
              patch("tree_ai.ask", side_effect=fake), sync_playwright() as engine):
            browser = engine.chromium.launch(executable_path=os.environ.get("REVIEWGIT_CHROMIUM"))
            ctx = browser.new_context(viewport=WIDTH, locale="zh-CN", timezone_id="Asia/Shanghai")
            ctx.set_default_timeout(4800)
            ctx.on("page", lambda tab: tab.on("pageerror", lambda e: errors.append(str(e))))
            ctx.add_init_script("""if(location.protocol==='http:')localStorage.setItem("reviewgit.identity",JSON.stringify({me:"苏晴"}))""")
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            try:
                journey(page, data, calls)
            finally:
                if errors:
                    print(errors)
            assert not errors
            browser.close()
        workspace = client.get("/api/workspace").get_json()
        assert len(workspace["reviews"]) == 6
        assert workspace["timeline"][-1]["author"] == "苏晴"
        assert "压缩成一句话" not in str(workspace) and "第二份草稿" not in str(workspace)
        assert next(b for b in workspace["blocks"] if b["key"] == data["block_key"])["content"]["text"] == data["text"]
        print("Two editors, comparison, template, isolated chat, recovery and handoff passed.")
    finally:
        server.shutdown()
        server.server_close()
        lab.close()


if __name__ == "__main__":
    main()
