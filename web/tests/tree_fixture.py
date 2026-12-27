"""Synthetic browser fixture. Use with a fresh temporary app, never a user's database."""


def seed(client):
    """Create a shared, cited baseline and two pending alternatives via production APIs."""
    def call(path, method="POST", **data):
        response = client.open(path, method=method, json=data if data else None)
        if response.status_code not in (200, 201):
            raise AssertionError((path, response.status_code, response.get_data(as_text=True)[:300]))
        return response.get_json()

    ws = call("/api/workspace", "GET")
    if ws["title"] or ws["blocks"] or ws["reviews"] or call("/api/papers", "GET"):
        raise ValueError("请使用空白的临时测试项目。")
    project = ws["project_id"]
    call("/api/workspace", "PUT", project_id=project, old_title="",
         title="可修复聚合物的性能评价 · 示例")
    headings = {s["title"]: s["id"] for s in ws["sections"]}
    title = "修复次数与强度恢复"
    sid = call("/api/sections", parent_id=headings["结果"], title=title)["id"]
    headings[title] = sid
    papers = [
        ("动态网络的强度恢复与修复条件", "甲组薄膜在 60 ℃ 下修复 2 h 后，首次拉伸强度恢复率为 82%。"),
        ("多次修复后薄膜的力学响应", "乙组薄膜每次在 60 ℃ 下修复 2 h，第三次修复后拉伸强度恢复率为 58%。"),
    ]
    for number, (paper, quote) in enumerate(papers, 1):
        pid = call("/api/papers", title=paper + " · 示例", abstract="结果\n" + quote)["id"]
        approved = call(f"/api/reading/{pid}", slot="R", actor="陈然", revision=0,
                        action="approve", checked=True, quote=quote, claim=quote)
        assert approved["card_id"] == number
        for section in (headings["引言"], headings["方法"], sid):
            call(f"/api/cards/{number}/assign", section_id=section, actor="陈然")
    proofs = {str(c["id"]): c["revision"] for c in call("/api/cards?status=verified", "GET")}
    assert set(proofs) == {"1", "2"}

    def submit(heading, text, author, block=None):
        return call("/api/writing/submit", request_id=f"tree-{heading}-{author}",
                    author=author, project_id=project, section_id=headings[heading],
                    section_title=heading, text=text, proofs=proofs,
                    block_key=block["key"] if block else None, old_hash=block["hash"] if block else None)

    def merge(heading, text):
        result = submit(heading, text, "陈然")
        url = f"/api/merge-requests/{result['mr_id']}"
        signature = call(url, "GET")["preview"]["signature"]
        call(url + "/reviews", reviewer="沈航", verdict="approve", signature=signature)
        call(url + "/merge", actor="沈航", signature=signature)

    merge("引言", "本文选取两项薄膜研究，讨论修复次数如何影响对强度恢复率的解读[证据 #1][证据 #2]。")
    merge("方法", "从两项研究中分别记录修复温度、时长、循环次数和拉伸强度恢复率[证据 #1][证据 #2]。")
    # The deliberately unsupported ranking is the sentence to locate and revise.
    selected = "根据两组的测试结果，甲组薄膜的修复性能更好。"
    text = (
        "比较薄膜的修复性能时，需要同时说明测试温度、修复时长和循环次数。"
        "本文以修复后拉伸强度与初始拉伸强度的比值表示恢复率。\n\n"
        "甲组薄膜在 60 ℃ 下修复 2 h 后，首次拉伸强度恢复率为 82%[证据 #1]。"
        "相同温度和时长下，乙组薄膜第三次修复后的恢复率为 58%[证据 #2]。"
        f"{selected}\n\n"
        "首次修复和多次修复回答了不同的问题。前者反映材料受损后的首次恢复程度，"
        "后者还反映反复损伤及修复的影响。"
    )
    merge(title, text)
    ws = call("/api/workspace", "GET")
    block = next(b for b in ws["blocks"] if b["content"]["section_id"] == sid)
    variants = {
        "林晓": "根据两组的测试结果，尚不能判断哪种薄膜的修复性能更好。",
        "周宁": "两组分别报告首次和第三次修复的结果，无法据此比较两种薄膜的修复性能。",
    }
    mr_ids = [
        submit(title, text.replace(selected, alternative), author, block)["mr_id"]
        for author, alternative in variants.items()
    ]
    preview = call(f"/api/merge-requests/{mr_ids[0]}", "GET")["preview"]
    call("/api/writing/comment", project_id=project, mr_id=mr_ids[0], actor="沈航",
         signature=preview["signature"], reason="建议直接写明首次与第三次的区别，读者就不必回看前文。")
    return dict(project_id=project, section_id=sid, block_key=block["key"], old_hash=block["hash"],
                text=text, selected=selected, variants=variants, mr_ids=mr_ids, proofs=proofs)
