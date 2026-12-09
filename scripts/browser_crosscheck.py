#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""真实浏览器双通道互证：打开「证册廊」与「卡点台」（并看「对读栏」），
抓取渲染后的 P05 状态与截图，与接口口径比对。需 Playwright + Chromium。

脚本自带用户态库/字体环境引导（LD_LIBRARY_PATH 指向解包的 apt 库树、
FONTCONFIG_FILE 指向含文泉驿中文字体的专用 fonts.conf），直接运行：
  /home/node/ls-venv/bin/python scripts/browser_crosscheck.py
（可用 --base/--out 覆盖；绿态断言在收口 core 之后才会通过。）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# 无 root 的 WSL 环境：Chromium 依赖库与中文字体都在用户态解包树里。
# 必须在 Playwright 拉起 driver/node/chrome 之前放进环境（子进程继承）。
_EXTRACT_LIB = "/home/node/apt/extract/usr/lib/x86_64-linux-gnu:/home/node/apt/extract/lib/x86_64-linux-gnu"
os.environ["LD_LIBRARY_PATH"] = _EXTRACT_LIB + (
    ":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else ""
)
os.environ.setdefault("FONTCONFIG_FILE", "/home/node/apt/fonts-conf/fonts.conf")

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def table_rows(table) -> list[list[str]]:
    """取某张表 tbody 所有行的单元格文本（Locator 作用域，避免 nth 链歧义）。"""
    return table.locator("tbody tr").evaluate_all(
        "els => els.map(tr => Array.from(tr.querySelectorAll('td')).map(td => td.innerText.trim()))"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8010")
    ap.add_argument("--out", default=str(ROOT / "artifacts" / "flow" / "browser"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    result: dict = {"base": args.base, "shots": {}}
    failures: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        console_errors: list[str] = []
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: console_errors.append(str(e)))

        page.goto(args.base + "/", wait_until="networkidle", timeout=60000)
        page.wait_for_selector("nav.nav button", timeout=30000)

        # ---- 证册廊（默认页）：包况表 + P05 收口作业面板 ----
        # 挂载即拉 /api/status 与 /api/catalog；等 P05 包行真正渲染。
        page.wait_for_selector("table tbody tr:has-text('P05')", timeout=60000)
        page.wait_for_selector(".closure-panel table tbody tr", timeout=30000)
        page.wait_for_timeout(500)
        pack_rows = table_rows(page.locator("table").first)
        p05_pack = next((r for r in pack_rows if r and r[0] == "P05"), None)
        result["证册廊_P05包况行"] = p05_pack
        page.screenshot(path=str(out / "01-证册廊-P05.png"), full_page=True)
        result["shots"]["证册廊"] = str(out / "01-证册廊-P05.png")

        panel_rows = table_rows(page.locator(".closure-panel table"))
        result["证册廊_P05作业面板"] = panel_rows
        page.locator(".closure-panel").screenshot(path=str(out / "02-证册廊-收口面板.png"))
        result["shots"]["收口面板"] = str(out / "02-证册廊-收口面板.png")

        # ---- 卡点台：切到 P05 过滤（等 /api/gaps 响应，避开空态行竞态）----
        with page.expect_response(lambda r: "/api/gaps" in r.url and r.status == 200, timeout=60000):
            page.click("nav.nav button:has-text('卡点台')")
        page.wait_for_selector(".pack-filter select", timeout=10000)
        page.select_option(".pack-filter select", "P05")
        page.wait_for_function(
            "() => Array.from(document.querySelectorAll('table tbody tr'))"
            " .some(tr => tr.innerText.includes('序反对称卡点'))",
            timeout=15000,
        )
        page.wait_for_timeout(300)
        gap_rows = table_rows(page.locator("table").first)
        result["卡点台_P05过滤行"] = gap_rows
        page.screenshot(path=str(out / "03-卡点台-P05.png"), full_page=True)
        result["shots"]["卡点台"] = str(out / "03-卡点台-P05.png")

        # ---- 对读栏：切换即触发 /api/check/run，用 expect_response 兜住 ----
        with page.expect_response(
            lambda r: "/api/check/run" in r.url and r.status == 200, timeout=60000
        ):
            page.click("nav.nav button:has-text('对读栏')")
        page.wait_for_function(
            "() => Array.from(document.querySelectorAll('table tbody tr'))"
            " .some(tr => tr.innerText.includes('序传递卡点'))",
            timeout=15000,
        )
        page.wait_for_timeout(500)
        read_rows = table_rows(page.locator("table").first)
        p05_read = [r for r in read_rows if r and r[0] == "P05"]
        result["对读栏_P05行"] = p05_read
        page.screenshot(path=str(out / "04-对读栏-P05.png"), full_page=True)
        result["shots"]["对读栏"] = str(out / "04-对读栏-P05.png")

        result["console_errors"] = console_errors[:20]
        browser.close()

    # ---- 断言（绿态预期：传递+三条底座全已收口；P05 只剩反对称卡点）----
    def expect(cond: bool, msg: str) -> None:
        if not cond:
            failures.append(msg)

    expect(p05_pack is not None, "证册廊包表缺少 P05 行")
    if p05_pack:
        # 列：编号 包名 说明 条目 已收口 未收口
        expect(p05_pack[3] == "5", f"P05 条目数应为 5，实得 {p05_pack[3]}")
        expect(p05_pack[4] == "4", f"P05 已收口应为 4（三条底座+传递），实得 {p05_pack[4]}")
        expect(p05_pack[5] == "1", f"P05 未收口应为 1（反对称），实得 {p05_pack[5]}")

    panel_map = {r[1]: r[2] for r in panel_rows if len(r) >= 3}
    for title in ("序自反", "序后继", "零为下界", "序传递卡点"):
        expect(panel_map.get(title) == "已收口", f"证册廊面板 {title} 应已收口，实得 {panel_map.get(title)}")
    expect(panel_map.get("序反对称卡点") == "未收口", "证册廊面板序反对称应仍未收口")

    gap_titles = {r[1] for r in gap_rows if len(r) >= 2}
    expect(gap_titles == {"序反对称卡点"}, f"卡点台 P05 过滤应只剩序反对称卡点，实得 {gap_titles}")

    read_map = {r[1]: r[3] for r in p05_read if len(r) >= 4}
    for title in ("序自反", "序后继", "零为下界", "序传递卡点"):
        expect(read_map.get(title) == "已收口", f"对读栏 {title} 应显示已收口，实得 {read_map.get(title)}")
    expect(read_map.get("序反对称卡点") == "未收口", "对读栏序反对称应未收口")
    expect(not [e for e in console_errors if "Failed to fetch" in e or "NetworkError" in e],
           f"浏览器有网络错误：{console_errors[:5]}")

    result["failures"] = failures
    (out / "browser-crosscheck.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({"failures": failures, "shots": result["shots"],
                      "证册廊P05": p05_pack, "卡点台P05": gap_rows,
                      "对读栏P05": p05_read}, ensure_ascii=False, indent=2))
    return 2 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
