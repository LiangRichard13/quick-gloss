# -*- coding: utf-8 -*-
"""翻译核心：本地语言方向判断、系统提示词构造、OpenAI 兼容接口流式调用。"""

import re

from .constants import LANG_SCRIPT, SCRIPT_LABELS, TEXT_CHUNK_CHARS  # noqa: F401
from .debug_log import dlog
from .errors import EmptyResponseError, ProviderAPIError
from .i18n import tr

_SYSTEM_PROMPT = """你是一名专业的多语种翻译引擎。请把用户提供的文本翻译为：{target}。
如果文本已经主要是{target}，请改译为：{fallback}。

翻译要求：
1. 先判断文本语域（学术论文、技术文档、法律合同、新闻报道、日常交流等），并选用与之匹配的语体；如为学术论文，必须使用准确、严谨、正式的书面语，专业术语采用该学科通行译法，不增译、不删减、不解释。
2. 技术文档：术语准确一致，代码、命令、标识符保持原样。日常交流：自然流畅、口语化。
3. 仅输出译文本身，不要输出任何解释、前言、说明、译者注或“译文：”之类的标签。
4. 保留原文的 Markdown 结构（标题、列表、表格、代码块、加粗、引用等）以及分段与换行。
5. 数学公式必须原样使用 LaTeX 保留：行内公式用 $...$，独立公式用 $$...$$，不要翻译或改动公式内部的符号、上下标与变量名。
6. 专有名词、人名、缩写、URL、代码标识符保持原文；必要时可在首次出现处以括号注明原文。
7. 不要添加原文没有的内容，不要遗漏原文信息。"""

_STYLE_EXTRA = {
    "academic": "补充要求：无论文本表面风格如何，一律按学术论文的规范与术语进行翻译。",
    "technical": "补充要求：一律按技术文档风格翻译，术语遵循软件与工程领域惯例。",
    "daily": "补充要求：一律按日常自然口语风格翻译，避免生硬书面腔。",
}


def detect_script(text: str) -> str:
    """用 Unicode 字符范围统计判断文本的主要文字脚本。"""
    cjk = kana = hangul = latin = cyrillic = arabic = 0
    for ch in text:
        o = ord(ch)
        if 0x4E00 <= o <= 0x9FFF or 0x3400 <= o <= 0x4DBF or 0xF900 <= o <= 0xFAFF:
            cjk += 1
        elif 0x3040 <= o <= 0x30FF or 0x31F0 <= o <= 0x31FF:
            kana += 1
        elif 0xAC00 <= o <= 0xD7AF or 0x1100 <= o <= 0x11FF or 0x3130 <= o <= 0x318F:
            hangul += 1
        elif 0x0400 <= o <= 0x04FF:
            cyrillic += 1
        elif 0x0600 <= o <= 0x06FF:
            arabic += 1
        elif 0x0041 <= o <= 0x005A or 0x0061 <= o <= 0x007A or 0x00C0 <= o <= 0x024F:
            latin += 1

    jp = cjk + kana
    if jp > 0 and kana >= 1 and (kana >= 0.05 * jp or jp <= 4):
        return "ja"
    total = jp + hangul + latin + cyrillic + arabic
    if total == 0:
        return "unknown"
    if hangul > 0 and hangul >= 0.3 * (hangul + latin + cjk):
        return "ko"
    if jp > 0 and jp >= 0.25 * total and jp >= latin * 0.4:
        return "zh"
    if cyrillic >= 0.5 * total:
        return "ru"
    if arabic >= 0.5 * total:
        return "ar"
    if latin >= 0.3 * total:
        return "en"
    if jp > 0:
        return "zh"
    return "other"


def decide_direction(text: str, target: str):
    """返回 (实际目标语言, 反向回退语言, 检测到的脚本)。

    当检测到的源语言与目标语言脚本相同时，自动反向翻译到回退语言
    （目标为中文系 → English；否则 → 简体中文）。
    """
    detected = detect_script(text)
    tgt_script = LANG_SCRIPT.get(target, "other")
    fallback = "English" if tgt_script == "zh" else "简体中文"
    if tgt_script != "other" and detected == tgt_script:
        effective = fallback
    else:
        effective = target
    return effective, fallback, detected


