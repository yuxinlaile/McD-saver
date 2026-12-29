#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MCP 工具清单契约快照与漂移检测（零第三方依赖）。

麦当劳官方 MCP Server 的 tools/list 是本项目的外部契约。本脚本把基线工具名固定在
``fixtures/mcp_tools_baseline.json``，对比线上导出的 tools/list 响应，发现新增/移除
工具时返回退出码 1，方便 CI 或定时巡检及早发现接口漂移。

用法::

    python scripts/mcp_contract.py show                       # 显示基线摘要
    python scripts/mcp_contract.py diff --from tools.json     # 对比线上响应（JSON 文件）
    python scripts/mcp_contract.py diff --from tools.json --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List

from console import ensure_utf8_stdio

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASELINE = ROOT / "fixtures" / "mcp_tools_baseline.json"


def tool_names_from_response(data: Any) -> List[str]:
    """从 tools/list 响应（或裸列表）提取工具名，去重后排序。"""
    if isinstance(data, dict):
        result = data.get("result", data)
        tools = result.get("tools", []) if isinstance(result, dict) else []
    elif isinstance(data, list):
        tools = data
    else:
        tools = []
    names = {t.get("name") for t in tools if isinstance(t, dict) and t.get("name")}
    return sorted(names)


def load_baseline(path: Path = DEFAULT_BASELINE) -> List[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("tools"), list):
        return sorted(set(data["tools"]))
    if isinstance(data, list):
        return sorted(set(data))
    raise ValueError("基线格式不支持：应为含 tools 列表的对象或裸列表")


def diff_contract(baseline: Iterable[str], current: Iterable[str]) -> Dict[str, List[str]]:
    """返回新增、移除与共同工具（均排序）。"""
    b, c = set(baseline), set(current)
    return {
        "added": sorted(c - b),
        "removed": sorted(b - c),
        "common": sorted(b & c),
    }


def main(argv: List[str] | None = None) -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="MCP 工具清单契约漂移检测")
    parser.add_argument("action", choices=("show", "diff"), help="show 显示基线；diff 对比线上响应")
    parser.add_argument("--from", dest="source", help="tools/list 响应 JSON 文件路径")
    parser.add_argument("--baseline", default=str(DEFAULT_BASELINE), help="基线 JSON 路径")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    args = parser.parse_args(argv)

    baseline = load_baseline(Path(args.baseline))
    if args.action == "show":
        if args.json:
            print(json.dumps({"toolCount": len(baseline), "tools": baseline}, ensure_ascii=False))
        else:
            print("基线工具数：{0}".format(len(baseline)))
            for name in baseline:
                print("  - {0}".format(name))
        return 0

    if not args.source:
        parser.error("diff 需要 --from <tools/list 响应 JSON>")
    data = json.loads(Path(args.source).read_text(encoding="utf-8-sig"))
    current = tool_names_from_response(data)
    result = diff_contract(baseline, current)
    result["baselineCount"] = len(baseline)
    result["currentCount"] = len(current)
    drift = bool(result["added"] or result["removed"])
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("基线 {0} 个，当前 {1} 个；新增 {2}，移除 {3}".format(
            result["baselineCount"], result["currentCount"],
            len(result["added"]), len(result["removed"])))
        for name in result["added"]:
            print("  + {0}".format(name))
        for name in result["removed"]:
            print("  - {0}".format(name))
    return 1 if drift else 0


if __name__ == "__main__":
    sys.exit(main())
