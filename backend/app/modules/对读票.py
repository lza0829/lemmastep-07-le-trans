# -*- coding: utf-8 -*-
"""对读栏与卡点台/导出同票。

接线后：每次整包扫描快照开一个新的对读世代，卡点台/对读栏/导出三通道
在同一轮内拨到同一世代；同票校验核对世代一致且快照非空。

标题集合比对统一使用 :func:`标题集合指纹`——先排序再拼接的规范指纹，
供收口前后超集比对与两轮导出留痕。
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

# 接线后初始即同世代；每次扫描由 开轮() 三通道一起推进。
_通道世代: dict[str, int] = {"卡点台": 1, "对读栏": 1, "导出": 1}
_当前世代: int = 1


def 通道世代() -> dict[str, int]:
    return dict(_通道世代)


def 当前世代() -> int:
    return _当前世代


def 拨同票(世代: int = 1) -> None:
    """把三通道拨到同一世代。"""
    global _当前世代
    for k in list(_通道世代):
        _通道世代[k] = 世代
    _当前世代 = 世代


def 开轮() -> int:
    """一次扫描快照开一轮：三通道同步推进到同一新世代。"""
    拨同票(_当前世代 + 1)
    return _当前世代


def 同票校验(scan: dict[str, Any]) -> list[str]:
    gens = set(_通道世代.values())
    if len(gens) > 1:
        return [f"台对读导出世代撕裂:{_通道世代}"]
    # 已同世代时，再核对快照非空
    if not (scan.get("条目") or []):
        return ["同票快照空"]
    return []


def 快照指纹(scan: dict[str, Any]) -> str:
    """全条目按证册顺序的 ``标题=状态`` 指纹（对读差分用，保持行序）。"""
    rows = scan.get("条目") or []
    parts = [f"{r.get('标题')}={r.get('状态')}" for r in rows]
    return "|".join(parts)


def 标题集合指纹(标题集合: Iterable[str]) -> str:
    """标题集合的规范指纹：排序后以 ``|`` 拼接（与插入顺序无关）。"""
    return "|".join(sorted(str(t) for t in 标题集合))


def 标题状态指纹(rows: Iterable[dict[str, Any]]) -> str:
    """P05 一类包的 ``标题=状态`` 排序指纹：同时保留集合与状态口径。"""
    pairs = [f"{r.get('标题')}={r.get('状态')}" for r in rows]
    return "|".join(sorted(pairs))
