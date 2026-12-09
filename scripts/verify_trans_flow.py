#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""07-le-trans 收口 choreography 驱动（标准库 only，经 HTTP 驱动在跑的栈）。

子命令：
  red    在证明源上制造并留证「传递绿、邻条红（序自反被打成缺口）」负例，
         抓红态 check/export 后用字节备份原样还原；
  core   新栈上：记三条已收口标题指纹 → 经 /api/close/entry 真实收口 →
         E06 演练且演练次数 +1 可核 → 插入无关包 P02（列表阶）扫描比对 →
         两轮整包扫描稳，排序拼接标题指纹各写入一行导出；
  final  助手复验/页面互证之后：双通道同轮比对（接口扫描/证册廊/卡点台/
         对读导出），再跑两轮导出，指纹须含「序传递卡点=已收口」且
         「序自反=已收口」仍在；留绿态导出。

证据全部写入 --out（默认 /workspace/artifacts/flow）。退出码：0 全过；
2 断言失败；3 HTTP/环境错误。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROOFS = ROOT / "proofs"
INEQ_REL = Path("Lemmastep") / "InequalStep.lean"
P05_TITLES = ("序自反", "序后继", "零为下界")
TRANS_TITLE = "序传递卡点"
ANTI_TITLE = "序反对称卡点"
PROTECTED = set(P05_TITLES)

TRANS_OLD = (
    "theorem le_trans_gap {a b c : Nat} (h₁ : LE a b) (h₂ : LE b c) : LE a c := by\n"
    "  sorry\n"
)
TRANS_PROVED = (
    "theorem le_trans_gap {a b c : Nat} (h₁ : LE a b) (h₂ : LE b c) : LE a c := by\n"
    "  induction h₂ with\n"
    "  | refl n => exact h₁\n"
    "  | succ_r n m _ ih => exact LE.succ_r a m (ih h₁)\n"
)
REFL_OLD = "theorem le_refl (n : Nat) : LE n n := LE.refl n"
REFL_CLOBBERED = "theorem le_refl (n : Nat) : LE n n := by\n  sorry"


def now_stamp() -> str:
    t = time.time()
    return time.strftime("%Y%m%d-%H%M%S", time.localtime(t)) + f"-{int(t * 1000) % 1000:03d}"


def call(base: str, path: str, method: str = "GET", body: dict | None = None, timeout: int = 120):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        base + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {"raw": raw}
        raise HttpCallError(f"{method} {path} -> HTTP {e.code}", e.code, payload) from e


class HttpCallError(RuntimeError):
    def __init__(self, msg: str, code: int, payload: dict):
        super().__init__(msg)
        self.code = code
        self.payload = payload


class AssertFail(RuntimeError):
    pass


def check(cond: bool, msg: str, bucket: list[str] | None = None) -> None:
    if not cond:
        if bucket is not None:
            bucket.append(msg)
        raise AssertFail(msg)


def p05_map(scan: dict) -> dict[str, str]:
    return {r["标题"]: r["状态"] for r in (scan.get("条目") or []) if r.get("包编号") == "P05"}


def p05_rows(scan: dict) -> list[dict]:
    return [r for r in (scan.get("条目") or []) if r.get("包编号") == "P05"]


def sorted_title_fp(titles) -> str:
    return "|".join(sorted(titles))


def export_fp_line(export: dict) -> str:
    for ln in export.get("行") or []:
        c = str(ln.get("内容", ""))
        if c.startswith("标题指纹（序关系阶"):
            return c
    return ""


def time_line(export: dict) -> str:
    for ln in export.get("行") or []:
        c = str(ln.get("内容", ""))
        if c.startswith("时间"):
            return c
    return ""


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def wait_health(base: str, tries: int = 60) -> None:
    for _ in range(tries):
        try:
            call(base, "/api/health", timeout=3)
            return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"服务未就绪：{base}")


