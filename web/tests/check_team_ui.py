"""Optional end-to-end browser check. Runs exclusively against an isolated local test lab."""

import os
from pathlib import Path
import threading

from playwright.sync_api import sync_playwright  # pylint: disable=import-error
from werkzeug.serving import make_server
from test_team import KEY, URL, Lab, Quiet  # pylint: disable=import-error

DESKTOP = {"width": 1440, "height": 960}
MOBILE = {"width": 390, "height": 844}
TITLE = "可修复聚合物的性能评价"
DIRECTORY = os.environ.get("REVIEWGIT_CAPTURE_DIR")


def seed(client):
    def post(url, **data):
        response = client.post(url, json=data)
        assert response.status_code in (200, 201), response.get_data(as_text=True)
        return response.get_json()

    template = post("/api/templates", name="性能和测试", fields=["测试条件"])
    for sid, (title, text) in enumerate(
        [
            (
                "动态网络的修复效率评价 · 示例 A",
                "在 60 ℃ 下修复 2 h 后，实验组强度恢复至初始值的 82%。",
            ),
            (
                "薄膜拉伸测试与对照设计 · 示例 B",
                "试样厚度为 0.5 mm，拉伸速率为 50 mm/min，每组测试 5 个试样。",
            ),
            ("重复修复后的力学响应 · 示例 C", "第三次修复后，对照组强度恢复至初始值的 58%。"),
        ],
        1,
    ):
        paper = post("/api/papers", title=title, abstract=text, year="2026")
        post("/api/extract", paper_id=paper["id"], template_id=template["id"])
        if sid <= 2:
            post(f"/api/cards/{sid}/verify", action="approve")
            post(f"/api/cards/{sid}/assign", section_id=sid)


def idle(page, allow_error=False):
    page.locator(".panel:not([aria-busy])").first.wait_for()
    if not allow_error:
        assert not page.locator("#notice").inner_text(), page.locator("#notice").inner_text()
        # Closing the dialog removes its children asynchronously. Read once.
        messages = page.locator("#modal-error").all_inner_texts()
        assert not any(messages), messages


def click(page, action, allow_error=False):
    page.locator(f'[data-act="{action}"]').first.click()
    idle(page, allow_error)


def confirm(page, **values):
    for key, value in values.items():
        page.locator(f'#modal [name="{key}"]').fill(value)
    page.locator('#modal button[type="submit"]').click()
    idle(page)
    assert not page.locator("dialog[open]").count()


def shot(page, key, mobile=True):
    if not DIRECTORY:
        return
    path = Path(DIRECTORY)
    path.mkdir(exist_ok=True, parents=True)
    if page.locator("#msg").count():
        page.locator("#msg:empty").wait_for(state="attached")
    dialog = page.locator("dialog[open]").count() > 0
    for mode, viewport in [("desktop", DESKTOP), ("mobile", MOBILE)][: 2 if mobile else 1]:
        page.set_viewport_size(viewport)
        if not dialog:
            page.locator("body").press("Control+Home")
        page.mouse.move(1, 1)
        page.screenshot(
            path=path / (key + "-" + mode + ".png"), full_page=not dialog, animations="disabled"
        )
    page.set_viewport_size(DESKTOP)
    print("Captured", key, flush=True)


def connect(page, create):
    click(page, "go:sync")
    if create:
        shot(page, "02-sync")
    click(page, "linkTeam:create" if create else "linkTeam:join")
    if create:
        page.locator('[name="include"]').check()
    page.locator('[name="confirmed"]').check()
    shot(page, "03-create" if create else "04-join")
    if create and DIRECTORY:
        page.locator("#modal summary").click()
        shot(page, "03b-preview")
        page.locator("#modal summary").click()
    confirm(
        page,
        url=URL,
        login="lin" if create else "zhou",
        secret=KEY,
        member="林晓" if create else "周宁",
    )
    assert TITLE in page.locator("h1").inner_text()


