# -*- coding: utf-8 -*-
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .catalog import DRILLS, PACKS
from .modules import 权威账本 as authority
from .modules import 导出闸 as export_gate
from .modules import 对读票 as compare_ticket
from .modules import 收口执行 as closer
from .scanner import ProofWorkspace

PROOFS = Path(
    os.environ.get("证明目录")
    or os.environ.get("LEMMASSTEP_PROOFS")
    or str(Path(__file__).resolve().parents[2] / "proofs")
)
CHECK_MS_LIMIT = float(os.environ.get("收口耗时上限毫秒") or 8000)
GAP_LIMIT = int(os.environ.get("缺口上限") or 12)  # 底座故意留卡点，门闩看偷渡与进程

app = FastAPI(title="证阶")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

ws = ProofWorkspace(PROOFS)


class DrillBody(BaseModel):
    编号: str = Field(min_length=1)


class CloseBody(BaseModel):
    锚: str = Field(min_length=1)


class PackBody(BaseModel):
    包编号: str = Field(min_length=1)


def _gates(extra: dict[str, Any] | None = None) -> dict[str, Any]:
    scan = extra.get("扫描") if extra else None
    if scan is None:
        scan = ws.full_scan()
    ms = float((extra or {}).get("耗时毫秒", scan.get("耗时毫秒", ws.stats.last_check_ms)))
    faults = int((extra or {}).get("进程异常合计", ws.stats.process_faults))
    fail_n = int((extra or {}).get("未过条数", 0))
    smuggle = int((scan.get("统计") or {}).get("偷渡句") or 0)
    unexpected = len(scan.get("异常条目") or [])
    tear = compare_ticket.同票校验(scan)
    # 权威账空桩：门槛「异常缺口」跟扫描集合；若实现后改走选定轴
    auth = authority.整包是否过(scan)
    if auth is None:
        gap_ok = unexpected == 0 and not tear
    else:
        gap_ok = bool(auth) and not tear
    gates = {
        "进程异常": {
            "通过": faults == 0,
            "实际": faults,
            "上限": 0,
            "说明": "扫描/演练过程不得异常退出",
        },
        "偷渡句": {
            "通过": smuggle == 0,
            "实际": smuggle,
            "上限": 0,
            "说明": "禁止偷渡句残留",
        },
        "异常缺口": {
            "通过": gap_ok,
            "实际": unexpected + len(tear),
            "上限": 0,
            "说明": "该收口的条目不得仍留缺口；对读同票撕裂亦计入",
        },
        "收口耗时": {
            "通过": ms <= CHECK_MS_LIMIT,
            "实际毫秒": round(ms, 2),
            "上限毫秒": CHECK_MS_LIMIT,
            "说明": "单次整包扫描或整批演练耗时",
        },
        "演练未过": {
            "通过": fail_n == 0,
            "实际": fail_n,
            "上限": 0,
            "说明": "演练核对须全部成功",
        },
    }
    return gates


@app.get("/api/health")
def health():
    return {"状态": "正常", "服务": "证阶"}


@app.get("/api/status")
def status():
    scan = ws.full_scan()
    return {
        "扫描次数": ws.stats.check_count,
        "演练次数": ws.stats.drill_count,
        "进程异常": ws.stats.process_faults,
        "已收口": scan["统计"]["已收口"],
        "未收口": scan["统计"]["未收口"],
        "偷渡句": scan["统计"]["偷渡句"],
        "包数": len(PACKS),
        "说明": "证阶证明工程运行中。证册、卡点、收口与禁偷渡均可在对应页查看。",
    }


@app.get("/api/catalog")
def catalog():
    return ws.catalog_view()


@app.get("/api/gaps")
def gaps():
    return {"缺口": ws.gap_view()}


@app.get("/api/aux")
def aux():
    return {"辅证": ws.aux_view()}


@app.post("/api/check/run")
def check_run():
    # 先记住收口前已收口集合，供邻包隔离对照
    if ws._sealed_snapshot is None:
        ws.remember_sealed()
    scan = ws.full_scan()
    gates = _gates({"扫描": scan, "耗时毫秒": scan["耗时毫秒"]})
    # 邻包无违规且异常条目空时推进快照，避免误伤后续合法收口
    if not scan.get("邻包违规") and not scan.get("异常条目"):
        ws._sealed_snapshot = {
            r["标题"] for r in (scan.get("条目") or []) if r.get("状态") == "已收口"
        }
    return {
        "扫描": scan,
        "门槛": gates,
        "对读通道": compare_ticket.通道世代(),
    }


@app.post("/api/close/entry")
def close_entry(body: CloseBody):
    """真实收口：在证明源内做锚点级事务改写并强制同包超集不变量。

    不是页面开关——写盘的是 Lean 证明，扫描从源文件重新判定；
    守卫破裂时执行器已回滚并返回 409。
    """
    try:
        evidence = closer.execute_closure(ws, body.锚)
    except closer.收口拒绝 as e:
        raise HTTPException(
            status_code=409,
            detail={"原因": e.原因, "证据": e.证据},
        ) from e
    scan = evidence.pop("扫描", None) or ws.full_scan()
    gates = _gates({"扫描": scan, "耗时毫秒": scan.get("耗时毫秒", ws.stats.last_check_ms)})
    return {
        "收口": evidence,
        "扫描": scan,
        "门槛": gates,
        "门槛全绿": all(g["通过"] for g in gates.values()),
        "对读通道": compare_ticket.通道世代(),
    }


