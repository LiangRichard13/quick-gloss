# -*- coding: utf-8 -*-
"""Anthropic Messages API 兼容协议客户端（流式 + 非流式回退）。

用于直接兼容 Anthropic 官方（https://api.anthropic.com）以及提供
Anthropic 兼容端点的网关（例如智谱 GLM：https://open.bigmodel.cn/api/anthropic）。
"""

import json

from .debug_log import dlog
from .errors import EmptyResponseError, ProviderAPIError
from .i18n import tr

def _endpoint_hint() -> str:
    return tr(
        "（请确认 Base URL 是 Anthropic 兼容地址，例如智谱为 https://open.bigmodel.cn/api/anthropic、"
        "Anthropic 官方为 https://api.anthropic.com，并检查模型名称）",
        " (Check that Base URL is an Anthropic-compatible endpoint — e.g. https://open.bigmodel.cn/api/anthropic "
        "for Zhipu, or https://api.anthropic.com for Anthropic — and verify the model name.)",
    )


def messages_url(base_url: str) -> str:
    """由用户填写的 Base URL 推导出 /v1/messages 完整地址。"""
    base = (base_url or "https://api.anthropic.com").strip().rstrip("/")
    if base.endswith("/messages"):
        return base
    if base.endswith("/v1"):
        return base + "/messages"
    return base + "/v1/messages"


def build_headers(api_key: str, base_url: str, stream: bool = False) -> dict:
    headers = {
        "Content-Type": "application/json",
        "anthropic-version": "2023-06-01",
        "x-api-key": api_key,
    }
    # Anthropic 官方只使用 x-api-key；智谱等兼容网关同时接受 Bearer，一并附带提高兼容性
    if "anthropic.com" not in (base_url or "").lower():
        headers["Authorization"] = "Bearer " + api_key
    if stream:
        headers["Accept"] = "text/event-stream"
    return headers


def _split_messages(messages: list):
    system_parts = []
    chat = []
    for m in messages or []:
        role = m.get("role")
        content = m.get("content", "")
        if role == "system":
            if content:
                system_parts.append(str(content))
        elif role in ("user", "assistant"):
            chat.append({"role": role, "content": content})
    return "\n\n".join(system_parts), chat


def _extract_text(data: dict) -> str:
    parts = []
    for block in data.get("content") or []:
        if not isinstance(block, dict):
            continue
        btype = block.get("type")
        if btype in (None, "text") and isinstance(block.get("text"), str):
            parts.append(block["text"])
    return "".join(parts)


def _has_thinking(data: dict) -> bool:
    for block in data.get("content") or []:
        if isinstance(block, dict) and block.get("type") in ("thinking", "redacted_thinking"):
            return True
    return False


def _error_message(body: str) -> str:
    try:
        data = json.loads(body) if body else {}
    except Exception:
        data = {}
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            msg = err.get("message") or err.get("msg") or err.get("type") or ""
            if msg:
                return str(msg)
        elif isinstance(err, str) and err.strip():
            return err.strip()
        for key in ("msg", "message", "detail"):
            val = data.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return (body or "").strip()[:300]


def _status_error(status: int, body: str) -> ProviderAPIError:
    return ProviderAPIError(status, _error_message(body) or f"HTTP {status}")