def compose(page, sid, text):
    click(page, "go:write")
    page.locator("#chapter").select_option(str(sid))
    page.locator("#body").fill(text)
    if page.locator("#proofTray").is_hidden():
        click(page, "tray")
    click(page, "insert:" + str(sid))
    assert f"[证据 #{sid}]" in page.locator("#body").input_value()


def approve(page):
    assert page.locator(".check").count() == 3
    for box in page.locator(".check").all():
        box.check()
    click(page, "approve")


def export(page):
    with page.expect_download() as download:
        click(page, "export:3")
    return download.value.path().read_bytes()


def check_reading(a, b):
    """Amend a middle paragraph, keep its neighbours, discuss and merge it."""
    first = "不同研究采用的修复温度和时间并不相同。比较恢复率之前，需要先说明各组的测试条件。"
    middle = "示例 A 在 60 ℃ 下修复 2 h 后，强度恢复到初始值的 82%。[证据 #1]"
    last = "后文按试样尺寸、拉伸速率和重复次数整理实验方法，便于逐项核对。"
    original = first + "\n\n" + middle + "\n\n" + last
    click(a, "go:write")
    a.locator("#chapter").select_option("1")
    a.locator("#body").fill(original)
    click(a, "submit")
    click(b, "refresh")
    click(b, "go:review")
    approve(b)
    click(b, "merge")
    click(a, "refresh")
    click(a, "go:write")
    if a.locator("#proofTray").is_visible():
        click(a, "tray")
    assert "周宁" in a.locator("#part-2 .byline").inner_text()
    a.locator(".reader .passage").nth(1).click()
    idle(a)
    assert a.locator("#body").input_value() == middle
    assert "50 mm/min" in a.locator(".reader").inner_text()
    revised = middle.replace("强度恢复到", "实验组的拉伸强度恢复至")
    a.locator("#body").fill(revised)
    assert a.locator("#proofTray").is_hidden()
    width = a.locator("#body").bounding_box()["width"]
    shot(a, "34-edit")
    click(a, "expand")
    assert a.locator("#body").bounding_box()["width"] > width
    shot(a, "35-wide", False)
    click(a, "expand")
    click(a, "tray")
    shot(a, "36-proof", False)
    click(a, "tray")
    click(a, "edition:main")
    assert "实验组的拉伸" not in a.locator(".reader").inner_text()
    click(a, "edition:preview")
    assert a.locator("#body").input_value() == revised
    click(a, "whole")
    changed = original.replace(middle, revised)
    assert a.locator("#body").input_value() == changed
    click(a, "submit")
    click(b, "refresh")
    click(b, "go:review")
    assert b.locator(".proposal ins").count() and b.locator(".proposal del").count()
    assert first in b.locator(".reader").inner_text()
    assert last in b.locator(".reader").inner_text()
    shot(b, "37-review")
    comment = "与原句对照后，建议保留“实验组”，并确认强度指标的具体定义。"
    b.locator("#commentText").fill(comment)
    b.locator("#reason").fill("请保留实验条件")
    click(b, "comment")
    assert b.locator("#reason").input_value() == "请保留实验条件"
    b.locator("#reason").fill("")
    a.evaluate("checkTeamUpdates()")
    assert "查看新动态" in a.locator("#update").inner_text()
    click(a, "refresh")
    assert comment in a.locator(".discussion").inner_text()
    assert a.locator('[data-act="revise"]').count() == 1
    click(b, "mode:history")
    assert comment in b.locator(".timeline").inner_text()
    shot(b, "38-timeline")
    b.locator("#filterSection").select_option("2")
    assert comment not in b.locator(".timeline").inner_text()
    click(b, "mode:review")
    approve(b)
    click(b, "merge")
    click(a, "refresh")
    click(a, "go:review")
    assert "实验组的拉伸" in a.locator(".reader").inner_text()
    click(a, "mode:ranking")
    assert a.locator(".ranking li").count() == 2
    shot(a, "39-ranking")
    totals = a.locator(".ranking li").evaluate_all(
        "rows=>rows.map(row=>parseInt(row.querySelector('.pair > b').textContent))"
    )
    assert totals[0] >= totals[1] > 0
    click(a, "rank:submit")
    assert a.locator(".ranking li").count() == 2
    a.set_viewport_size(MOBILE)
    click(a, "sheet")
    assert a.locator(".reader").is_visible()
    a.locator(".reader .passage").nth(1).click()
    idle(a)
    assert a.locator("#body").input_value() == revised
    assert a.locator("body").evaluate("el => el.scrollWidth <= innerWidth")
    a.set_viewport_size(DESKTOP)
    print("Paragraph editing, comparison, discussion, history, ranking and mobile passed.", flush=True)


