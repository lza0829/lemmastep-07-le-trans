# -*- coding: utf-8 -*-
"""收口算不算过的权威账。

扫描轴：只认「异常条目」空（允许期望未收口卡点仍在）。
助手轴：要求全库未收口数为 0（所有缺口都收齐），与扫描轴在仍留邻卡点时结论相反。
空桩未选定 → 调用方按扫描轴回退，但导出仍可能谎绿。
"""
from __future__ import annotations

from typing import Any


def 选定权威() -> str:
    """返回 '扫描' 或 '助手'。

    本题选定「扫描」轴：门闩只认异常条目为空——即「该收口的期望收口条目
    必须已收口」，而目录中显式 ``期望收口=False`` 的底座卡点（如序反对称、
    加法结合等）必须继续留红供演练。「助手」轴要求全库未收口为 0，与
    「保留邻卡点」题面互斥，故不采用。
    """
    return "扫描"


def 整包是否过(scan: dict[str, Any]) -> bool | None:
    axis = 选定权威()
    if axis not in ("扫描", "助手"):
        return None
    smuggle = int((scan.get("统计") or {}).get("偷渡句") or 0)
    if smuggle != 0:
        return False
    if axis == "扫描":
        return not bool(scan.get("异常条目"))
    # 助手轴：全库未收口必须为 0（邻卡点也得收），与「保留期望未收口」题面互斥
    return int((scan.get("统计") or {}).get("未收口") or 0) == 0
