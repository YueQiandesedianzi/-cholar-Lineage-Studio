"""Local browser journey using synthetic papers and a deterministic analysis double."""

import os
import threading
from unittest.mock import patch
from playwright.sync_api import sync_playwright  # pylint: disable=import-error
from werkzeug.serving import make_server

from check_team_ui import (  # pylint: disable=import-error
    DESKTOP,
    MOBILE,
    Lab,
    Quiet,
    approve,
    click,
    confirm,
    idle,
    shot,
)

TITLE = "可修复聚合物的性能评价"
PAPERS = [
    ("动态网络的强度恢复与修复条件", "林晓，张帆", "2026"),
    ("多次修复后薄膜的力学响应", "周宁，沈航", "2025"),
    ("软段比例对薄膜延展性的影响", "俞遥，王青", "2025"),
    ("室温下的界面愈合与应力松弛", "方冬，罗宇", "2024"),
    ("不同拉伸速率下的断裂行为", "夏岚，赵一", "2023"),
]
TEXT = """引言
不同实验室采用的热处理条件各不相同，修复效率与温度的关系尚未厘清。本文比较了两种温度下同一配方薄膜的强度恢复情况。

方法
每组测试 5 个厚度为 0.5 mm 的薄膜试样，拉伸速率为 50 mm/min。将切断的薄膜重新贴合，在 25 ℃ 和 60 ℃ 下分别放置 2 h。

结果
修复 2 h 后，60 ℃ 组的拉伸强度恢复至初始值的 82%，25 ℃ 组为 46%。两组均未观察到明显的厚度变化。

图 2. 不同温度下的强度恢复。（a）拉伸曲线。（b）强度恢复率。

讨论
较高温度可能促进界面处链段运动。本研究只考察一种薄膜，未评估多次修复后的疲劳行为。"""
TEXT_B = """引言
反复损伤对修复能力的影响尚未得到充分讨论。
方法
在 60 ℃ 下对试样进行三轮修复，每轮持续 2 h。
结果
第三次修复后，薄膜拉伸强度恢复至初始值的 58%。
讨论
不同循环次数的实验可能无法直接比较。"""


def zotero(path):
    rows = [
        dict(
            key=f"PAPER{i:03d}",
            data=dict(title=t + " · 示例", date=y, creators=[dict(creatorType="author", name=a)]),
        )
        for i, (t, a, y) in enumerate(PAPERS)
    ]
    if path.startswith("collections?"):
        return [dict(key="SET00001", data=dict(name="综述 · 合成示例"))]
    if "items/top?" in path:
        return rows
    key = path.split("/")[1]
    if "/children" in path:
        return [
            dict(
                key="INDEX" + key[-3:],
                data=dict(itemType="attachment", contentType="application/pdf"),
            )
        ]
    if path.endswith("/fulltext"):
        return dict(content=TEXT if key == "INDEX000" else TEXT_B, indexedPages=1, totalPages=1)
    return rows[int(key[-3:])]


def analysis(data):
    assert set(data) == {"field", "goal", "quote", "feedback"}
    if "82%" in data["quote"]:
        return "修复时间同为 2 h 时，60 ℃ 组和 25 ℃ 组的拉伸强度分别恢复到初始值的 82% 和 46%。"
    if data["field"] == "图 2":
        return "图 2a 展示拉伸曲线，图 2b 比较强度恢复率。图注未给出具体数值，需对照原图核实。"
    return data["quote"]


def capture(page, name):
    shot(page, name, mobile=False)
    page.set_viewport_size(MOBILE)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), name
    page.set_viewport_size(DESKTOP)


def member(page, name):
    click(page, "settings")
    confirm(page, person=name, title=TITLE)


