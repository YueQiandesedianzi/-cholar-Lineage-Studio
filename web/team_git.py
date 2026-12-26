"""One branch per private team repository. No working tree, shell, or stored Git credentials."""

import json
import re
import time
from urllib.parse import urlsplit

from dulwich.client import HttpGitClient, HTTPUnauthorized
from dulwich.config import ConfigFile
from dulwich.errors import NotGitRepository
from dulwich.objects import Blob, Commit, Tree
from dulwich.repo import MemoryRepo
from urllib3 import PoolManager

from collaboration import ApiError, _canon, _hash
from team_model import require, replay

REF = b"refs/heads/reviewgit-team-v1"
FILE = b"reviewgit.json"
LIMIT = 4 * 1024 * 1024


def normalize(address):
    match = re.fullmatch(r"https://(codeup\.aliyun\.com|gitee\.com)/([A-Za-z0-9_./-]+)/?", address)
    require(match, "请粘贴云效 Codeup 或 Gitee 的 HTTPS 克隆地址，地址里不要含账号或密码", 400)
    host, path = match.groups()
    path = path.removesuffix("/").removesuffix(".git")
    parts = path.split("/")
    require(
        2 <= len(parts) <= 12
        and (host != "gitee.com" or len(parts) == 2)
        and all(p and p not in (".", "..") and not p.endswith(".git") for p in parts),
        "请检查项目路径，复制完整的 HTTPS 地址",
        400,
    )
    return f"https://{host}/{path}.git"


def http_client(origin, login, secret):
    return HttpGitClient(
        origin,
        username=login,
        password=secret,
        timeout=18,
        pool_manager=PoolManager(cert_reqs="CERT_REQUIRED", retries=False),
        config=ConfigFile(),
        dumb=False,
    )


def extends(parent, journal):
    if parent is None:
        return
    length = len(parent["events"])
    require(
        _hash(parent["start"]) == _hash(journal["start"])
        and _hash(parent["events"]) == _hash(journal["events"][:length]),
        "团队历史出现回退或分叉。已保留本机副本，请联系项目负责人核对仓库。",
    )


class Moved(Exception):
    """Concurrent publisher changed the ref. Read it again before retrying."""


class Branch:
    def __init__(self, client, path):
        self.client = client
        self.path = path
        self.repo = MemoryRepo()
        self.old = None

    def read(self):
        def wants(refs, depth=None):  # pylint: disable=unused-argument
            return [refs[REF]] if refs.get(REF) else []

        fetched = self.client.fetch(
            self.path,
            self.repo,
            determine_wants=wants,
            ref_prefix=[REF],
            depth=1,
            protocol_version=0,
        )
        self.old = fetched.refs.get(REF)
        if not self.old:
            return None
        try:
            commit = self.repo[self.old]
            tree = self.repo[commit.tree]
            require(
                list(tree) == [FILE] and tree[FILE][0] == 0o100644,
                "团队分支包含不兼容的文件，已停止同步",
            )
            data = self.repo[tree[FILE][1]].data
            require(len(data) <= LIMIT, "团队记录过大，请联系项目负责人归档")
            journal = json.loads(data.decode("utf-8"))
            require(
                set(journal) == {"start", "events"} and isinstance(journal["events"], list),
                "无法识别的团队数据",
            )
            return journal
        except (KeyError, ValueError, TypeError, AttributeError, RecursionError) as exc:
            raise ApiError(409, "团队文件损坏或版本不兼容，本机数据未替换") from exc

    def publish(self, journal):
        raw = _canon(journal).encode("utf-8")
        require(len(raw) <= LIMIT, "团队记录达到 4 MiB 上限，已停止发送，请先归档")
        blob = Blob.from_string(raw)
        tree = Tree()
        tree.add(FILE, 0o100644, blob.id)
        commit = Commit()
        commit.tree = tree.id
        commit.parents = [self.old] if self.old else []
        commit.author = commit.committer = b"ReviewGit <team@reviewgit.local>"
        commit.author_time = commit.commit_time = int(time.time())
        commit.author_timezone = commit.commit_timezone = 0
        commit.message = b"ReviewGit team update\n"
        for obj in (blob, tree, commit):
            self.repo.object_store.add_object(obj)

        def update(refs):
            if refs.get(REF) != self.old:
                raise Moved()
            return {REF: commit.id}

        result = self.client.send_pack(self.path, update, self.repo.generate_pack_data)
        if any((result.ref_status or {}).values()):
            raise Moved()


def exchange(client, path, cache=None, initial=None, event=None, registration=None):
    """Retry the user's intent, never a stale tree. Verify even a successful send by reading it."""
    for attempt in range(4):
        remote = Branch(client, path)
        journal = remote.read()
        if journal is None:
            require(
                initial is not None and cache is None,
                "没有找到团队项目。请核实地址，或请负责人先创建。",
            )
            journal = {"start": initial, "events": []}
        elif initial is not None:
            require(
                _hash(initial) == _hash(journal["start"]),
                "这个仓库已有团队项目，请选择「加入团队」",
            )
        extends(cache, journal)
        team = replay(journal)
        result = {}
        if registration:
            # Reserve the byline before caching a connection, even for a team with no drafts.
            event = dict(registration, action="join", project_id=team.id, data={})
            if team.members.get(event["author"]) == event["account"]:
                return journal, team, result
        if event:
            try:
                result = team.apply(event)
            except (KeyError, TypeError, AttributeError, ValueError, OverflowError) as exc:
                raise ApiError(400, "请求内容不完整，请更新工作台后重试") from exc
            if not result.get("replay"):
                journal["events"].append(event)
            else:
                if attempt:
                    result.pop("replay")
                return journal, team, result
        elif remote.old:
            return journal, team, result
        if attempt == 3:
            break
        try:
            remote.publish(journal)
        except Moved:
            continue
        cache = journal
    raise ApiError(409, "暂未确认写入，请先同步后重试。请检查写入权限和并发修改。")


def transfer(address, login, secret, factory=None, **options):
    parts = urlsplit(normalize(address))
    try:
        client = (factory or http_client)("https://" + parts.netloc, login, secret)
        return exchange(client, parts.path, **options)
    except ApiError:
        raise
    except (HTTPUnauthorized, NotGitRepository) as exc:
        raise ApiError(403, "连接被拒绝。请检查仓库地址、HTTPS 账号、凭据与成员权限。") from exc
    except Exception as exc:  # pylint: disable=broad-exception-caught
        # Never surface transport diagnostics that may contain credentials or remote HTML.
        raise ApiError(
            503, "未能确认同步。请检查网络和访问权限后重试，草稿与本机副本仍保留。"
        ) from exc