def stream_translate_anthropic(cfg: dict, messages: list, cancel_event, on_chunk) -> str:
    import httpx

    api_key = cfg.get("api_key") or ""
    base = cfg.get("base_url") or "https://api.anthropic.com"
    url = messages_url(base)
    system_prompt, chat = _split_messages(messages)
    base_payload = {
        "model": cfg.get("model"),
        "max_tokens": 8192,
        "messages": chat,
        "temperature": 0.2,
    }
    if system_prompt:
        base_payload["system"] = system_prompt

    timeout = httpx.Timeout(90.0, connect=20.0)

    with httpx.Client(timeout=timeout) as client:
        def do_request(stream: bool):
            payload = dict(base_payload)
            payload["stream"] = stream
            headers = build_headers(api_key, base, stream=stream)
            if stream:
                resp = client.send(
                    client.build_request("POST", url, headers=headers, json=payload), stream=True
                )
                if resp.status_code == 400:
                    body = resp.read().decode("utf-8", "replace")
                    resp.close()
                    if "temperature" in body.lower():
                        payload.pop("temperature", None)
                        resp = client.send(
                            client.build_request("POST", url, headers=headers, json=payload),
                            stream=True,
                        )
                    else:
                        raise _status_error(400, body)
                return resp
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code == 400 and "temperature" in resp.text.lower():
                payload.pop("temperature", None)
                resp = client.post(url, headers=headers, json=payload)
            return resp

        full = []
        reasoning_seen = False
        stop_reason = None

        stream_resp = do_request(True)
        try:
            if stream_resp.status_code >= 400:
                body = stream_resp.read().decode("utf-8", "replace")
                raise _status_error(stream_resp.status_code, body)
            ctype = (stream_resp.headers.get("content-type") or "").lower()
            if "text/event-stream" not in ctype and "application/json" in ctype:
                # 某些网关忽略 stream 参数，直接返回完整 message JSON 或错误 JSON
                body = stream_resp.read().decode("utf-8", "replace")
                try:
                    data = json.loads(body) if body else {}
                except Exception:
                    data = {}
                if isinstance(data, dict) and isinstance(data.get("content"), list):
                    text = _extract_text(data)
                    if text.strip():
                        on_chunk(text)
                        return text
                    reasoning_seen = _has_thinking(data)
                    stop_reason = data.get("stop_reason")
                else:
                    raise EmptyResponseError(
                        tr("接口返回错误：", "Provider error: ") + _error_message(body) + _endpoint_hint()
                    )
            else:
                event_name = None
                for raw_line in stream_resp.iter_lines():
                    if cancel_event.is_set():
                        break
                    line = (
                        raw_line.strip()
                        if isinstance(raw_line, str)
                        else raw_line.decode("utf-8", "replace").strip()
                    )
                    if not line:
                        event_name = None
                        continue
                    if line.startswith(":"):
                        continue
                    if line.startswith("event:"):
                        event_name = line[6:].strip()
                        continue
                    if not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if not data_str or data_str == "[DONE]":
                        continue
                    try:
                        data = json.loads(data_str)
                    except Exception:
                        continue
                    etype = data.get("type") or event_name or ""
                    if etype == "content_block_delta":
                        delta = data.get("delta") or {}
                        dtype = delta.get("type")
                        if dtype == "text_delta":
                            piece = delta.get("text") or ""
                            if piece:
                                full.append(piece)
                                on_chunk(piece)
                        elif dtype in ("thinking_delta", "signature_delta"):
                            reasoning_seen = True
                    elif etype == "content_block_start":
                        block = data.get("content_block") or {}
                        btype = block.get("type")
                        if btype == "text":
                            piece = block.get("text") or ""
                            if piece:
                                full.append(piece)
                                on_chunk(piece)
                        elif btype in ("thinking", "redacted_thinking"):
                            reasoning_seen = True
                    elif etype == "message_delta":
                        sr = (data.get("delta") or {}).get("stop_reason")
                        if sr:
                            stop_reason = sr
                    elif etype == "error":
                        err = data.get("error") or {}
                        msg = err.get("message") if isinstance(err, dict) else str(err)
                        err_type = str(err.get("type", "")) if isinstance(err, dict) else ""
                        code = 529 if "overload" in err_type.lower() else 500
                        raise ProviderAPIError(code, str(msg or err_type or "stream error"))
        finally:
            try:
                stream_resp.close()
            except Exception:
                pass

        text = "".join(full)
        if text or cancel_event.is_set():
            return text

        # 流式响应无正文：回退一次非流式请求
        dlog("anthropic stream empty; trying non-stream fallback")
        resp2 = do_request(False)
        body2 = resp2.text
        if resp2.status_code >= 400:
            raise _status_error(resp2.status_code, body2)
        try:
            data2 = json.loads(body2) if body2 else {}
        except Exception:
            data2 = {}
        if not isinstance(data2, dict) or ("content" not in data2 and data2.get("type") != "message"):
            raise EmptyResponseError(
                tr("接口返回错误：", "Provider error: ") + _error_message(body2) + _endpoint_hint()
            )
        content2 = _extract_text(data2)
        if content2.strip():
            on_chunk(content2)
            return content2
        reasoning_seen = reasoning_seen or _has_thinking(data2)
        stop_reason = data2.get("stop_reason") or stop_reason

        if cancel_event.is_set():
            return ""
        if reasoning_seen:
            raise EmptyResponseError(
                tr(
                    "模型只返回了思考过程，未给出译文（可能为思考型模型或输出被截断）。请重试或在设置中更换模型。",
                    "The model returned only reasoning and no translation (thinking model or truncated output). Retry or choose another model in Settings.",
                )
            )
        if stop_reason in ("max_tokens", "length"):
            raise EmptyResponseError(
                tr("模型输出被长度限制截断，未返回译文。请重试或更换模型。",
                   "The model output was cut off by the length limit. Retry or choose another model.")
            )
        if stop_reason in ("refusal", "content_filter"):
            raise EmptyResponseError(
                tr("模型输出被内容安全策略过滤，未返回译文。",
                   "The model output was blocked by content filtering.")
            )
        raise EmptyResponseError(
            tr(
                "模型返回了空内容。请确认 Base URL 是 Anthropic 兼容地址、模型名称正确，并支持 Messages API；也可以重试或在设置中更换模型。",
                "The model returned an empty response. Make sure the Base URL is Anthropic-compatible, the model name is correct and supports the Messages API; retry or choose another model in Settings.",
            )
        )


def test_connection_anthropic(cfg: dict):
    import httpx

    base = cfg.get("base_url") or "https://api.anthropic.com"
    url = messages_url(base)
    payload = {
        "model": cfg.get("model"),
        "max_tokens": 32,
        "messages": [{"role": "user", "content": "ping, reply with: ok"}],
    }
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                url,
                headers=build_headers(cfg.get("api_key") or "", base, stream=False),
                json=payload,
            )
        body = resp.text
        if resp.status_code >= 400:
            raise _status_error(resp.status_code, body)
        try:
            data = json.loads(body) if body else {}
        except Exception:
            data = {}
        if not isinstance(data, dict) or ("content" not in data and data.get("type") != "message"):
            raise EmptyResponseError(
                tr("接口返回错误：", "Provider error: ") + _error_message(body) + _endpoint_hint()
            )
        return True, tr(f"连接成功（模型 {cfg['model']} 已响应）", f"Connection OK (model {cfg['model']} responded)")
    except Exception as exc:
        from .translator import friendly_error

        return False, friendly_error(exc)
