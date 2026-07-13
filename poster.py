# -*- coding: utf-8 -*-
"""poster.py — 发布到 X (推特)

用 OAuth 1.0a 用户上下文调用 X API v2 的 POST /2/tweets。
多条推文自动串成楼中楼(第2条起 in_reply_to 上一条)。
tweepy 采用惰性导入: 本地 --mock/--dry-run 演练时无需安装。
"""
from __future__ import annotations

import time


def post_thread(tweets, api_key, api_secret, access_token, access_secret):
    import tweepy  # 惰性导入

    client = tweepy.Client(
        consumer_key=api_key,
        consumer_secret=api_secret,
        access_token=access_token,
        access_token_secret=access_secret,
    )
    ids, prev = [], None
    for i, text in enumerate(tweets, 1):
        kwargs = {"in_reply_to_tweet_id": prev} if prev else {}
        try:
            resp = client.create_tweet(text=text, **kwargs)
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(
                f"第{i}/{len(tweets)}条发布失败: {e}\n"
                "排查提示:\n"
                "  ① App 权限须为 Read and Write, 且修改权限后必须重新生成 "
                "Access Token & Secret;\n"
                "  ② 2026 年起 X API 按量计费, 需先在 developer.x.com 开发者"
                "后台购买少量额度(本机器人每天约 $0.02~0.05);\n"
                "  ③ 若开启了 LONG_POSTS=1, 账号需具备长文发帖权限, 否则请"
                "关闭该项改用自动分楼。"
            ) from e
        tid = resp.data["id"]
        ids.append(tid)
        prev = tid
        if i < len(tweets):
            time.sleep(2)  # 楼层间稍作间隔, 避免触发限速
    return ids
