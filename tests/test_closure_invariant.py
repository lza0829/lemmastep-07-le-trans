# -*- coding: utf-8 -*-
"""收口事务与同包保全不变量测试。

覆盖题面负例：「传递已收口但自反变未收口」必须被守卫判整笔错；
以及锚点级改写不得波及同包三条已收口底座。
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.modules import 对读票, 导出闸, 收口执行 as closer  # noqa: E402
from app.scanner import ProofWorkspace  # noqa: E402

PROOFS = ROOT / "proofs"
INEQ = PROOFS / "Lemmastep" / "InequalStep.lean"

# 收口前红态基线的逐字节夹具（与 git HEAD、red 阶段 prered 备份、core 前
# 时间戳备份三者 md5 一致：50b4caf83bfe05c567cd9633190bddf6，725 字节）。
# canonical 验收 core 已把 live proofs 里的 le_trans_gap 真实收口为绿态，
# 本文件的锚点改写/事务回滚/负例守卫测试必须从钉死的红态字节出发，
# 不得依赖 live 源当前是红是绿。
PRISTINE_INEQ_FIXTURE = Path(__file__).parent / "fixtures" / "InequalStep.pristine.lean"

protected_lines = [
    "theorem le_refl (n : Nat) : LE n n := LE.refl n",
    "theorem le_succ (n : Nat) : LE n (n + 1) := LE.succ_r n n (LE.refl n)",
    "theorem zero_le (n : Nat) : LE 0 n := by",
]


def test_apply_proof_is_anchor_scoped_and_keeps_neighbors():
    text = PRISTINE_INEQ_FIXTURE.read_text(encoding="utf-8")
    new_text = closer.apply_gap_proof(text, "le_trans_gap", closer.证明登记["le_trans_gap"])
    # 传递块已无缺口且含真实归纳证明
    span = closer._block_span(new_text, "le_trans_gap")
    assert span is not None
    block = span[2]
    assert "sorry" not in block and "induction h₂" in block
    assert "LE.succ_r a m (ih h₁)" in block
    # 三条保护标题的原文行一字未动
    for line in protected_lines:
        assert line in new_text, f"邻条被改写：{line}"
    # 反对称卡点仍是缺口（不在本次收口范围）
    antisym = closer._block_span(new_text, "le_antisymm_gap")[2]
    assert "sorry" in antisym
    # 除传递块外，文件其余部分与原文一致
    old_span = closer._block_span(text, "le_trans_gap")
    assert new_text[: old_span[0]] == text[: old_span[0]]
    assert new_text[span[1]:] == text[old_span[1]:]


def test_fingerprint_is_sorted_join():
    fp = 对读票.标题集合指纹(["零为下界", "序自反", "序后继", "序传递卡点"])
    assert fp == "|".join(sorted(["零为下界", "序自反", "序后继", "序传递卡点"]))
    assert fp.split("|") == ["序传递卡点", "序后继", "序自反", "零为下界"]


def test_export_fingerprint_line_carries_trans_and_refl_green():
    scan = {
        "条目": [
            {"包编号": "P05", "标题": "序自反", "状态": "已收口"},
            {"包编号": "P05", "标题": "序后继", "状态": "已收口"},
            {"包编号": "P05", "标题": "零为下界", "状态": "已收口"},
            {"包编号": "P05", "标题": "序传递卡点", "状态": "已收口"},
            {"包编号": "P05", "标题": "序反对称卡点", "状态": "未收口"},
        ]
    }
    line = 导出闸.标题指纹行(scan)
    assert "序传递卡点=已收口" in line
    assert "序自反=已收口" in line
    assert line.count("\n") == 0  # 必须是一行


def _workspace_on_copy(tmp_path: Path) -> ProofWorkspace:
    dst = tmp_path / "proofs"
    shutil.copytree(PROOFS, dst)
    # 用钉死的收口前红态字节覆盖副本中的 P05 源：live canonical 源在真实
    # core 之后已是绿态，而下列事务/负例/守卫测试要求从「传递仍 sorry」出发。
    (dst / "Lemmastep" / "InequalStep.lean").write_bytes(
        PRISTINE_INEQ_FIXTURE.read_bytes()
    )
    return ProofWorkspace(dst)


def test_trans_closure_transaction_then_negative_clobber_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("收口备份目录", str(tmp_path / "backups"))
    ws = _workspace_on_copy(tmp_path)
    # 基线：传递未收口，三条保护已收口
    base = ws.full_scan()
    p05 = {r["标题"]: r["状态"] for r in base["条目"] if r["包编号"] == "P05"}
    assert p05["序传递卡点"] == "未收口"
    assert p05["序自反"] == "已收口"
    assert p05["序后继"] == "已收口"
    assert p05["零为下界"] == "已收口"

    # 真实事务收口
    evidence = closer.execute_closure(ws, "le_trans_gap")
    assert evidence["排序拼接比对"]["前为后超集"] is True
    assert evidence["排序拼接比对"]["新增"] == ["序传递卡点"]
    assert all(v["已收口"] for v in evidence["保护标题核对"].values())
    good_scan = ws.full_scan()
    p05_good = {r["标题"]: r["状态"] for r in good_scan["条目"] if r["包编号"] == "P05"}
    assert p05_good["序传递卡点"] == "已收口"
    assert p05_good["序自反"] == "已收口"

    # 负例：有人把序自反打成缺口（传递保持绿）——模拟坏收口后的落盘态
    ineq = ws.proofs_dir / "Lemmastep" / "InequalStep.lean"
    bad = ineq.read_text(encoding="utf-8").replace(
        "theorem le_refl (n : Nat) : LE n n := LE.refl n",
        "theorem le_refl (n : Nat) : LE n n := by\n  sorry",
        1,
    )
    assert bad != ineq.read_text(encoding="utf-8")
    ineq.write_text(bad, encoding="utf-8")
    bad_scan = ws.full_scan()
    p05_bad = {r["标题"]: r["状态"] for r in bad_scan["条目"] if r["包编号"] == "P05"}
    assert p05_bad["序传递卡点"] == "已收口"  # 传递绿
    assert p05_bad["序自反"] == "未收口"      # 邻条红

    with pytest.raises(closer.收口拒绝) as exc:
        closer.校验收口不变量(good_scan, bad_scan, "le_trans_gap")
    assert "序自反" in exc.value.原因
    assert exc.value.证据["丢失"] == ["序自反"]


def test_guard_rejects_target_still_gap(tmp_path):
    ws = _workspace_on_copy(tmp_path)
    before = ws.full_scan()
    after = ws.full_scan()  # 未做任何收口
    with pytest.raises(closer.收口拒绝, match="序传递卡点"):
        closer.校验收口不变量(before, after, "le_trans_gap")