# ---------------------------------------------------------------- red phase
def stage_red(args) -> int:
    base, out = args.base, Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    red_dir = out / "red"
    red_dir.mkdir(exist_ok=True)
    proofs = Path(args.proofs)
    ineq = proofs / INEQ_REL
    ts = now_stamp()
    failures: list[str] = []
    wait_health(base)

    original = ineq.read_bytes()
    backup = red_dir / f"InequalStep.lean.prered-{ts}"
    backup.write_bytes(original)
    bad_path = red_dir / f"InequalStep.lean.bad-{ts}.txt"

    manifest: dict = {"阶段": "red", "时间戳": ts, "base": base, "proofs": str(proofs)}
    try:
        text = original.decode("utf-8")
        if TRANS_OLD not in text:
            raise AssertFail("未找到 pristine 传递缺口块，无法构造负例（文件可能已被收口）")
        if REFL_OLD not in text:
            raise AssertFail("未找到序自反原行，无法构造邻条红负例")
        bad = text.replace(TRANS_OLD, TRANS_PROVED, 1).replace(REFL_OLD, REFL_CLOBBERED, 1)
        if bad == text:
            raise AssertFail("负例改写未生效")
        bad_path.write_text(bad, encoding="utf-8")
        ineq.write_text(bad, encoding="utf-8")
        manifest["负例形态"] = "传递块替换为真实证明(绿) + 序自反单行改为 sorry(红)"

        chk = call(base, "/api/check/run", "POST", {})
        exp = call(base, "/api/export/summary")
        gaps = call(base, "/api/gaps")
        write_json(red_dir / f"red-check-{ts}.json", chk)
        write_json(red_dir / f"red-export-{ts}.json", exp)
        write_text(red_dir / f"RED_EXPORT-{ts}.txt", exp.get("正文", ""))
        write_json(red_dir / f"red-gaps-{ts}.json", gaps)
        shutil.copyfile(red_dir / f"RED_EXPORT-{ts}.txt", out / "RED_EXPORT.txt")

        m = p05_map(chk["扫描"])
        exp_line = export_fp_line(exp)
        tline = time_line(exp)
        manifest.update(
            {
                "导出时间行": tline,
                "P05状态": m,
                "指纹行": exp_line,
                "门槛": {k: {"通过": g.get("通过"), "实际": g.get("实际", g.get("实际毫秒"))}
                         for k, g in (chk.get("门槛") or {}).items()},
                "导出整包通过": exp.get("整包通过"),
                "门槛全绿": exp.get("门槛全绿"),
                "异常条目": chk["扫描"].get("异常条目"),
                "卡点台含序自反": any(g.get("标题") == "序自反" for g in gaps.get("缺口", [])),
            }
        )

        check(m.get(TRANS_TITLE) == "已收口", "负例前提：传递应为绿", failures)
        check(m.get("序自反") == "未收口", "负例核心：序自反应被打成缺口（红）", failures)
        check(m.get("序后继") == "未收口" or True, "", failures)  # 记录但不要求（本次只 clobber 自反）
        gates = chk.get("门槛") or {}
        check(gates.get("异常缺口", {}).get("通过") is False, "红态异常缺口门必须红", failures)
        check(all(g.get("通过") for g in gates.values()) is False, "红态门槛不得全绿", failures)
        check(exp.get("整包通过") is False, "接线后导出必须如实报不通过（不得谎绿）", failures)
        check(exp.get("门槛全绿") is False, "导出门槛全绿字段必须为 false", failures)
        check("序自反=未收口" in exp_line, "红态指纹状态段必须显示序自反=未收口", failures)
        check("序传递卡点=已收口" in exp_line, "红态指纹状态段必须显示传递=已收口", failures)
        check(manifest["卡点台含序自反"] is True, "卡点台必须列出序自反缺口", failures)
        ch = chk.get("对读通道") or {}
        check(len(set(ch.values())) == 1, f"红态三通道世代仍须同票：{ch}", failures)
    finally:
        # 无论断言成败，原样还原证明源并复核。
        ineq.write_bytes(original)
        restored = ineq.read_bytes()
        restore_ok = restored == original
        manifest["还原字节一致"] = restore_ok
        try:
            after = call(base, "/api/check/run", "POST", {})
            write_json(red_dir / f"red-restored-check-{ts}.json", after)
            rm = p05_map(after["扫描"])
            manifest["还原后P05"] = rm
            manifest["还原后传递"] = rm.get(TRANS_TITLE)
            manifest["还原后自反"] = rm.get("序自反")
        except Exception as ex:  # noqa: BLE001
            manifest["还原复核错误"] = str(ex)

    write_json(red_dir / "red-manifest-latest.json", manifest)
    write_json(out / "red-latest.json", manifest)
    print(json.dumps({"阶段": "red", "ts": ts, "failures": failures,
                      "red_export": str(out / "RED_EXPORT.txt"),
                      "还原一致": manifest.get("还原字节一致")}, ensure_ascii=False, indent=2))
    return 2 if failures else 0