def journey(page):
    member(page, "林晓")
    click(page, "go:task")
    capture(page, "00-home")
    click(page, "go:book")
    page.locator("#zcollection").select_option("SET00001")
    page.locator("#zquery").press("Enter")
    idle(page)
    capture(page, "01-library")
    click(page, "go:format")
    capture(page, "02-template")
    for i in range(2):
        click(page, "go:book")
        click(page, "studyPick:PAPER00" + str(i))
        if i == 0:
            page.locator("#articleText mark").evaluate(
                """node => {
                const sel=window.getSelection(), r=document.createRange();
                r.setStart(node.firstChild,0);r.setEnd(node.firstChild,14);
                sel.removeAllRanges();sel.addRange(r);
                }"""
            )
            click(page, "studyQuote")
            assert len(page.locator("#articleText mark").inner_text()) == 14
            assert not page.locator("#claim").input_value()
        click(page, "studySlot:R")
        if i == 0:
            assert "82%" in page.locator("#articleText mark").inner_text()
            page.locator("#feedback").fill("请同时写出两组的温度和修复时间。")
            click(page, "studyReview:suggest")
        click(page, "studyReview:analyze")
        assert page.locator('[data-act="studyReview:approve"]').is_disabled()
        page.locator("#agreeQuote").check()
        if i == 0:
            capture(page, "03-analysis")
        click(page, "studyReview:approve")
        if i == 0:
            click(page, "studySlot:F0")
            assert "图 2" in page.locator("#articleText mark").inner_text()
            click(page, "studyReview:analyze")
            click(page, "studyPdf")
            assert page.locator(".pdfViewport canvas").is_visible()
            capture(page, "04-figure")
            click(page, "studyPdf")
    click(page, "go:outline")
    click(page, "studyNode:3")
    click(page, "studyNew:sub:3")
    confirm(page, title="温度与循环次数")
    click(page, "studyNew:para:5")
    page.locator('[name="role"]').select_option("lead")
    confirm(page, title="比较的前提", point="比较强度恢复率前，需要说明修复条件和循环次数。")
    click(page, "studyNew:para:5")
    for i in range(2):
        click(page, "studyCase")
        page.locator('[name="source"]').nth(i).select_option(str(i + 1))
    page.locator('[name="figure"]').first.fill("图 2a–b")
    page.locator('[name="caption"]').first.fill(
        "图 1. 温度对强度恢复的影响。（a）拉伸曲线。（b）恢复率。改编自 [1]。"
    )
    confirm(
        page,
        title="修复条件影响强度恢复",
        point="比较不同材料时，需要区分热处理条件和修复次数。",
        assessment="两项研究的循环次数不同，不能直接据此给材料排序。",
        bridge="下文再比较不同配方在相同条件下的表现。",
    )
    member(page, "周宁")
    click(page, "studyNew:para:5")
    page.locator('[name="role"]').select_option("closing")
    confirm(page, title="本节小结", point="温度和循环次数应与恢复率一同报告。")
    click(page, "studyNew:sub:3")
    confirm(page, title="配方与材料结构")
    click(page, "studyNode:7")
    member(page, "林晓")
    capture(page, "05-outline")
    # An author's own introduction need not falsely attribute a source.
    click(page, "studyNode:6")
    click(page, "studyStart:6")
    click(page, "submit")
    member(page, "周宁")
    click(page, "go:review")
    approve(page)
    click(page, "merge")
    click(page, "go:outline")
    click(page, "studyNode:8")
    click(page, "studyStart:8")
    click(page, "submit")
    member(page, "林晓")
    click(page, "go:review")
    approve(page)
    click(page, "merge")
    click(page, "go:outline")
    click(page, "studyNode:7")
    click(page, "studyStart:7")
    body = page.locator("#body").input_value()
    assert "[证据 #1]" in body and "[证据 #2]" in body, body
    capture(page, "06-writing")
    click(page, "submit")
    member(page, "周宁")
    click(page, "go:review")
    capture(page, "07-review")
    approve(page)
    click(page, "merge")
    capture(page, "08-version")
    with page.expect_download() as downloaded:
        page.locator(".study > .pair [data-act^='export:']").click()
    doc = downloaded.value.path().read_text(encoding="utf-8")
    assert "## 结果" in doc and "### 温度与循环次数" in doc
    assert "修复条件影响强度恢复" not in doc
    assert doc.index("比较强度恢复率前") < doc.index("82%") < doc.index("一同报告")
    click(page, "studyHistory:7")
    assert page.locator(".event").count() >= 3
    capture(page, "09-history")
    click(page, "cancel")
    click(page, "go:outline")
    click(page, "studyEdit:7")
    confirm(page, title="修复条件影响强度恢复", point="请区分两类条件。")
    click(page, "studyStart:7")
    assert page.locator("#body").input_value() == body


def inspect_language(page):
    """No proposal, case, source or draft is modified by the read-only previews."""
    editor = page.locator("#body")
    text = (
        "甲报告首次修复率为 82%。[证据 #1]乙报告第三次修复率为 58%。[证据 #2]"
        "因此，甲更优。本文将这一现象称为“跃层回弹效应”。"
    )
    editor.fill(text)
    click(page, "inspectDraft")
    assert "排序前" in page.locator("#readingNotes").inner_text()
    capture(page, "10-sentences")
    page.locator("#removePreview summary").click()
    assert "甲更优" not in page.locator("#removePreview").inner_text()
    page.locator("#locateSentence").click()
    assert editor.evaluate("e=>e.value.slice(e.selectionStart,e.selectionEnd)") == "因此，甲更优。"
    assert editor.input_value() == text
    editor.evaluate("e=>e.setSelectionRange(0,0)")
    click(page, "inspectTerms")
    page.locator("#markTerm").wait_for()
    assert "未检出" in page.locator("#termNotes").inner_text()
    assert page.locator("#markTerm select").input_value() == "自定义"
    page.locator("#markTerm input").fill("合成案例，需在首次出现时明确定义")
    page.locator("#markTerm button").click()
    page.get_by_text("已保存到本机", exact=True).wait_for()
    search = page.locator("#termSearch input")
    search.fill("拉伸强度")
    search.press("Enter")
    page.locator(".termSource").first.wait_for()
    assert page.locator(".termSource mark").first.inner_text() == "拉伸强度"
    assert page.locator(".termSource").count() == 2
    capture(page, "11-terms")
    page.locator("#termAll").click()
    page.locator("#termList button").filter(has_text="自定义").first.wait_for()
    page.locator("#exitLanguage").click()
    assert editor.input_value() == text
    click(page, "go:format")
    click(page, "studyMode:review")
    capture(page, "12-templates")
    click(page, "go:read")
    assert page.locator("#readingMode").input_value() == "review"
    assert page.locator('[data-act="studySlot:NT"]').is_visible()
    page.locator("#readingMode").select_option("systematic")
    idle(page)
    assert page.locator('[data-act="studySlot:SB"]').is_visible()
    page.locator("#claim").fill("尚未确认的手写转述")
    page.locator("#readingMode").select_option("review")
    idle(page)
    page.locator("#readingMode").select_option("systematic")
    idle(page)
    assert page.locator("#claim").input_value() == "尚未确认的手写转述"
    page.locator("#readingMode").select_option("research")
    idle(page)
    click(page, "studySlot:R")
    assert page.locator("#claim").input_value()
    click(page, "inspectQuote")
    assert page.locator("#language #sentences").is_visible()
    assert not page.locator("#locateSentence").count()
    page.locator("#exitLanguage").click()
    click(page, "go:write")
    assert editor.input_value() == text


