# -*- coding: utf-8 -*-
"""公共异常类型。"""


class EmptyResponseError(Exception):
    """接口未返回任何可显示的正文内容（空响应 / 仅思考内容 / 被截断）。"""


class ProviderAPIError(Exception):
    """HTTP 协议层返回的错误（携带状态码与服务端 message）。"""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = int(status_code or 0)
        self.server_message = message or ""