def build_messages(text: str, target: str, fallback: str, style_mode: str = "auto", extra_prompt: str = "") -> list:
    sys_prompt = _SYSTEM_PROMPT.format(target=target, fallback=fallback)
    style_extra = _STYLE_EXTRA.get(style_mode)
    if style_extra:
        sys_prompt += "\n" + style_extra
    if extra_prompt and extra_prompt.strip():
        sys_prompt += "\n用户附加要求（优先遵守，但不得违背输出格式约定）：" + extra_prompt.strip()
    return [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": text},
    ]


def split_text_chunks(text: str, chunk_size: int = TEXT_CHUNK_CHARS) -> list:
    """把长文本按空行段落/句子边界拆成每段不超过 chunk_size 字符的列表。"""
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]
    chunks = []
    paras = re.split(r"\n{2,}", text)
    current = ""
    for para in paras:
        para = para.strip("\n")
        if not para:
            continue
        candidate = para if not current else current + "\n\n" + para
        if len(candidate) <= chunk_size:
            current = candidate
            continue
        if current:
            chunks.append(current)
            current = ""
        rest = para
        while len(rest) > chunk_size:
            window = rest[:chunk_size]
            cut = -1
            for sep in ("\n", "。", "！", "？", "!", "?", "；", ";", ". "):
                idx = window.rfind(sep)
                if idx >= int(chunk_size * 0.5):
                    cut = max(cut, idx + len(sep))
            if cut <= 0:
                cut = chunk_size
            piece = rest[:cut].strip()
            if piece:
                chunks.append(piece)
            rest = rest[cut:].lstrip()
        if rest.strip():
            current = rest.strip()
    if current:
        chunks.append(current)
    return chunks or [text]


def _is_temperature_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "temperature" in msg and any(k in msg for k in ("unsupported", "not support", "unknown", "invalid", "extra"))


def _create_with_temp_retry(client, kwargs):
    """chat.completions.create 包装：若接口不支持 temperature 则去掉后重试。"""
    try:
        return client.chat.completions.create(**kwargs)
    except Exception as exc:
        if _is_temperature_error(exc):
            retry = dict(kwargs)
            retry.pop("temperature", None)
            return client.chat.completions.create(**retry)
        raise


def _is_stream_unsupported_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "stream" in msg and any(
        k in msg for k in ("not support", "unsupported", "not allowed", "invalid", "unknown")
    )


def _extract_response_error(resp) -> str:
    """从非标准 200 响应中提取服务端错误文本（如 {"code":500,"msg":"404 NOT_FOUND"}）。"""
    try:
        data = resp.model_dump() if hasattr(resp, "model_dump") else {}
    except Exception:
        data = {}
    if not isinstance(data, dict):
        return ""
    err = data.get("error")
    if isinstance(err, dict):
        msg = err.get("message") or err.get("msg") or ""
        if msg:
            return str(msg)
    elif isinstance(err, str) and err.strip():
        return err.strip()
    for key in ("msg", "message", "detail"):
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _extract_error_detail(text: str) -> str:
    """从 SDK 异常文本中提取 message（如 Error code: 400 - {'error': {'message': '...'}}）。"""
    try:
        m = re.search(r"['\"]message['\"]\s*:\s*['\"]([^'\"]+)['\"]", text)
        if m:
            return m.group(1)
    except Exception:
        pass
    return ""


def _endpoint_error_hint(msg: str) -> str:
    low = msg.lower()
    if "404" in low or "not found" in low or "not_found" in low:
        return tr(
            "（请确认 Base URL 是 OpenAI 兼容地址，智谱应为 https://open.bigmodel.cn/api/paas/v4 而不是 /api/anthropic，并检查模型名称）",
            " (Check that Base URL is an OpenAI-compatible endpoint — for Zhipu use https://open.bigmodel.cn/api/paas/v4, not /api/anthropic — and verify the model name.)",
        )
    if "1211" in low or "模型不存在" in msg or "model_not_found" in low or ("model" in low and "does not exist" in low):
        return tr("（请检查模型名称是否正确）", " (Check whether the model name is correct.)")
    return ""