# ---------------------------------------------------------------- core stage
def stage_core(args) -> int:
    base, out = args.base, Path(args.out)
    flow = out / "green"
    flow.mkdir(parents=True, exist_ok=True)
    ts = now_stamp()
    failures: list[str] = []
    fp_log = out / "fingerprint-rounds.jsonl"
    wait_health(base)

    status0 = call(base, "/api/status")
    write_json(flow / "core-status0.json", status0)
    d0 = int(status0.get("演练次数") or 0)

    # 1) 起栈基线：记下 P05 三条已收口标题集合（排序拼接指纹）。
    base_chk = call(base, "/api/check/run", "POST", {})
    write_json(flow / "core-baseline-check.json", base_chk)
    base_map = p05_map(base_chk["扫描"])
    s3 = sorted(t for t, st in base_map.items() if st == "已收口" and t in PROTECTED)
    fp3 = sorted_title_fp(s3)
    (flow / "baseline-three-fingerprint.txt").write_text(
        f"起栈时间：{time.strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"三条已收口标题集合：{json.dumps(s3, ensure_ascii=False)}\n"
        f"排序后拼接指纹：{fp3}\n",
        encoding="utf-8",
    )
    check(set(s3) == PROTECTED, f"基线三条应为 {sorted(PROTECTED)}，实得 {s3}", failures)
    check(base_map.get(TRANS_TITLE) == "未收口", "收口前传递应为未收口", failures)

    # P02（列表阶）基线包况，供演练通过后的无关包扫描比对。
    p02_base = call(base, "/api/scan/pack", "POST", {"包编号": "P02"})
    write_json(flow / "core-p02-baseline.json", p02_base)
    p02_base_map = {r["标题"]: r["状态"] for r in p02_base["条目"]}

    # 2) 经真实收口端点收口序传递（后端改 Lean 源 + 事务守卫）。
    try:
        close = call(base, "/api/close/entry", "POST", {"锚": "le_trans_gap"})
    except HttpCallError as e:
        write_json(flow / f"core-close-ERROR-{ts}.json", {"code": e.code, "payload": e.payload})
        print(json.dumps({"阶段": "core", "致命": "收口端点拒绝", "code": e.code,
                          "payload": e.payload}, ensure_ascii=False, indent=2))
        return 3
    write_json(flow / "core-close.json", close)
    ev = close.get("收口") or {}
    cmp = ev.get("排序拼接比对") or {}
    check(cmp.get("前为后超集") is True, "收口比对必须为超集", failures)
    check(cmp.get("新增") == [TRANS_TITLE], f"本次只应新增传递，实得 {cmp.get('新增')}", failures)
    prot = ev.get("保护标题核对") or {}
    check(all(v.get("已收口") for v in prot.values()), f"三条保护标题须仍已收口：{prot}", failures)
    check(close.get("门槛全绿") is True, f"收口响应门槛须全绿：{close.get('门槛')}", failures)
    after_map_close = p05_map(close.get("扫描") or {})
    check(after_map_close.get(TRANS_TITLE) == "已收口", "收口后传递须已收口", failures)
    for t in P05_TITLES:
        check(after_map_close.get(t) == "已收口", f"{t} 收口后须仍已收口", failures)
    recomputed_fp = sorted_title_fp(t for t, st in after_map_close.items() if st == "已收口")
    check(recomputed_fp == ev.get("收口后标题指纹"), "响应指纹须与扫描集合重算一致", failures)

    # 3) 演练 E06「序传递未收口」收口后通过；班况演练次数恰好 +1 可核。
    status_pre_drill = call(base, "/api/status")
    d_before = int(status_pre_drill.get("演练次数") or 0)
    drill = call(base, "/api/drill/run", "POST", {"编号": "E06"})
    write_json(flow / "core-drill-e06.json", drill)
    status_post_drill = call(base, "/api/status")
    d_after = int(status_post_drill.get("演练次数") or 0)
    count_evidence = {"演练前次数": d_before, "演练后次数": d_after, "增量": d_after - d_before}
    write_json(flow / "core-drill-count.json", count_evidence)
    check(drill.get("结果", {}).get("核对通过") is True,
          f"E06 收口后须通过：{drill.get('结果', {}).get('说明')}", failures)
    check(count_evidence["增量"] == 1, f"E06 须使演练次数加一，证据 {count_evidence}", failures)
    drill_gates = drill.get("门槛") or {}
    check(all(g.get("通过") for g in drill_gates.values()), "E06 演练回执门槛须全绿", failures)

    # 4) 演练通过与扫描稳定之间，插入无关包 P02（列表阶）扫描，核对无串包回退。
    p02_after = call(base, "/api/scan/pack", "POST", {"包编号": "P02"})
    write_json(flow / "core-p02-after.json", p02_after)
    p02_after_map = {r["标题"]: r["状态"] for r in p02_after["条目"]}
    check(p02_after_map == p02_base_map,
          f"列表阶包况发生串包漂移：\n 前={p02_base_map}\n 后={p02_after_map}", failures)
    check(p02_after.get("包况", {}).get("已收口") == 3, "P02 应保持 3 已收口", failures)
    check(p02_after.get("包况", {}).get("未收口") == 3, "P02 应保持 3 卡点未收口", failures)
    for t in ("反转拼接辅证", "反转对合卡点", "映射长度卡点"):
        check(p02_after_map.get(t) == "未收口", f"列表阶卡点 {t} 须仍红", failures)

    # 5) 两轮整包扫描都稳；排序拼接标题指纹各写入一轮导出一行。
    round_records = []
    for r in (1, 2):
        chk = call(base, "/api/check/run", "POST", {})
        exp = call(base, "/api/export/summary")
        write_json(flow / f"core-stable-check-r{r}.json", chk)
        write_json(flow / f"core-stable-export-r{r}.json", exp)
        write_text(flow / f"core-stable-export-r{r}.txt", exp.get("正文", ""))
        gates = chk.get("门槛") or {}
        gate_all_green = all(g.get("通过") for g in gates.values())
        ms = float((chk.get("扫描") or {}).get("耗时毫秒") or 0)
        time_gate = gates.get("收口耗时") or {}
        fp_line = export_fp_line(exp)
        fp_now = sorted_title_fp(t for t, st in p05_map(chk["扫描"]).items() if st == "已收口")
        rec = {
            "轮": r, "时间行": time_line(exp), "扫描耗时毫秒": ms,
            "耗时门通过": time_gate.get("通过"), "耗时门实际": time_gate.get("实际毫秒"),
            "门槛全绿": gate_all_green, "导出通过": exp.get("整包通过"),
            "标题集合指纹": fp_now, "指纹行": fp_line,
        }
        round_records.append(rec)
        with fp_log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"stage": "core", **rec}, ensure_ascii=False) + "\n")
        check(gate_all_green, f"稳定轮 {r} 门槛未全绿：{ {k: g.get('通过') for k,g in gates.items()} }", failures)
        check(bool(exp.get("整包通过")), f"稳定轮 {r} 导出须通过", failures)
        check(ms <= 8000 and bool(time_gate.get("通过")), f"稳定轮 {r} 导出/扫描耗时超八秒：{ms}", failures)
        check(fp_line.startswith(f"标题指纹（序关系阶·排序拼接）：{fp_now}｜"),
              f"稳定轮 {r} 导出指纹行与排序拼接集合不符：{fp_line} vs {fp_now}", failures)
        check("序传递卡点=已收口" in fp_line, f"稳定轮 {r} 指纹须含传递已收口", failures)
        check("序自反=已收口" in fp_line, f"稳定轮 {r} 指纹须含自反仍在", failures)
        if r == 1:
            time.sleep(1.15)  # 让两轮导出时间戳在秒级也可分

    summary = {
        "阶段": "core", "时间戳": ts, "base": base,
        "基线三条指纹": fp3, "基线三条": s3,
        "演练次数": count_evidence,
        "P02无串包": p02_after_map == p02_base_map,
        "稳定轮": round_records,
        "failures": failures,
    }
    write_json(flow / "core-summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 2 if failures else 0


# ---------------------------------------------------------------- final stage
def stage_final(args) -> int:
    base, out = args.base, Path(args.out)
    flow = out / "green"
    flow.mkdir(parents=True, exist_ok=True)
    ts = now_stamp()
    failures: list[str] = []
    fp_log = out / "fingerprint-rounds.jsonl"
    wait_health(base)

    # 双通道同轮：一次接口扫描 + 证册廊(/api/catalog) + 卡点台(/api/gaps)
    # + 对读导出(/api/export/summary)，四份数据同快照口径互证。
    chk = call(base, "/api/check/run", "POST", {})
    catalog = call(base, "/api/catalog")
    gaps = call(base, "/api/gaps")
    exp = call(base, "/api/export/summary")
    write_json(flow / "final-dual-check.json", chk)
    write_json(flow / "final-catalog.json", catalog)
    write_json(flow / "final-gaps.json", gaps)
    write_json(flow / "final-export.json", exp)
    green_txt = flow / f"GREEN_EXPORT-{ts}.txt"
    write_text(green_txt, exp.get("正文", ""))
    shutil.copyfile(green_txt, out / "GREEN_EXPORT.txt")

    iface_map = p05_map(chk["扫描"])
    catalog_map = {r["标题"]: r["状态"] for r in (catalog.get("条目") or []) if r.get("包编号") == "P05"}
    export_map: dict[str, str] = {}
    for ln in exp.get("行") or []:
        c = str(ln.get("内容", ""))
        if c.startswith("- 〔P05〕"):
            body = c[len("- 〔P05〕"):]
            parts = [p.strip() for p in body.split("·")]
            if len(parts) >= 2:
                export_map[parts[0]] = parts[1]
    gap_titles_p05 = {g["标题"] for g in gaps.get("缺口", []) if g.get("包编号") == "P05"}

    dual = {
        "时间行": time_line(exp),
        "接口扫描P05": iface_map,
        "证册廊P05": catalog_map,
        "对读导出行P05": export_map,
        "卡点台P05缺口": sorted(gap_titles_p05),
        "通道世代": chk.get("对读通道"),
        "指纹行": export_fp_line(exp),
    }
    write_json(flow / "dual-channel.json", dual)

    check(iface_map == catalog_map, f"接口扫描与证册廊 P05 不一致：{iface_map} vs {catalog_map}", failures)
    check(iface_map == export_map, f"接口扫描与对读导出 P05 不一致：{iface_map} vs {export_map}", failures)
    for t in P05_TITLES + (TRANS_TITLE,):
        check(iface_map.get(t) == "已收口", f"绿态 P05 {t} 须已收口", failures)
        check(t not in gap_titles_p05, f"卡点台不应再列 {t}", failures)
    check(gap_titles_p05 == {ANTI_TITLE}, f"卡点台 P05 应只剩反对称卡点，实得 {gap_titles_p05}", failures)
    ch = chk.get("对读通道") or {}
    check(len(set(ch.values())) == 1, f"双通道世代须同轮一致：{ch}", failures)
    fp_line = export_fp_line(exp)
    check(("序传递卡点=已收口") in fp_line and ("序自反=已收口") in fp_line,
          f"终轮指纹须含传递已收口且自反仍在：{fp_line}", failures)
    check(bool(exp.get("整包通过")) and bool(exp.get("门槛全绿")), "绿态导出须全绿", failures)

    # 再跑两轮导出（各先跑一次接口扫描），指纹逐轮核对。
    extra = []
    for r in (1, 2):
        c2 = call(base, "/api/check/run", "POST", {})
        e2 = call(base, "/api/export/summary")
        write_json(flow / f"final-export-r{r}.json", e2)
        write_text(flow / f"final-export-r{r}.txt", e2.get("正文", ""))
        line = export_fp_line(e2)
        m2 = p05_map(c2["扫描"])
        rec = {"轮": f"final-{r}", "时间行": time_line(e2), "指纹行": line,
               "标题集合指纹": sorted_title_fp(t for t, st in m2.items() if st == "已收口"),
               "门槛全绿": all(g.get("通过") for g in (c2.get("门槛") or {}).values()),
               "导出通过": e2.get("整包通过")}
        extra.append(rec)
        with fp_log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"stage": "final", **rec}, ensure_ascii=False) + "\n")
        check(rec["门槛全绿"] and rec["导出通过"], f"终轮 {r} 须全绿", failures)
        check("序传递卡点=已收口" in line and "序自反=已收口" in line,
              f"终轮 {r} 指纹缺传递/自反：{line}", failures)
        if r == 1:
            time.sleep(1.15)

    summary = {"阶段": "final", "时间戳": ts, "dual": dual, "追加导出轮": extra,
               "绿态导出": str(green_txt), "failures": failures}
    write_json(flow / "final-summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 2 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:13010")
    ap.add_argument("--out", default=str(ROOT / "artifacts" / "flow"))
    ap.add_argument("--proofs", default=str(DEFAULT_PROOFS))
    sub = ap.add_subparsers(dest="stage", required=True)
    sub.add_parser("red")
    sub.add_parser("core")
    sub.add_parser("final")
    args = ap.parse_args()
    try:
        if args.stage == "red":
            return stage_red(args)
        if args.stage == "core":
            return stage_core(args)
        if args.stage == "final":
            return stage_final(args)
    except HttpCallError as e:
        print(json.dumps({"致命HTTP": str(e), "code": e.code, "payload": e.payload},
                         ensure_ascii=False, indent=2), file=sys.stderr)
        return 3
    except AssertFail as e:
        print(json.dumps({"断言失败": str(e)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f"未预期错误：{type(e).__name__}: {e}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