def check_team_tree(a, b):
    """A popup opens on the correct team. Only submitted text crosses machines."""
    private = "只给本机作者看的讨论"
    change = "在本节所述的条件下，"
    click(a, "go:tree")
    first = a.locator("#tr-page [data-sentence]").first
    first.click()
    with a.expect_popup() as popup:
        click(a, "tree:edit")
    draft = popup.value
    draft.set_default_timeout(9000)
    input_box = draft.locator("#tr-text")
    input_box.fill(change + input_box.input_value())
    draft.locator("#tr-note").fill(private)
    draft.locator('[data-edit="use"]').click()
    assert change in draft.locator("#body").input_value()
    click(draft, "submit")
    confirm(draft, secret=KEY)
    draft.close()
    click(b, "refresh")
    click(b, "go:tree")
    b.locator(".tr-leaf").filter(has_text="待审核").first.click()
    assert change in b.locator("#tr-page").inner_text()
    assert private not in b.locator("#tr-work").inner_text()
    click(b, "go:review")
    approve(b)
    click(b, "merge")
    click(a, "refresh")
    click(a, "go:tree")
    assert change in a.locator("#tr-page").inner_text()
    a.locator(".tr-leaf").filter(has_text=private).first.wait_for()
    print("Private tree window, cross-machine review and merge passed.", flush=True)


