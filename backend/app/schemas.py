"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None
    receipt: dict[str, Any] | None = None


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None
    # 凭确认回执办事：确认响应可带上次的回执续办；确认出动/审批调配
    # 必须带与配套单相同的那张回执。
    receipt_id: int | None = None
    # 模拟确认回执在返回途中丢失：team_deploy/team 表示只建成队伍单，
    # ack 表示两张单都建成但回执未送达。
    interrupt_after: str | None = None
