"""业务路由汇总：通用资源路由 + 跨模块协同路由。"""
from __future__ import annotations

from app.routers import resource, cross_module

ROUTERS = [resource, cross_module]