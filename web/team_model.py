"""Replay the versioned team journal. Only allow-listed, portable content crosses devices."""

import re

from outline import document_heads, local_sections, ordered, paragraph

from collaboration import (
    ApiError,
    _hash,
    _text,
    _integer,
    _write,
    _check_live_projection,
    check_proofs,
    editorial,
)


def require(condition, message, status=409):
    if not condition:
        raise ApiError(status, message)


def string(data, key, limit=300):
    value = _text(data, key)
    require(len(value) <= limit, f"{key} 超出长度上限", 400)
    return value


def number(data, key="id"):
    result = _integer(data.get(key), key, 1)
    require(result < 2**53, "无效编号", 400)
    return result


def short_sha(data):
    return _hash(data)[:16]


def share_preview(db):
    """Initial publication is explicit. Never include full_text, templates, drafts or audit."""
    with _write(db):
        _, snapshot, _ = _check_live_projection(db)
        check_proofs(snapshot, snapshot)
        title = db.execute("SELECT title FROM workspace_info WHERE id=1").fetchone()[0]
        sections = [
            {k: row[k] for k in ("id", "title", "parent_id", "plan") if row.get(k) is not None}
            for row in local_sections(db)
        ]
        cards = []
        for row in db.execute(
            "SELECT c.id,c.excerpt,c.claim,c.field,p.title,p.doi "
            "FROM cards c JOIN papers p ON p.id=c.paper_id WHERE c.status='verified' "
            "AND EXISTS(SELECT 1 FROM card_sections WHERE card_id=c.id) ORDER BY c.id"
        ):
            links = [
                r[0]
                for r in db.execute(
                    "SELECT section_id FROM card_sections WHERE card_id=? ORDER BY section_id",
                    (row["id"],),
                )
            ]
            cards.append(dict(row, section_ids=links))
        blocks = []
        for key, unit in snapshot.items():
            if key.startswith("block:"):
                content = unit["content"]
                if content.get("text", "").strip():
                    require(
                        content.get("proofs")
                        or (
                            content.get("proofs") == {}
                            and editorial(
                                snapshot["structure:%d" % content["section_id"]]["content"]
                            )
                        ),
                        "本机已有未核对出处的正文，请先补齐或从空白团队开始。",
                    )
                    blocks.append(
                        {
                            "id": int(key[6:]),
                            "section_id": content["section_id"],
                            "text": content["text"],
                            "ord": content.get("ord", 0),
                        }
                    )
    return {"title": title or "未命名综述", "sections": sections, "cards": cards, "blocks": blocks}


def evidence(data, sections):
    links = data.get("section_ids")
    require(
        isinstance(links, list) and links and all(type(n) is int and n in sections for n in links),
        "请先选择有效章节",
        400,
    )
    card = {
        "id": number(data),
        "title": string(data, "title", 2000),
        "excerpt": string(data, "excerpt", 8000),
        "claim": string(data, "claim", 8000),
        "doi": str(data.get("doi") or "")[:300],
        "field": str(data.get("field") or "原句")[:120],
        "section_ids": sorted(set(links)),
    }
    card["revision"] = _hash(card)
    return card


def cited(text, sid, cards, own_words=False):
    ids = re.findall(r"\[证据 #([1-9]\d{0,15})\]", text)
    require(
        (ids or own_words)
        and len(ids) == text.count("[证据 #")
        and re.sub(r"\[证据 #\d+\]", "", text).strip(),
        "送审需要正文和有效的证据编号",
        400,
    )
    result = {}
    for cid in ids:
        c = cards.get(int(cid))
        require(c and sid in c["section_ids"], "出处未公开给本章，请先共享原句")
        result[cid] = c["revision"]
    return result


def block(data, cards, sections, order=0):
    sid = number(data, "section_id")
    require(sid in sections, "段落归属不一致")
    text = string(data, "text", 100000)
    content = {
        "section_id": sid,
        "text": text,
        "ord": order,
        "proofs": cited(text, sid, cards, editorial(sections[sid])),
    }
    return {"hash": _hash(content), "content": content}


def signature(mr, current):
    return _hash([mr["source"], mr["proposal"]["hash"], current.get("hash"), mr["status"]])