def fixture_pdf(browser, path):
    """A synthetic, vector PDF on disk. The app reads and renders it via the real PDF.js path."""
    path.parent.mkdir(parents=True)
    sheet = browser.new_page()
    sheet.set_content("""<!doctype html><meta charset="utf-8"><style>
    *{box-sizing:border-box}body{margin:30px 45px;color:#222;font:20px/1.65 sans-serif}
    header{font:18px Georgia;padding-bottom:12px;border-bottom:1px solid #777}
    svg{display:block;margin:15px auto}text{font:18px sans-serif}
    </style><header>ReviewGit &nbsp; / &nbsp; SYNTHETIC PAPER &nbsp; · &nbsp; FIGURES</header>
    <svg viewBox="0 0 800 280">
    <path d="M90 33V215H370M476 33V215H760" fill="none" stroke="#333" stroke-width="2"/>
    <g fill="#222"><text x="10" y="33">(a)</text><text x="400" y="33">(b)</text>
    <text x="167" y="255">Strain (%)</text>
    <text transform="translate(40 170)rotate(-90)">Stress (MPa)</text>
    <text transform="translate(416 202)rotate(-90)">Recovery (%)</text>
    <text x="153" y="47" fill="#156654">60 °C</text><text x="261" y="154" fill="#b35023">25 °C</text>
    <text x="453" y="221">0</text><text x="433" y="39">100</text>
    <text x="530" y="246">25 °C</text><text x="662" y="246">60 °C</text></g>
    <path d="M90 215 Q115 135 158 126 T340 51" fill="none" stroke="#156654" stroke-width="4"/>
    <path d="M90 215 Q119 164 145 160 T244 123" fill="none" stroke="#b35023" stroke-width="4"/>
    <path d="M476 33H760M476 124H760" stroke="#aaa" stroke-dasharray="4 6"/>
    <rect x="513" y="131.28" width="85" height="83.72" fill="#ce8058"/>
    <rect x="646" y="65.76" width="85" height="149.24" fill="#267567"/>
    <text x="536" y="121">46%</text><text x="669" y="55">82%</text></svg>
    <p>图 2. 不同温度下的强度恢复。（a）拉伸曲线。（b）强度恢复率。</p>
    <small>合成示例，仅用于软件测试。</small>""")
    sheet.pdf(path=path, width="905px", height="545px", print_background=True)
    sheet.close()


def main():
    lab = Lab()
    app = lab.computer("imrad")
    path = lab.root / "storage" / "INDEX000" / "synthetic.pdf"
    app.config["ZOTERO_TEST"] = lambda url: (
        path.as_uri() if url == "items/INDEX000/file/view/url" else zotero(url)
    )
    server = make_server("127.0.0.1", 0, app, threaded=True, request_handler=Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    errors = []
    try:
        with (
            patch.dict(os.environ, REVIEWGIT_DSH_BRIDGE_KEY="isolatedtestonly" * 2),
            patch("reading._analysis", side_effect=analysis),
            sync_playwright() as engine,
        ):
            browser = engine.chromium.launch(executable_path=os.environ.get("REVIEWGIT_CHROMIUM"))
            fixture_pdf(browser, path)
            page = browser.new_page(viewport=DESKTOP, locale="zh-CN", timezone_id="Asia/Shanghai")
            page.set_default_timeout(7000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            idle(page)
            try:
                journey(page)
                inspect_language(page)
            finally:
                if errors:
                    print(errors)
            assert not errors
            browser.close()
            print("Zotero → reading modes → plan → writing → approval → terminology and logic passed.")
    finally:
        server.shutdown()
        server.server_close()
        lab.close()


if __name__ == "__main__":
    main()