@app.post("/api/scan/pack")
def scan_pack(body: PackBody):
    """单包接口扫描（无关包隔离核对用）：底层仍是同一次全库扫描快照。"""
    pack = next((p for p in PACKS if p["编号"] == body.包编号), None)
    if pack is None:
        raise HTTPException(status_code=404, detail=f"未知包编号：{body.包编号}")
    scan = ws.full_scan()
    rows = [r for r in scan.get("条目") or [] if r.get("包编号") == body.包编号]
    return {
        "包编号": body.包编号,
        "包名": pack["包名"],
        "说明": pack["说明"],
        "条目": rows,
        "包况": {
            "条目数": len(rows),
            "已收口": sum(1 for r in rows if r.get("状态") == "已收口"),
            "未收口": sum(1 for r in rows if r.get("状态") == "未收口"),
        },
        "全库统计": scan.get("统计"),
        "异常条目": scan.get("异常条目"),
        "邻包违规": scan.get("邻包违规"),
        "耗时毫秒": scan.get("耗时毫秒"),
        "对读通道": compare_ticket.通道世代(),
    }


@app.get("/api/limits")
def limits():
    scan = ws.full_scan()
    return {"门槛": _gates({"扫描": scan}), "最近耗时毫秒": ws.stats.last_check_ms}


@app.get("/api/drills")
def drills():
    return {
        "演练": [
            {"编号": d["编号"], "标题": d["标题"], "说明": d["说明"], "期望": d["期望"]}
            for d in DRILLS
        ]
    }


@app.post("/api/drill/run")
def drill_run(body: DrillBody):
    try:
        row = ws.run_drill(body.编号)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    scan = ws.full_scan()
    gates = _gates(
        {
            "扫描": scan,
            "耗时毫秒": row["耗时毫秒"],
            "进程异常合计": row["进程异常"],
            "未过条数": 0 if row["核对通过"] else 1,
        }
    )
    return {"结果": row, "门槛": gates}


@app.post("/api/drill/run-all")
def drill_all():
    batch = ws.run_all_drills()
    scan = ws.full_scan()
    gates = _gates(
        {
            "扫描": scan,
            "耗时毫秒": batch["耗时毫秒"],
            "进程异常合计": batch["进程异常合计"],
            "未过条数": batch["未过条数"],
        }
    )
    batch["门槛"] = gates
    batch["整批通过"] = all(g["通过"] for g in gates.values())
    return batch


@app.get("/api/history")
def history():
    return {"记录": ws.stats.history[-200:]}


@app.get("/api/export/summary")
def export_summary():
    scan = ws.full_scan()
    gates = _gates({"扫描": scan})
    # 导出闸空桩：故意跟门槛脱钩——只要偷渡为 0 就报通过（无视异常缺口）→ 谎绿
    export_pass = export_gate.摘要是否通过(scan, gates)
    if export_pass is None:
        export_pass = int((scan.get("统计") or {}).get("偷渡句") or 0) == 0
    lines = [
        "证阶 · 收口摘要",
        f"时间：{time_str()}",
        f"已收口：{(scan.get('统计') or {}).get('已收口')}",
        f"未收口：{(scan.get('统计') or {}).get('未收口')}",
        f"偷渡句：{(scan.get('统计') or {}).get('偷渡句')}",
        f"耗时毫秒：{scan.get('耗时毫秒')}",
        f"快照指纹：{compare_ticket.快照指纹(scan)}",
        "门闩：",
    ]
    for name, g in gates.items():
        flag = "过" if g["通过"] else "未过"
        lines.append(f"- {name}：{flag}")
    if scan.get("异常条目"):
        lines.append("异常条目：" + "、".join(scan["异常条目"]))
    for note in export_gate.备注行(scan):
        lines.append(note)
    lines.append("条目对读：")
    for r in scan.get("条目") or []:
        lines.append(f"- 〔{r['包编号']}〕{r['标题']} · {r['状态']} · 期望{r['期望收口']}")
    text = "\n".join(lines)
    p05_sealed = [
        r["标题"]
        for r in scan.get("条目") or []
        if r.get("包编号") == "P05" and r.get("状态") == "已收口"
    ]
    return {
        "标题": "收口摘要",
        "正文": text,
        "行": [{"内容": ln} for ln in lines],
        "整包通过": bool(export_pass),
        "门槛全绿": all(g["通过"] for g in gates.values()),
        "快照指纹": compare_ticket.快照指纹(scan),
        "标题集合指纹": compare_ticket.标题集合指纹(p05_sealed),
        "标题指纹行": export_gate.标题指纹行(scan),
    }


def time_str() -> str:
    import time

    t = time.time()
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)) + f".{int(t * 1000) % 1000:03d}"
