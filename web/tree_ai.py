"""Relay one explicitly selected passage and its branch-local context to DSH."""

import http.client
import json
import os


_MAX_RESPONSE = 64 * 1024
_STATUS_ERRORS = {
    400: "请检查选中的文字、要求和对话记录。",
    403: "请确认 DSH 插件已更新，且两端使用相同的连接密钥。",
    413: "请求过长，请缩短选区或减少引用。",
    502: "DSH 未完成回答，请检查模型配置后重试。",
    504: "DSH 回答超时，请稍后重试。",
}


def _key():
    token = os.getenv("REVIEWGIT_DSH_BRIDGE_KEY", "")
    return token if len(token) >= 24 and token.isascii() and token.isalnum() else ""


def configured():
    """Only report whether the local credential exists. Never probe the model."""
    return bool(_key())


def _valid_text(value, limit):
    return isinstance(value, str) and len(value) <= limit and bool(value.strip())


def _encode(payload):
    allowed = {"mode", "text", "instruction", "context", "history"}
    if not isinstance(payload, dict) or payload.keys() - allowed:
        raise ValueError("仅可发送选区、写作要求、选用的资料和本次对话。")
    if payload.get("mode") not in ("chat", "rewrite"):
        raise ValueError("请选择按模板写或与 AI 讨论。")
    if not _valid_text(payload.get("text"), 6000):
        raise ValueError("请选择 1 至 6000 字的正文。")
    if not _valid_text(payload.get("instruction"), 1600):
        raise ValueError("请输入 1 至 1600 字的写作要求。")
    context = payload.get("context", "")
    if not isinstance(context, str) or len(context) > 6000:
        raise ValueError("选用的资料须为不超过 6000 字的文字。")
    history = payload.get("history", [])
    if not isinstance(history, list) or len(history) > 12:
        raise ValueError("一次最多可发送 12 条对话记录。")
    if payload["mode"] == "rewrite" and history:
        raise ValueError("按模板写时不能附带对话记录。")
    for entry in history:
        if not (isinstance(entry, dict) and entry.keys() == {"role", "text"}
                and entry["role"] in ("user", "assistant") and _valid_text(entry["text"], 4000)):
            raise ValueError("对话记录须为用户或助手的消息，每条最多 4000 字。")
    if sum(len(entry["text"]) for entry in history) > 16000:
        raise ValueError("对话记录超过 16000 字，请减少发送的消息。")
    try:
        return json.dumps(payload, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("文本包含无法编码的字符，请重新选取。") from None


def ask(payload):
    """Never forward browser headers, follow redirects, or expose provider errors."""
    token = _key()
    if not token:
        raise ValueError("未配置 DSH 连接密钥，仍可手动修改。")
    body = _encode(payload)
    conn = http.client.HTTPConnection("127.0.0.1", 23121, timeout=55)
    try:
        conn.request("POST", "/write", body, {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + token,
        })
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(_STATUS_ERRORS.get(response.status, "请检查本机 DSH 写作插件。"))
        raw = response.read(_MAX_RESPONSE + 1)
    except TimeoutError:
        raise ValueError(_STATUS_ERRORS[504]) from None
    except (OSError, http.client.HTTPException):
        raise ValueError("无法连接本机 DSH 写作插件，仍可手动修改。") from None
    finally:
        conn.close()
    invalid = "DSH 回答为空、过长或格式异常，请重试。"
    if len(raw) > _MAX_RESPONSE:
        raise ValueError(invalid)
    try:
        data = json.loads(raw.decode("utf-8"))
        reply = data.get("reply") if isinstance(data, dict) else None
        if not _valid_text(reply, 4000):
            raise ValueError(invalid)
        reply.encode("utf-8")
    except (ValueError, RecursionError):
        raise ValueError(invalid) from None
    return {"reply": reply.strip()}
