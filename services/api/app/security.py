from typing import Annotated

from fastapi import Header, HTTPException


def require_write_header(x_globallead_request: Annotated[str | None, Header()] = None):
    if x_globallead_request != "1":
        raise HTTPException(403, "请求缺少安全校验标头")
