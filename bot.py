#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bot.py — BTCUSDT 永续每日盘面报告 · 推特机器人入口

用法:
    python bot.py                  抓取真实行情并发布 (需配置 X_* 密钥)
    python bot.py --dry-run        只生成不发布 (打印 + 存 last_report.txt)
    python bot.py --mock           用内置模拟数据离线演练 (自动 dry-run)
    python bot.py --compact        单条速报模式 (也可用环境变量 COMPACT=1)

环境变量 (完整清单见 .env.example / README):
    SYMBOL=BTCUSDT   TZ_OFFSET=8   COMPACT=0   LONG_POSTS=0   DRY_RUN=0
    X_API_KEY / X_API_SECRET / X_ACCESS_TOKEN / X_ACCESS_TOKEN_SECRET
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timedelta, timezone


def env_flag(name, default="0"):
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


def main():
    ap = argparse.ArgumentParser(description="BTC 永续每日盘面报告机器人")
    ap.add_argument("--dry-run", action="store_true", help="只生成不发布")
    ap.add_argument("--mock", action="store_true", help="使用内置模拟数据 (离线演练)")
    ap.add_argument("--compact", action="store_true", help="单条速报模式")
    args = ap.parse_args()

    symbol = os.getenv("SYMBOL", "BTCUSDT")
    tz_off = int(os.getenv("TZ_OFFSET", "8"))
    compact = args.compact or env_flag("COMPACT")
    dry = args.dry_run or env_flag("DRY_RUN") or args.mock

    print(f"[bot] 标的={symbol}  模式={'单条速报' if compact else '完整日报'}"
          f"  mock={args.mock}  dry_run={dry}")

    # ---- 1. 取数 ----
    if args.mock:
        from mock_data import load_mock
        bg, bn = load_mock()
        print("[bot] 使用内置模拟数据 (--mock, 与真实行情无关)")
    else:
        from exchanges import fetch_binance, fetch_bitget
        print("[bot] 抓取 Bitget 主数据源 …")
        bg = fetch_bitget(symbol)
        print(f"[bot] Bitget OK: last={bg['ticker']['last']:.1f}"
              f"  日K={len(bg['d1'])}根  4H={len(bg['h4'])}根"
              f"  盘口={'有' if bg.get('book') else '无(已降级)'}")
        print("[bot] 抓取 币安 辅助验证源 …")
        bn = fetch_binance(symbol)
        if bn.get("error"):
            print(f"[bot] 币安不可用({bn['error']}): {str(bn.get('msg', ''))[:120]}"
                  " → 本期降级为 Bitget 单源")
        else:
            print(f"[bot] 币安 OK: last={bn['last']:.1f}")

    # ---- 2. 分析 ----
    from analysis import analyze
    a = analyze(bg, bn)
    lv = a["levels"]
    print("[bot] 4H关键位  压力:", [x["price"] for x in lv["res"]],
          " 支撑:", [x["price"] for x in lv["sup"]])

    # ---- 3. 生成推文 ----
    from report import build_compact, build_full, weighted_len
    now_local = datetime.now(timezone.utc) + timedelta(hours=tz_off)
    if compact:
        tweets = [build_compact(a, now_local, tz_off)]
    else:
        tweets = build_full(a, now_local, tz_off, long_post=env_flag("LONG_POSTS"))

    print("\n=============== 生成的推文 ===============")
    for i, t in enumerate(tweets, 1):
        print(f"\n--- 第 {i}/{len(tweets)} 条 · 加权字数 {weighted_len(t)}/280 ---")
        print(t)
    print("\n==========================================")

    out = os.getenv("REPORT_FILE", "last_report.txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n\n----8<----\n\n".join(tweets))
    print(f"[bot] 报告已保存: {out}")

    # ---- 4. 发布 ----
    keys = [os.getenv(k) for k in ("X_API_KEY", "X_API_SECRET",
                                   "X_ACCESS_TOKEN", "X_ACCESS_TOKEN_SECRET")]
    if dry:
        print("[bot] dry-run: 跳过发布 ✅")
        return
    if not all(keys):
        print("[bot] 未配置完整的 X_* 密钥 → 按 dry-run 处理 (配置方法见 README)")
        return
    from poster import post_thread
    ids = post_thread(tweets, *keys)
    print(f"[bot] 发布成功 ✅ 推文ID: {ids}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print(f"[bot] 失败 ❌ {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
