#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
from connectonion import Agent
from auto_test_worker import (
    scan_project,
    run_current,
    show_todo,
    reset_todo,
)

MODEL = os.getenv("FALLBACK_MODEL", "gpt-4o-mini")

agent = Agent(
    name="dialogue-auto-test-agent",
    tools=[scan_project, run_current, show_todo, reset_todo],
    model=MODEL,
)

print("对话式自动测试 agent 已启动。")
print("有 OPENAI_API_KEY 就会走 gpt-4o-mini。")
print("示例：")
print("  扫描 D:\\9900project\\connectonion")
print("  下一项")
print("  show_todo")
print("  重新扫描 D:\\xxx")
print()

while True:
    try:
        user_msg = input("你: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\n退出。")
        break

    if not user_msg:
        continue

    # 本地直达
    if user_msg.startswith("扫描"):
        path = user_msg.replace("扫描", "", 1).strip() or "."
        print(scan_project(path))
        continue

    if user_msg in ("下一项", "next"):
        print(run_current())
        continue

    if user_msg in ("show_todo", "show"):
        print(show_todo())
        continue

    if user_msg.startswith("重新扫描"):
        path = user_msg.replace("重新扫描", "", 1).strip() or "."
        print(reset_todo(path))
        continue

    # 其他交给 agent
    resp = agent.input(user_msg)
    print(resp)