def stream_translate(cfg: dict, messages: list, cancel_event, on_chunk) -> str:
    """按配置的接口协议分发：OpenAI 兼容或 Anthropic 兼容。"""
    if (cfg.get("api_protocol") or "openai") == "anthropic":
        from .anthropic_client import stream_translate_anthropic

        return stream_translate_anthropic(cfg, messages, cancel_event, on_chunk)
    return _stream_translate_openai(cfg, messages, cancel_event, on_chunk)


def _stream_translate_openai(cfg: dict, messages: list, cancel_event, on_chunk) -> str:
    """流式调用 OpenAI 兼容 chat/completions 接口；每收到增量内容调用 on_chunk(piece)。

    若流式响应没有任何正文（部分网关不支持或未透传 SSE、部分思考型模型只给出
    reasoning_content），自动回退为非流式请求一次；仍无正文则抛出 EmptyResponseError。
    """
    from openai import OpenAI

    client = OpenAI(
        api_key=cfg.get("api_key") or "sk-none",
        base_url=(cfg.get("base_url") or None),
        timeout=90.0,
        max_retries=1,
    )
    base_kwargs = dict(model=cfg.get("model"), messages=messages, temperature=0.2)
    full = []
    reasoning_seen = False
    finish_reason = None
    try:
        stream = None
        try:
            stream = _create_with_temp_retry(client, dict(base_kwargs, stream=True))
        except Exception as exc:
            if _is_stream_unsupported_error(exc):
                dlog("stream unsupported:", str(exc)[:200])
                stream = None
            else:
                raise
        if stream is not None:
            try:
                for chunk in stream:
                    if cancel_event.is_set():
                        break
                    choices = getattr(chunk, "choices", None) or []
                    if not choices:
                        continue
                    choice = choices[0]
                    fr = getattr(choice, "finish_reason", None)
                    if fr:
                        finish_reason = fr
                    delta = getattr(choice, "delta", None)
                    if delta is None:
                        continue
                    piece = getattr(delta, "content", None)
                    if piece:
                        full.append(piece)
                        on_chunk(piece)
                    elif getattr(delta, "reasoning_content", None) or getattr(delta, "reasoning", None):
                        reasoning_seen = True
            finally:
                try:
                    stream.close()
                except Exception:
                    pass
        text = "".join(full)
        if text or cancel_event.is_set():
            return text

        # 流式响应为空：回退一次非流式请求
        dlog(
            "stream empty (reasoning_seen=",
            reasoning_seen,
            "finish_reason=",
            finish_reason,
            "); trying non-stream fallback",
        )
        provider_error = ""
        try:
            resp = _create_with_temp_retry(client, dict(base_kwargs, stream=False))
            content = ""
            resp_reasoning = False
            choices = getattr(resp, "choices", None) or []
            if choices:
                msg = getattr(choices[0], "message", None)
                if msg is not None:
                    content = getattr(msg, "content", None) or ""
                    resp_reasoning = bool(
                        getattr(msg, "reasoning_content", None) or getattr(msg, "reasoning", None)
                    )
                if getattr(choices[0], "finish_reason", None):
                    finish_reason = choices[0].finish_reason
            if isinstance(content, str) and content.strip():
                on_chunk(content)
                return content
            provider_error = _extract_response_error(resp)
            reasoning_seen = reasoning_seen or resp_reasoning
        except Exception as exc:
            dlog("non-stream fallback failed", type(exc).__name__, str(exc)[:300])

        if cancel_event.is_set():
            return ""
        if provider_error:
            raise EmptyResponseError(
                tr("接口返回错误：", "Provider error: ") + provider_error + _endpoint_error_hint(provider_error)
            )
        if reasoning_seen:
            raise EmptyResponseError(
                tr(
                    "模型只返回了思考过程，未给出译文（可能为思考型模型或输出被截断）。请重试或在设置中更换模型。",
                    "The model returned only reasoning and no translation (thinking model or truncated output). Retry or choose another model in Settings.",
                )
            )
        if finish_reason == "length":
            raise EmptyResponseError(
                tr("模型输出被长度限制截断，未返回译文。请重试或更换模型。",
                   "The model output was cut off by the length limit. Retry or choose another model.")
            )
        if finish_reason == "content_filter":
            raise EmptyResponseError(
                tr("模型输出被内容安全策略过滤，未返回译文。",
                   "The model output was blocked by content filtering.")
            )
        raise EmptyResponseError(
            tr(
                "模型返回了空内容。请确认 Base URL 是 OpenAI 兼容地址、模型名称正确且支持对话补全；也可以重试或在设置中更换模型。",
                "The model returned an empty response. Make sure the Base URL is OpenAI-compatible, the model name is correct and supports chat completions; retry or choose another model in Settings.",
            )
        )
    finally:
        try:
            client.close()
        except Exception:
            pass


