"""Original synthetic data and source documents for the public evidence demo."""

from hashlib import sha256


# One local source of truth for the visible PDF, candidate excerpts and their anchors.
REPORTS = (
    {
        "id": "strength", "title": "合成报告 A · 拉伸强度", "heading": "A / Tensile strength",
        "claim": "合成试验 A 中，处理组的拉伸强度为 8.4 MPa，对照组为 6.0 MPa，测试温度为 23 °C。",
        "lines": ("Table 1. Tensile strength", "Treated group: 8.4 MPa", "Control group: 6.0 MPa",
                  "Test temperature: 23 C", "Cure duration: 24 h"),
        "checks": (("number", "数值", "8.4 和 6.0 MPa", ("8.4 MPa", "6.0 MPa")),
                   ("groups", "比较组", "处理组和对照组", ("Treated group", "Control group")),
                   ("condition", "实验条件", "23 °C", ("23 C",))),
    },
    {
        "id": "retention", "title": "合成报告 B · 强度保持率", "heading": "B / Strength retention",
        "claim": "合成试验 B 中，改性组的强度保持率为 88%，空白组为 75%，老化时间为 48 小时。",
        "lines": ("Table 1. Strength retention", "Modified group: 88%", "Blank group: 75%",
                  "Aging duration: 48 h", "Aging temperature: 50 C"),
        "checks": (("number", "数值", "88% 和 75%", ("88%", "75%")),
                   ("groups", "比较组", "改性组和空白组", ("Modified group", "Blank group")),
                   ("condition", "实验条件", "老化 48 小时", ("48 h",))),
    },
    {
        "id": "transition", "title": "合成报告 C · 转变温度", "heading": "C / Transition temperature",
        "claim": "合成试验 C 中，试样组的转变温度为 34 °C，参考组为 29 °C，升温速率为 5 °C/min。",
        "lines": ("Table 1. Transition temperature", "Specimen group: 34 C", "Reference group: 29 C",
                  "Heating rate: 5 C/min", "Instrument: synthetic thermal analyzer"),
        "checks": (("number", "数值", "34 和 29 °C", ("34 C", "29 C")),
                   ("groups", "比较组", "试样组和参考组", ("Specimen group", "Reference group")),
                   ("condition", "实验条件", "升温速率 5 °C/min", ("5 C/min",))),
    },
)

PAGE_WIDTH, PAGE_HEIGHT = 612, 792
TABLE_X, TABLE_Y, TABLE_STEP = 56, 632, 28


def _pdf_text(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _page_stream(lines):
    return "\n".join(
        f"BT /F1 {size} Tf {x} {y} Td ({_pdf_text(line)}) Tj ET"
        for x, y, size, line in lines
    ).encode("ascii")


def _document(report):
    cover = _page_stream((
        (56, 700, 24, "ReviewGit synthetic report"),
        (56, 650, 18, report["heading"]),
        (56, 610, 11, "All measurements were invented for a software demonstration."),
        (56, 584, 11, "The source table is on page 2."),
    ))
    table = _page_stream((
        (56, 705, 18, report["heading"]),
        *((TABLE_X, TABLE_Y - TABLE_STEP * index, 12, line)
          for index, line in enumerate(report["lines"])),
    ))
    page = f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] " \
           "/Resources << /Font << /F1 3 0 R >> >> /Contents {} 0 R >>"
    stream = b"<< /Length %d >>\nstream\n%s\nendstream"
    objects = (b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [4 0 R 6 0 R] /Count 2 >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
               page.format(5).encode("ascii"), stream % (len(cover), cover),
               page.format(7).encode("ascii"), stream % (len(table), table))
    result = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, obj in enumerate(objects, 1):
        offsets.append(len(result))
        result.extend(b"%d 0 obj\n%s\nendobj\n" % (index, obj))
    xref = len(result)
    result.extend(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for offset in offsets:
        result.extend(b"%010d 00000 n \n" % offset)
    result.extend(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
                  % (len(objects) + 1, xref))
    return bytes(result)


def _rect(line, index):
    y = PAGE_HEIGHT - TABLE_Y + TABLE_STEP * index
    return (TABLE_X / PAGE_WIDTH, (y - 11) / PAGE_HEIGHT,
            (TABLE_X + len(line) * 7.2) / PAGE_WIDTH, (y + 4) / PAGE_HEIGHT)


def _candidates(report):
    selections = (("results", (1, 2)), ("conditions", (2, 3)), ("method", (3, 4)))
    for name, indexes in selections:
        lines = [report["lines"][index] for index in indexes]
        yield {
            "id": f'{report["id"]}-{name}', "paper": report["id"], "claim": report["id"],
            "page": 2, "quote": "\n".join(lines), "source": "本地提取候选",
            "context": "合成报告 · 结果表",
            "table": {"number": 1, "words": indexes},
            "rects": [_rect(line, index) for line, index in zip(lines, indexes)],
        }


PDFS = {report["id"]: _document(report) for report in REPORTS}
PAPERS = [
    {"id": report["id"], "title": report["title"], "file": f'{report["id"]}.pdf',
     "sha256": sha256(PDFS[report["id"]]).hexdigest()}
    for report in REPORTS
]
CLAIMS = [{"id": report["id"], "title": report["title"].split(" · ")[-1], "text": report["claim"]}
          for report in REPORTS]
CANDIDATES = {report["id"]: tuple(_candidates(report)) for report in REPORTS}