class Team:
    """A project's numeric IDs are allocated in one remote sequence, never per device."""

    def __init__(self, root):
        require(root["version"] == 1, "请升级 ReviewGit 后再打开此团队")
        self.id = string(root, "project_id")
        require(re.fullmatch(r"team-[a-f0-9]{32}", self.id), "项目标识无效")
        self.title = string(root, "title")
        require(
            all(isinstance(root[k], list) for k in ("sections", "cards", "blocks")),
            "团队记录格式错误",
        )
        self.sections = {}
        self.cards = {}
        self.blocks = {}
        self.reviews = {}
        self.members = {}
        self.head = 1
        self.tags = []
        self.activity = []
        self.timeline = []
        self.receipts = {}
        for data in root["sections"]:
            sid = number(data)
            require(sid not in self.sections, "目录编号重复")
            self.sections[sid] = {"id": sid, "title": string(data, "title")}
            if data.get("parent_id") is not None:
                self.sections[sid]["parent_id"] = number(data, "parent_id")
        ordered(list(self.sections.values()))
        for data in root["cards"]:
            card = evidence(data, self.sections)
            require(card["id"] not in self.cards, "共享证据编号重复")
            self.cards[card["id"]] = card
        for data in root["sections"]:
            if "plan" in data:
                plan = data["plan"]
                self._plan(data["id"], plan, string(plan, "author", 180), plan.get("at"))
        for data in root["blocks"]:
            key = "block:%d" % number(data)
            require(key not in self.blocks and type(data["ord"]) is int, "正文块无效")
            self.blocks[key] = dict(block(data, self.cards, self.sections, data["ord"]), key=key)

    def _plan(self, sid, content, author, at):
        require(self.sections[sid].get("parent_id"), "段落需要上级标题")
        plan = paragraph(content, author, at, self.cards)
        if not editorial({"plan": plan}):
            require(
                not any(
                    b["content"]["section_id"] == sid and not b["content"]["proofs"]
                    for b in self.blocks.values()
                ),
                "请先补齐正文引用，再改变段落用途",
            )
        self.sections[sid]["plan"] = plan
        # Additional destinations, like local mounts, do not alter the quoted text
        # or invalidate previously reviewed citations in other sections.
        for case in plan["cases"]:
            links = self.cards[case["source"]]["section_ids"]
            if sid not in links:
                links.append(sid)

    def _submit(self, event, seq):
        d = event["data"]
        sid = number(d, "section_id")
        require(
            sid in self.sections and d["section_title"] == self.sections[sid]["title"],
            "团队目录有变化，请更新",
        )
        mr_id = d.get("mr_id")
        key = d.get("block_key")
        if key is None:
            require(
                mr_id is None
                and not any(b["content"]["section_id"] == sid for b in self.blocks.values()),
                "本章已有新稿，请同步后对照，个人草稿仍保留",
            )
            key = "block:%d" % (10**12 + sid)
        require(
            isinstance(key, str) and re.fullmatch(r"block:[1-9]\d{0,15}", key), "段落标识无效", 400
        )
        current = self.blocks.get(key, {})
        base_hash = current.get("hash")
        if mr_id is None:
            require(d.get("block_key") is None or current, "正文已变化，请同步")
            require(
                "old_hash" in d and base_hash == d["old_hash"], "正文有变化，请同步后对照两份稿件"
            )
            mr_id = len(self.reviews) + 1
            mr = {
                "id": mr_id,
                "author": event["author"],
                "account": event["account"],
                "block_key": key,
                "title": "修订 · " + self.sections[sid]["title"],
                "reviews": [],
                "merged_commit_id": None,
            }
            self.reviews[mr_id] = mr
        else:
            mr = self.reviews.get(number(d, "mr_id"))
            require(
                mr
                and mr["status"] != "merged"
                and mr["account"] == event["account"]
                and mr["block_key"] == key
                and mr["proposal"]["content"]["section_id"] == sid,
                "请由原作者重新打开未合入的审稿单",
            )
            require(mr["proposal"]["hash"] == d.get("old_hash"), "送审稿已更新，请先查看最新稿")
            require(
                base_hash == mr["base_hash"]
                or (base_hash and d.get("resolved_against") == base_hash),
                "另一份同段修改已合入，请先对照团队稿并确认处理冲突",
            )
        require(not current or current["content"]["section_id"] == sid, "段落归属不一致")
        proposal = block(d, self.cards, self.sections, current.get("content", {}).get("ord", 0))
        require(proposal["content"]["proofs"] == d.get("proofs"), "请重新核对引用版本")
        require(
            proposal["hash"] != base_hash
            and (mr.get("proposal") != proposal or mr.get("base_hash") != base_hash),
            "稿件没有变化，请先修改",
        )
        self._record(event, mr, mr.get("proposal", current), proposal, seq)
        mr.update(
            source=seq,
            proposal=proposal,
            base_hash=base_hash,
            status="open",
            revision=mr.get("revision", 0) + 1,
        )
        return {"mr_id": mr_id, "commit_id": seq}

    def _record(self, event, mr, previous, proposal, source):
        # Rebuild the reading view from accepted events only. No extra copies in Git.
        item = {
            "action": event["action"],
            "actor": event["author"],
            "at": event.get("at"),
            "author": mr["author"],
            "mr_id": mr["id"],
            "source": source,
            "key": mr["block_key"],
            "section_id": proposal["content"]["section_id"],
            "verdict": event["data"].get("verdict"),
            "reason": event["data"].get("reason", ""),
        }
        if event["action"] in ("submit", "merge"):
            item.update(
                old_hash=previous.get("hash"),
                before=previous.get("content", {}).get("text", ""),
                text=proposal["content"]["text"],
            )
        if event["action"] == "merge":
            item["version"] = self.head
        self.timeline.append(item)

    def _decision(self, event, seq):
        d = event["data"]
        mr = self.reviews.get(number(d, "mr_id"))
        require(mr and mr["status"] != "merged", "审稿单已处理，请同步")
        current = self.blocks.get(mr["block_key"], {})
        require(d["signature"] == signature(mr, current), "你看到的版本已变化，请重新核对")
        if event["action"] == "comment":
            string(d, "reason", 3000)
            return {"mr_id": mr["id"]}
        require(mr["base_hash"] == current.get("hash"), "同段冲突，作者需先合并两份文字再送审")
        if event["action"] == "merge":
            require(mr["status"] == "approved", "当前稿件尚未通过他人审核")
            proposed = mr["proposal"]["content"]
            require(
                proposed["proofs"] or editorial(self.sections[proposed["section_id"]]),
                "段落用途已变化，请核对引用后重新送审",
            )
            self.head += 1
            self.blocks[mr["block_key"]] = dict(mr["proposal"], key=mr["block_key"])
            mr.update(status="merged", merged_commit_id=self.head)
            return {"merge_commit_id": self.head, "mr_id": mr["id"]}
        require(
            event["account"] != mr["account"] and event["author"] != mr["author"],
            "作者不能审核自己的稿件",
            403,
        )
        require(mr["status"] == "open", "本轮已有决定，请先同步")
        verdict = d.get("verdict")
        require(verdict in ("approve", "request_changes"), "审核决定无效", 400)
        reason = (
            string(d, "reason", 3000) if verdict == "request_changes" or d.get("reason") else ""
        )
        require(
            verdict != "approve" or d.get("checks") == ["value", "group", "conditions"],
            "请逐项核对数值、组别和条件",
            400,
        )
        mr["reviews"].append(
            {
                "reviewer": event["author"],
                "revision": mr["revision"],
                "source_commit_id": mr["source"],
                "verdict": verdict,
                "comments": [{"body": reason}] if reason else [],
            }
        )
        mr["status"] = "approved" if verdict == "approve" else "needs_changes"
        return {"mr_id": mr["id"], "decision": seq}

    def apply(self, event):
        rid = string(event, "request_id")
        require(
            re.fullmatch("[a-f0-9]{32}", rid) and event["project_id"] == self.id,
            "请求标识或所属项目不正确",
            400,
        )
        # A transport retry can receive a new server timestamp.
        fingerprint = _hash({k: v for k, v in event.items() if k != "at"})
        if rid in self.receipts:
            previous, result = self.receipts[rid]
            require(previous == fingerprint, "这个请求编号已经用于其他内容")
            return dict(result, replay=True)
        seq = len(self.receipts) + 1
        author = string(event, "author", 80)
        account = string(event, "account", 80)
        action = event["action"]
        d = event["data"]
        if action == "join":
            require(author not in self.members, "署名已被其他成员使用，请改用不同署名")
            require(account not in self.members.values(), "此账号已加入，请使用原来的署名")
            self.members[author] = account
        require(self.members.get(author) == account, "请先使用本人仓库账号加入团队", 403)
        if action == "join":
            result = {"joined": True}
        elif action == "submit":
            result = self._submit(event, seq)
        elif action in ("review", "merge", "comment"):
            mr = self.reviews.get(number(d, "mr_id"))
            previous = self.blocks.get(mr["block_key"], {}) if mr else {}
            result = self._decision(event, seq)
            self._record(event, mr, previous, mr["proposal"], mr["source"])
        elif action == "section":
            sid = max(self.sections, default=0) + 1
            parent = d.get("parent_id")
            if parent is not None:
                parent = number(d, "parent_id")
                require(
                    parent in self.sections and "plan" not in self.sections[parent],
                    "请重新选择上级标题",
                )
            self.sections[sid] = {"id": sid, "title": string(d, "title")}
            if parent is not None:
                self.sections[sid]["parent_id"] = parent
            if d.get("plan") is not None:
                self._plan(sid, d["plan"], author, event.get("at"))
            ordered(list(self.sections.values()))
            result = {"id": sid}
        elif action == "plan":
            sid = number(d, "id")
            node = self.sections.get(sid)
            require(
                node
                and node.get("plan")
                and node["plan"] == d.get("previous")
                and node["title"] == d.get("old_title"),
                "段落计划已更新，请重新打开",
            )
            self._plan(sid, d["plan"], author, event.get("at"))
            node["title"] = string(d, "title")
            result = {"id": sid}
        elif action == "evidence":
            cid = max(self.cards, default=0) + 1
            self.cards[cid] = evidence(dict(d, id=cid), self.sections)
            result = {"id": cid}
        elif action == "tag":
            name = string(d, "name", 120)
            require(d.get("commit_id") == self.head, "稿件已更新，请先核对")
            require(all(t["name"] != name for t in self.tags), "版本名称已使用")
            self.tags.append({"name": name, "commit_id": self.head})
            result = {"id": seq}
        else:
            raise ApiError(400, "不支持的团队操作")
        self.receipts[rid] = (fingerprint, result)
        self.activity.append(
            {
                "seq": seq,
                "actor": author,
                "action": action,
                "verdict": d.get("verdict"),
                "mr_id": result.get("mr_id"),
                "version": result.get("merge_commit_id"),
            }
        )
        return result

    def review(self, mr):
        current = self.blocks.get(mr["block_key"], {})
        proposal = mr["proposal"]
        return dict(
            mr,
            review_status={
                "approvals": int(mr["status"] in ("approved", "merged")),
                "required_approvals": 1,
            },
            preview={
                "signature": signature(mr, current),
                "source_commit_id": mr["source"],
                "stale": False,
                "conflict_count": int(current.get("hash") != mr["base_hash"]),
                "changes": [
                    {
                        "unit_key": mr["block_key"],
                        "ours_hash": current.get("hash"),
                        "ours_content": current.get("content"),
                        "theirs_content": proposal["content"],
                        "theirs_hash": proposal["hash"],
                    }
                ],
            },
        )

    def workspace(self):
        blocks = sorted(
            self.blocks.values(), key=lambda b: (b["content"]["ord"], int(b["key"][6:]))
        )
        reviews = [self.review(m) for m in reversed(list(self.reviews.values()))]
        return {
            "project_id": self.id,
            "title": self.title,
            "head": self.head,
            "sections": ordered(list(self.sections.values())),
            "blocks": blocks,
            "reviews": reviews,
            "timeline": self.timeline,
        }

    def view(self):
        papers = [
            {"id": c["id"], "title": c["title"], "doi": c["doi"], "abstract": c["excerpt"]}
            for c in self.cards.values()
        ]
        cards = [
            dict(c, paper_id=c["id"], paper_title=c["title"], status="verified")
            for c in self.cards.values()
        ]
        return {
            "project": self.workspace(),
            "papers": papers,
            "cards": cards,
            "tags": self.tags,
            "activity": self.activity[-12:][::-1],
            "sequence": len(self.receipts),
        }

    def article(self):
        lines = [f"# {self.title} · 团队稿 v{self.head}", ""]
        used = set()
        version_blocks = self.workspace()["blocks"]
        present = {b["content"]["section_id"] for b in version_blocks}
        for sid, heading in document_heads(list(self.sections.values()), present):
            rows = [b["content"] for b in version_blocks if b["content"]["section_id"] == sid]
            if heading:
                lines.extend([heading, ""])
            for content in rows:
                lines.extend([content["text"], ""])
                used.update(content["proofs"])
        require(present, "此版本没有可导出的正文")
        if used:
            lines.extend(["## 引用原文", ""])
        for cid in sorted(used, key=int):
            c = self.cards[int(cid)]
            lines.append(f"- [证据 #{cid}] {c['title']}　{c['doi']}　{c['excerpt']}")
        return "\n".join(lines) + "\n"


def replay(journal, version=None):
    try:
        team = Team(journal["start"])
        for event in journal["events"]:
            if version is not None and team.head == version:
                break
            result = team.apply(event)
            require(not result.get("replay"), "远端出现重复记录，已停止同步")
        if version is not None:
            require(version == team.head, "未缓存该团队版本", 404)
        return team
    except (KeyError, ValueError, AttributeError, TypeError, IndexError, OverflowError) as exc:
        raise ApiError(409, "团队文件不完整或格式不兼容，已保留旧副本") from exc
