# -*- coding: utf-8 -*-
"""导出摘要与门槛同快照。

接线后：
- :func:`摘要是否通过` 与本次门槛全绿严格同真假，不再「偷渡为 0 即谎绿」；
- :func:`备注行` 输出一行序关系阶（P05）的排序拼接标题指纹，供两轮导出
  留痕与收口前后超集比对；指纹同时给出纯标题集合段与 ``标题=状态`` 段，
  可直接核对「传递已收口且自反仍在」。
"""
from __future__ import annotations

from typing import Any

from . import 对读票

P05 = "P05"
指纹行前缀 = "标题指纹（序关系阶·排序拼接）"


def 摘要是否通过(scan: dict[str, Any], gates: dict[str, Any]) -> bool:
    # 导出与门槛共用同一次扫描快照；先把三通道钉在当前同票世代。
    对读票.拨同票(对读票.当前世代())
    if not gates:
        return False
    return all(bool(g.get("通过")) for g in gates.values())


def _p05_rows(scan: dict[str, Any]) -> list[dict[str, Any]]:
    return [r for r in (scan.get("条目") or []) if r.get("包编号") == P05]


def 标题指纹行(scan: dict[str, Any]) -> str:
    """单行指纹：纯标题集合（排序拼接）＋ 标题=状态（排序拼接）。"""
    rows = _p05_rows(scan)
    sealed_titles = [r.get("标题", "") for r in rows if r.get("状态") == "已收口"]
    fp_titles = 对读票.标题集合指纹(sealed_titles)
    fp_status = 对读票.标题状态指纹(rows)
    return f"{指纹行前缀}：{fp_titles}｜状态指纹：{fp_status}"


def 备注行(scan: dict[str, Any]) -> list[str]:
    return [标题指纹行(scan)]