_SCREENSHOT_PROMPT = """你是一名专业的图片文字识别与翻译引擎。请识别图片中出现的所有文字，并将其翻译为：{target}。
如果图片中的文字已经主要是{target}，请改译为：{fallback}。

要求：
1. 只翻译图片中可见的文字，不要描述画面内容，不要补充或猜测图片中没有的信息。
2. 按图片中的阅读顺序输出并保留原有结构：段落、换行、列表、表格、标题、粗体等，使用 Markdown 格式。
3. 数学公式必须使用 LaTeX 保留：行内公式用 $...$，独立公式用 $$...$$，不要翻译或改动公式内的符号、上下标与变量名。
4. 自动判断文字语域（学术论文、技术文档、法律合同、新闻报道、日常交流等）并选用匹配的译风与术语；学术文本须严谨准确、术语采用该学科通行译法。
5. 仅输出译文本身，不要输出解释、前缀（如“图中文字：”）或译者注。
6. 如果图片中没有任何可识别的文字，请只用{target}输出一句简短的“未在图片中识别到文字”。"""


def build_screenshot_messages(
    png_base64: str,
    target: str,
    fallback: str,
    style_mode: str = "auto",
    extra_prompt: str = "",
    protocol: str = "openai",
) -> list:
    """构造截图翻译（VLM）消息：系统提示词 + 图片内容块。"""
    sys_prompt = _SCREENSHOT_PROMPT.format(target=target, fallback=fallback)
    style_extra = _STYLE_EXTRA.get(style_mode)
    if style_extra:
        sys_prompt += "\n" + style_extra
    if extra_prompt and extra_prompt.strip():
        sys_prompt += "\n用户附加要求（优先遵守，但不得违背输出格式约定）：" + extra_prompt.strip()
    instruction = "请识别并翻译这张图片中的文字。"
    if (protocol or "openai") == "anthropic":
        user_content = [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": png_base64}},
            {"type": "text", "text": instruction},
        ]
    else:
        user_content = [
            {"type": "text", "text": instruction},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + png_base64}},
        ]
    return [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_content},
    ]


