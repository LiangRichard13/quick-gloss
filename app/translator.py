# -*- coding: utf-8 -*-
"""翻译核心：本地语言方向判断、系统提示词构造、OpenAI 兼容接口流式调用。"""

from .constants import LANG_SCRIPT, SCRIPT_LABELS  # noqa: F401  (SCRIPT_LABELS 供外部导入)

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


def _is_temperature_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "temperature" in msg and any(k in msg for k in ("unsupported", "not support", "unknown", "invalid", "extra"))


def stream_translate(cfg: dict, messages: list, cancel_event, on_chunk) -> str:
    """流式调用 OpenAI 兼容 chat/completions 接口；每收到增量内容调用 on_chunk(piece)。"""
    from openai import OpenAI

    client = OpenAI(
        api_key=cfg.get("api_key") or "sk-none",
        base_url=(cfg.get("base_url") or None),
        timeout=90.0,
        max_retries=1,
    )
    kwargs = dict(model=cfg.get("model"), messages=messages, stream=True, temperature=0.2)
    try:
        stream = client.chat.completions.create(**kwargs)
    except Exception as exc:
        if _is_temperature_error(exc):
            kwargs.pop("temperature", None)
            stream = client.chat.completions.create(**kwargs)
        else:
            raise

    full = []
    try:
        for chunk in stream:
            if cancel_event.is_set():
                break
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            delta = getattr(choices[0], "delta", None)
            piece = getattr(delta, "content", None) if delta is not None else None
            if piece:
                full.append(piece)
                on_chunk(piece)
    finally:
        try:
            stream.close()
        except Exception:
            pass
        try:
            client.close()
        except Exception:
            pass
    return "".join(full)


def friendly_error(exc: Exception) -> str:
    name = type(exc).__name__
    msg = str(exc)
    low = msg.lower()
    if "AuthenticationError" in name or "Error code: 401" in msg:
        return "API Key 无效或未授权（401），请在设置中检查 API Key。"
    if (name.endswith("NotFoundError") and name != "FileNotFoundError") or "Error code: 404" in msg:
        return "接口地址或模型不存在（404），请检查 Base URL 与模型名称。"
    if "PermissionDenied" in name or "Error code: 403" in msg:
        return "访问被拒绝（403），请检查 API Key 权限或模型是否已开通。"
    if "RateLimit" in name or "Error code: 429" in msg:
        return "请求过于频繁或账户额度不足（429），请稍后重试。"
    if "Timeout" in name or "timed out" in low:
        return "请求超时，请检查网络或稍后重试。"
    if "Connection" in name or "connect" in low or "network" in low:
        return "无法连接翻译服务，请检查网络与 Base URL。"
    import re as _re

    if _re.search(r"Error code: 50[234]", msg):
        return "翻译服务网关不可用（5xx），请检查 Base URL 或网络代理设置。"
    if "InternalServerError" in name or _re.search(r"Error code: 500", msg):
        return "翻译服务内部错误（500），请稍后重试。"
    return "请求失败：" + msg[:240]


def test_connection(cfg: dict):
    """非流式最小请求测试接口连通性，返回 (ok, message)。"""
    if not (cfg.get("api_key") or "").strip():
        return False, "未填写 API Key"
    if not (cfg.get("model") or "").strip():
        return False, "未填写模型名称"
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
        _ = resp.choices[0].message.content if resp.choices else ""
        return True, f"连接成功（模型 {cfg['model']} 已响应）"
    except Exception as exc:
        return False, friendly_error(exc)
