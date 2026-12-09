# -*- coding: utf-8 -*-
"""真实收口执行器（不是页面开关）。

收口 = 在证明源文件里，把指定卡点定理块内的缺口标记替换为**登记并复验过的
真实证明**，原子落盘后重扫，并强制执行同包保全不变量：

1. 目标锚点扫描状态必须变为「已收口」；
2. 同包收口前已收口标题集合必须是收口后集合的子集（只增不减）；
3. 受保护标题（序关系阶的 序自反/序后继/零为下界）必须仍在且已收口；
4. 全库偷渡句为 0、扫描无异常条目（对读差分与包况集合不打架）。

任一条件破裂：把证明源文件回滚到收口前字节，并抛 :class:`收口拒绝`——
整笔作废，绝不让「传递绿、邻条红」的状态落盘。
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from ..catalog import ENTRIES, PACKS
from . import 对读票

# 序关系阶（P05）必须始终保持已收口的三条底座标题。
P05 = "P05"
保护标题: tuple[str, ...] = ("序自反", "序后继", "零为下界")

# 锚点 → 真实证明体。替换的是定理块内的缺口 token（如 ``sorry``），
# 因此这里给的是 tactics 序列；续行自带两格缩进，首行沿用缺口行缩进。
# 只允许登记不含缺口/偷渡标记、且经编译或助手复验的证明。
证明登记: dict[str, str] = {
    # 对自制 LE（refl / succ_r）按第二个推导 h₂ 归纳：
    # refl 基例直接用 h₁；succ_r 步用归纳假设把 LE a m 抬成 LE a (m+1)。
    "le_trans_gap": (
        "induction h₂ with\n"
        "  | refl n => exact h₁\n"
        "  | succ_r n m _ ih => exact LE.succ_r a m (ih h₁)"
    ),
}

_GAP_TOKEN = re.compile(r"\b(?:sorry|admit|unimplemented)\b", re.IGNORECASE)
_SMUGGLE_TOKEN = re.compile(r"\b(?:axiom|constant)\b")


class 收口拒绝(RuntimeError):
    """收口不变量破裂或前置条件不满足；调用方应按 409 处理且文件已回滚。"""

    def __init__(self, 原因: str, 证据: dict[str, Any] | None = None):
        super().__init__(原因)
        self.原因 = 原因
        self.证据 = 证据 or {}


def _entry(anchor: str) -> dict[str, Any]:
    e = next((x for x in ENTRIES if x["锚"] == anchor), None)
    if e is None:
        raise 收口拒绝(f"未知锚点 {anchor}：证册中无此条目")
    return e


def _block_span(text: str, anchor: str) -> tuple[int, int, str] | None:
    """返回锚点定理块的 (起, 止, 文本)；边界口径与 scanner.theorem_has_gap 一致。"""
    pat = re.compile(
        rf"(theorem|lemma)\s+{re.escape(anchor)}\b[\s\S]*?"
        rf"(?=\n(?:theorem|lemma|end|namespace|inductive|def)\b|\Z)",
        re.M,
    )
    m = pat.search(text)
    if not m:
        return None
    return m.start(), m.end(), m.group(0)


def apply_gap_proof(text: str, anchor: str, proof_body: str) -> str:
    """仅在锚点定理块内把第一个缺口 token 替换为真实证明；块外一字不动。"""
    span = _block_span(text, anchor)
    if span is None:
        raise 收口拒绝(f"证明源中找不到定理块 {anchor}")
    start, end, block = span
    gm = _GAP_TOKEN.search(block)
    if gm is None:
        raise 收口拒绝(f"定理块 {anchor} 内已无缺口标记，无可收口对象")
    if _GAP_TOKEN.search(block, gm.end()):
        raise 收口拒绝(f"定理块 {anchor} 内存在多个缺口标记，拒绝盲目替换")
    if _SMUGGLE_TOKEN.search(proof_body):
        raise 收口拒绝("登记证明含偷渡标记，拒绝收口")
    new_block = block[: gm.start()] + proof_body + block[gm.end():]
    return text[:start] + new_block + text[end:]


def pack_fingerprint(scan: dict[str, Any], pack: str = P05) -> dict[str, Any]:
    rows = [r for r in (scan.get("条目") or []) if r.get("包编号") == pack]
    sealed = sorted(r["标题"] for r in rows if r.get("状态") == "已收口")
    return {
        "包编号": pack,
        "已收口标题": sealed,
        "标题指纹": 对读票.标题集合指纹(sealed),
        "状态指纹": 对读票.标题状态指纹(rows),
        "行": rows,
    }


def 校验收口不变量(
    before: dict[str, Any],
    after: dict[str, Any],
    anchor: str,
    pack: str = P05,
    protected: tuple[str, ...] = 保护标题,
) -> dict[str, Any]:
    """纯函数式守卫：破裂即抛 :class:`收口拒绝`，返回比对证据。"""
    meta = _entry(anchor)
    title = meta["标题"]
    before_fp = pack_fingerprint(before, pack)
    after_fp = pack_fingerprint(after, pack)

    target = next((r for r in after_fp["行"] if r.get("标题") == title), None)
    if target is None or target.get("状态") != "已收口":
        raise 收口拒绝(
            f"目标 {title}（{anchor}）收口后仍非已收口："
            f"{target.get('状态') if target else '行缺失'}",
            {"目标行": target},
        )

    before_set = set(before_fp["已收口标题"])
    after_set = set(after_fp["已收口标题"])
    lost = sorted(before_set - after_set)
    if lost:
        raise 收口拒绝(
            f"同包已收口集合缩小，丢失：{lost}（传递绿不得冲掉邻条）",
            {"收口前指纹": before_fp["标题指纹"], "收口后指纹": after_fp["标题指纹"], "丢失": lost},
        )

    protected_state = {}
    for t in protected:
        row = next((r for r in after_fp["行"] if r.get("标题") == t), None)
        ok = bool(row and row.get("状态") == "已收口")
        protected_state[t] = {"仍在": t in after_set, "已收口": ok, "状态": row.get("状态") if row else "缺失"}
        if not ok:
            raise 收口拒绝(
                f"受保护标题未保持已收口：{t} → {protected_state[t]['状态']}",
                {"保护核对": protected_state, "收口后指纹": after_fp["标题指纹"]},
            )

    smuggle = int((after.get("统计") or {}).get("偷渡句") or 0)
    if smuggle != 0:
        raise 收口拒绝(f"收口后偷渡句命中 {smuggle}，必须清空", {"偷渡句": smuggle})

    unexpected = list(after.get("异常条目") or [])
    if unexpected:
        raise 收口拒绝(f"收口后扫描异常条目非空（对读差分/包况打架）：{unexpected}", {"异常条目": unexpected})

    if after.get("邻包违规"):
        raise 收口拒绝(f"收口触发邻包串包：{after.get('邻包违规')}", {"邻包违规": after.get("邻包违规")})

    return {
        "锚": anchor,
        "标题": title,
        "包编号": pack,
        "收口前标题指纹": before_fp["标题指纹"],
        "收口后标题指纹": after_fp["标题指纹"],
        "收口后状态指纹": after_fp["状态指纹"],
        "排序拼接比对": {
            "规则": "sorted(已收口标题) 后以 | 拼接",
            "前集合": before_fp["已收口标题"],
            "后集合": after_fp["已收口标题"],
            "前为后超集": before_set.issubset(after_set),
            "新增": sorted(after_set - before_set),
        },
        "保护标题核对": protected_state,
        "偷渡句": smuggle,
    }


def _backup_dir() -> Path:
    default = Path(__file__).resolve().parents[3] / "artifacts" / "backups"
    d = Path(os.environ.get("收口备份目录") or str(default))
    d.mkdir(parents=True, exist_ok=True)
    return d


def _atomic_write(path: Path, text: str, mode: int | None = None) -> None:
    """同目录临时文件 + os.replace 原子落盘，并尽量保留原权限位。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        if mode is not None:
            os.chmod(tmp_name, mode)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def execute_closure(ws: Any, anchor: str, proof_body: str | None = None) -> dict[str, Any]:
    """对运行中的 ProofWorkspace 执行一笔事务性收口；失败自动回滚。"""
    meta = _entry(anchor)
    pack = meta["包"]
    proof = proof_body if proof_body is not None else 证明登记.get(anchor)
    if not proof:
        raise 收口拒绝(f"锚点 {anchor} 没有登记的真实证明；禁止以页面开关或空标记收口")

    proofs_dir = Path(ws.proofs_dir)
    pack_meta = next((p for p in PACKS if p["编号"] == pack), None)
    if pack_meta is None:
        raise 收口拒绝(f"证册中找不到包 {pack}")
    rel = pack_meta["文件锚"]
    path = proofs_dir / rel
    if not path.exists():
        raise 收口拒绝(f"证明源文件不存在：{path}")

    try:
        original = path.read_text(encoding="utf-8")
        orig_mode = stat_mode(path)
        stamp = time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"
        backup = _backup_dir() / f"{anchor}.{stamp}.orig"
        backup.write_text(original, encoding="utf-8")
    except OSError as ex:
        raise 收口拒绝(
            f"证明源不可读或备份不可写，未开始收口：{type(ex).__name__}: {ex}",
            {"阶段": "读取/备份", "路径": str(path)},
        ) from ex

    before = ws.full_scan()
    target_before = next(
        (r for r in before.get("条目") or [] if r.get("标题") == meta["标题"]), None
    )
    if target_before and target_before.get("状态") == "已收口":
        # 幂等：已是目标态则不再写文件，只回传当前指纹。
        fp = pack_fingerprint(before, pack)
        return {
            "锚": anchor,
            "标题": meta["标题"],
            "包编号": pack,
            "幂等": True,
            "收口前标题指纹": fp["标题指纹"],
            "收口后标题指纹": fp["标题指纹"],
            "收口后状态指纹": fp["状态指纹"],
            "排序拼接比对": {
                "规则": "sorted(已收口标题) 后以 | 拼接",
                "前集合": fp["已收口标题"],
                "后集合": fp["已收口标题"],
                "前为后超集": True,
                "新增": [],
            },
            "保护标题核对": {t: {"仍在": t in set(fp["已收口标题"]), "已收口": True} for t in 保护标题},
            "偷渡句": int((before.get("统计") or {}).get("偷渡句") or 0),
            "备份": str(backup),
            "扫描": before,
        }

    if int((before.get("统计") or {}).get("偷渡句") or 0) != 0:
        raise 收口拒绝("收口前全库偷渡句非 0：先清空偷渡命中再收口")

    # 以收口前快照作为邻包隔离基线，并把本次触动包记为 P05（同包保全由本模块
    # 的超集守卫强制执行，邻包隔离仍负责其它包不得丢标题）。
    ws.remember_sealed(before)
    ws.set_touch_pack(pack)
    written = False
    try:
        new_text = apply_gap_proof(original, anchor, proof)
        try:
            _atomic_write(path, new_text, orig_mode)
        except OSError as ex:
            raise 收口拒绝(
                f"证明源原子写入失败（文件系统不可写或只读挂载）：{type(ex).__name__}: {ex}",
                {"阶段": "收口写入", "路径": str(path)},
            ) from ex
        written = True
        after = ws.full_scan()
        evidence = 校验收口不变量(before, after, anchor, pack)
        evidence.update({"备份": str(backup), "回滚": False, "扫描": after})
        return evidence
    except 收口拒绝:
        if written:
            # 整笔作废：恢复收口前字节并复扫确认。
            try:
                _atomic_write(path, original, orig_mode)
            except OSError as rb_ex:
                raise 收口拒绝(
                    "收口不变量破裂且回滚写回失败，需人工用时间戳备份恢复证明源",
                    {"备份": str(backup), "回滚错误": f"{type(rb_ex).__name__}: {rb_ex}",
                     "待恢复路径": str(path)},
                ) from rb_ex
            rolled = ws.full_scan()
            raise 收口拒绝(
                "收口不变量破裂，已回滚证明源",
                {"备份": str(backup), "回滚后目标状态": next(
                    (r.get("状态") for r in rolled.get("条目") or [] if r.get("标题") == meta["标题"]),
                    None,
                )},
            )
        raise
    finally:
        ws.set_touch_pack(None)


def stat_mode(path: Path) -> int:
    try:
        return path.stat().st_mode & 0o7777
    except OSError:
        return 0o644


def restore_backup(backup_path: str | Path, path: str | Path) -> None:
    """供演练/负例脚本使用：把指定备份字节还原到证明源。"""
    shutil.copyfile(backup_path, path)