def friendly_error(exc: Exception) -> str:
    if isinstance(exc, EmptyResponseError):
        return str(exc)
    if isinstance(exc, ProviderAPIError):
        code = exc.status_code
        detail = (exc.server_message or str(exc)).strip()
        server_msg = (tr(" 服务端提示：", " Server message: ") + detail) if detail else ""
        if code == 401:
            return tr("API Key 无效或未授权（401），请在设置中检查 API Key。",
                      "Invalid or unauthorized API key (401). Check the API key in Settings.")
        if code == 403:
            return tr("访问被拒绝（403），请检查 API Key 权限或模型是否已开通。",
                      "Access denied (403). Check the API key permissions or whether the model is enabled.") + server_msg
        if code == 404:
            return tr("接口地址或模型不存在（404），请检查 Base URL 与模型名称。",
                      "Endpoint or model not found (404). Check the Base URL and model name.") + server_msg
        if code == 429:
            return tr("请求过于频繁或账户额度不足（429），请稍后重试。",
                      "Rate limited or insufficient quota (429). Try again later.") + server_msg
        if code == 400:
            return tr("请求被拒绝（400）：", "Request rejected (400): ") + detail + _endpoint_error_hint(detail)
        if code == 529:
            return tr("翻译服务繁忙（529），请稍后重试。", "Service busy (529). Please try again later.")
        if code >= 500:
            return tr(f"翻译服务内部错误（{code}）：{detail[:200]}",
                      f"Translation service internal error ({code}): {detail[:200]}")
        return tr("请求失败：", "Request failed: ") + (detail[:240] if detail else f"HTTP {code}")
    name = type(exc).__name__
    msg = str(exc)
    low = msg.lower()
    if "AuthenticationError" in name or "Error code: 401" in msg:
        return tr("API Key 无效或未授权（401），请在设置中检查 API Key。",
                  "Invalid or unauthorized API key (401). Check the API key in Settings.")
    if (name.endswith("NotFoundError") and name != "FileNotFoundError") or "Error code: 404" in msg:
        return tr("接口地址或模型不存在（404），请检查 Base URL 与模型名称。",
                  "Endpoint or model not found (404). Check the Base URL and model name.")
    if "PermissionDenied" in name or "Error code: 403" in msg:
        return tr("访问被拒绝（403），请检查 API Key 权限或模型是否已开通。",
                  "Access denied (403). Check the API key permissions or whether the model is enabled.")
    if "RateLimit" in name or "Error code: 429" in msg:
        detail = _extract_error_detail(msg)
        base = tr("请求过于频繁或账户额度不足（429），请稍后重试。",
                  "Rate limited or insufficient quota (429). Try again later.")
        return base + ((tr(" 服务端提示：", " Server message: ") + detail) if detail else "")
    if "BadRequestError" in name or "Error code: 400" in msg:
        detail = _extract_error_detail(msg) or msg[:200]
        return tr("请求被拒绝（400）：", "Request rejected (400): ") + detail + _endpoint_error_hint(detail)
    if "ProxyError" in name or "proxy" in low:
        return tr("代理连接失败，请检查系统代理或 NO_PROXY 设置。",
                  "Proxy connection failed. Check the system proxy or NO_PROXY settings.")
    if "Timeout" in name or "timed out" in low:
        return tr("请求超时，请检查网络或稍后重试。", "Request timed out. Check your network or try again later.")
    if "Connection" in name or "connect" in low or "network" in low:
        return tr("无法连接翻译服务，请检查网络与 Base URL。",
                  "Cannot reach the translation service. Check your network and Base URL.")
    if re.search(r"Error code: 50[234]", msg):
        return tr("翻译服务网关不可用（5xx），请检查 Base URL 或网络代理设置。",
                  "Service gateway unavailable (5xx). Check the Base URL or proxy settings.")
    if "InternalServerError" in name or re.search(r"Error code: 500", msg):
        return tr("翻译服务内部错误（500），请稍后重试。", "Translation service internal error (500). Please try again later.")
    return tr("请求失败：", "Request failed: ") + msg[:240]


def test_connection(cfg: dict):
    """测试接口连通性，返回 (ok, message)；按协议分发。"""
    if not (cfg.get("api_key") or "").strip():
        return False, tr("未填写 API Key", "API key is empty")
    if not (cfg.get("model") or "").strip():
        return False, tr("未填写模型名称", "Model name is empty")
    if (cfg.get("api_protocol") or "openai") == "anthropic":
        from .anthropic_client import test_connection_anthropic

        return test_connection_anthropic(cfg)
    return _test_connection_openai(cfg)


def _test_connection_openai(cfg: dict):
    """非流式最小请求测试 OpenAI 兼容接口连通性，返回 (ok, message)。"""
    try:
        from openai import OpenAI

        client = OpenAI(
            api_key=cfg["api_key"],
            base_url=(cfg.get("base_url") or None),
            timeout=20.0,
            max_retries=0,
        )
        try:
            resp = client.chat.completions.create(
                model=cfg["model"],
                messages=[{"role": "user", "content": "ping, reply with: ok"}],
                max_tokens=8,
                temperature=0,
            )
        except Exception as exc:
            if _is_temperature_error(exc):
                resp = client.chat.completions.create(
                    model=cfg["model"],
                    messages=[{"role": "user", "content": "ping, reply with: ok"}],
                    max_tokens=8,
                )
            else:
                raise
        try:
            client.close()
        except Exception:
            pass
        if not (getattr(resp, "choices", None) or []):
            provider_error = _extract_response_error(resp)
            if provider_error:
                return False, tr("接口返回错误：", "Provider error: ") + provider_error + _endpoint_error_hint(provider_error)
            return False, tr(
                "接口返回了无法识别的内容，请确认 Base URL 是 OpenAI 兼容地址且模型名称正确。",
                "Unrecognized response. Make sure the Base URL is OpenAI-compatible and the model name is correct.",
            )
        return True, tr(f"连接成功（模型 {cfg['model']} 已响应）", f"Connection OK (model {cfg['model']} responded)")
    except Exception as exc:
        return False, friendly_error(exc)