def journey(lab, a, b):
    shot(a, "01-local")
    click(a, "settings")
    shot(a, "01b-settings")
    confirm(a, person="林晓", title=TITLE)
    click(a, "go:book")
    shot(a, "01c-library")
    click(a, "studyLegacy")
    click(a, "import")
    shot(a, "01d-import")
    click(a, "cancel")
    connect(a, True)
    connect(b, False)
    shot(a, "05-tasks")
    click(a, "go:write")
    click(a, "addSection")
    shot(a, "05b-section")
    click(a, "cancel")
    click(a, "go:book")
    shot(a, "06-evidence")
    click(a, "share")
    shot(a, "07-share")
    click(a, "cancel")
    compose(a, 1, "动态网络的强度恢复取决于修复条件。示例 A 在 60 ℃ 下恢复了初始强度的 82%。")
    compose(b, 2, "每组测试 5 个厚度为 0.5 mm 的薄膜试样，拉伸速率为 50 mm/min。")
    shot(a, "08-write")
    shot(b, "09-method")
    lab.online = False
    click(a, "submit", True)
    assert "保留" in a.locator("#notice").inner_text()
    shot(a, "10-offline")
    lab.online = True
    click(a, "submit")
    shot(a, "11-sent")
    click(b, "submit")
    click(b, "go:review")
    b.locator("#reason").fill("请补上 2 h 的修复时间，方便读者比较相同条件下的结果。")
    shot(b, "12-review")
    click(b, "return")
    click(a, "refresh")
    shot(a, "13-return")
    click(a, "revise")
    a.locator("#body").fill("示例 A 在 60 ℃ 下修复 2 h 后，实验组强度恢复到初始值的 82%。[证据 #1]")
    shot(a, "14-revise")
    click(a, "submit")
    click(b, "refresh")
    click(b, "compare:prior")
    assert "2 h" in b.locator(".proposal").inner_text()
    click(a, "go:review")
    approve(a)
    shot(a, "15-approved")
    click(b, "refresh")
    approve(b)
    click(b, "merge")
    shot(b, "16-first")
    click(a, "merge")
    click(b, "refresh")
    result = export(a)
    assert result == export(b)
    assert "60 ℃" in result.decode() and "50 mm/min" in result.decode()
    print("Two identical exports:", len(result), "bytes", flush=True)
    click(a, "tag")
    shot(a, "17-tag")
    confirm(a, name="第一轮互审稿")
    shot(a, "18-version")
    click(a, "go:sync")
    shot(a, "19-activity")
    a.reload()
    idle(a)
    click(a, "refresh")
    shot(a, "20-login")
    confirm(a, secret=KEY)
    for page, word in [(a, "补充研究范围。"), (b, "补充比较条件。")]:
        click(page, "go:write")
        page.locator("#chapter").select_option("1")
        page.locator("#body").fill(word + page.locator("#body").input_value())
        click(page, "submit")
    click(b, "go:review")
    approve(b)
    click(b, "merge")
    click(b, "go:review")
    shot(b, "21-conflict")
    assert b.locator('[data-act="revise"]').count() == 1
    click(b, "revise")
    shot(b, "22-compare")
    b.locator("#body").fill("补充研究范围。" + b.locator("#body").input_value())
    click(b, "submit")
    click(a, "refresh")
    click(a, "go:review")
    approve(a)
    click(a, "merge")
    assert "补充研究范围。补充比较条件。" in a.locator("#stage").inner_text()
    click(a, "go:review")
    shot(a, "23-done")
    click(a, "go:sync")
    click(a, "leaveTeam")
    assert "本地项目" in a.locator("#status").inner_text()
    click(a, "go:sync")
    shot(a, "23b-switch")
    click(a, "enterTeam")
    assert "团队稿 v5" in a.locator("#status").inner_text()
    click(a, "refresh")
    confirm(a, secret=KEY)
    check_reading(a, b)
    check_team_tree(a, b)
    if DIRECTORY:
        origin = a.url.split("/#")[0].rstrip("/")
        a.goto(origin + "/classic", wait_until="networkidle")
        for index, name in enumerate(
            ("papers", "templates", "extract", "outline", "collaboration"), 24
        ):
            a.locator("#tab-" + name).click()
            a.wait_for_load_state("networkidle")
            shot(a, str(index) + "-" + name)
        a.goto(origin + "/demo/#overview", wait_until="networkidle")
        shot(a, "29-demo")
        a.locator("#mywork").click()
        shot(a, "30-work")
        a.locator("#overview").click()
        a.locator('[data-action="extract"]').first.click()
        a.locator('.next [data-action="candidates"]').first.click()
        a.locator('[data-action="pdf"]:visible').first.wait_for()
        shot(a, "31-candidates")
        a.locator('[data-action="pdf"]:visible').first.click()
        a.locator(".pdf-hit").first.wait_for()
        shot(a, "32-pdf")


def main():
    lab = Lab()
    servers = []
    errors = []
    try:
        with sync_playwright() as engine:
            browser = engine.chromium.launch(executable_path=os.environ.get("REVIEWGIT_CHROMIUM"))
            pages = []
            for name in ("a", "b"):
                app = lab.computer(name)
                if name == "a":
                    seed(app.test_client())
                server = make_server("127.0.0.1", 0, app, threaded=True, request_handler=Quiet)
                threading.Thread(target=server.serve_forever, daemon=True).start()
                servers.append(server)
                page = browser.new_page(
                    viewport=DESKTOP, locale="zh-CN", timezone_id="Asia/Shanghai"
                )
                page.set_default_timeout(9000)
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{server.server_port}/")
                idle(page)
                pages.append(page)
            try:
                journey(lab, pages[0], pages[1])
                assert not errors, errors
                print("Review, revision, merge, sync, export and conflict resolution passed.")
            except Exception:
                print(errors)
                for page in pages:
                    print(page.locator("body").inner_text()[:600])
                raise
            finally:
                browser.close()
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()
        lab.close()


if __name__ == "__main__":
    main()
