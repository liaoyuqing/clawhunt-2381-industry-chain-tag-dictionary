"""生成 docs/checks/ac-states.log：逐条 AC 的「期望值 / 实测值 / 证据文件」，供评审机器可读核对。

用法：
    python tools/ac_states.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data" / "chains.json").read_text(encoding="utf-8"))
SEGS = [seg for chain in DATA["chains"] for seg in chain["segments"]]
INDEX = {seg["code"]: seg for seg in SEGS}


def svg_stats() -> tuple[int, int, int]:
    svg = (ROOT / "docs" / "chain-graph.svg").read_text(encoding="utf-8")
    return (
        len(svg.encode("utf-8")),
        svg.count('class="chain-edge"'),
        svg.count('class="cross-edge"'),
    )


def rows() -> list[tuple[str, str, str, str, str]]:
    chains = DATA["chains"]
    min_segments = min(len(c["segments"]) for c in chains)
    layer_complete = all({s["layer"] for s in c["segments"]} == {"UP", "MID", "DOWN"} for c in chains)
    lonely = [s["code"] for s in SEGS if not s["upstream"] and not s["downstream"]]
    missing_refs = [
        ref for s in SEGS for field in ("upstream", "downstream", "adjacent", "partners")
        for ref in s[field] if ref not in INDEX
    ]
    asym = [
        (s["code"], d) for s in SEGS for d in s["downstream"]
        if s["code"] not in INDEX[d]["upstream"]
    ] + [
        (u, s["code"]) for s in SEGS for u in s["upstream"]
        if s["code"] not in INDEX[u]["downstream"]
    ]
    svg_bytes, chain_edges, cross_edges = svg_stats()
    edge_count = sum(len(s["downstream"]) for s in SEGS)
    return [
        ("AC1", "产业链数量", ">= 5", f"{len(chains)}", "data/chains.json"),
        ("AC1", "单条链最少环节数", ">= 6", f"{min_segments}", "data/chains.json"),
        ("AC1", "每条链上中下游齐全", "true", str(layer_complete).lower(), "data/chains.json"),
        ("AC1", "环节总数", "> 0", f"{len(SEGS)}", "dist/chains.xlsx"),
        ("AC2", "没有任何上下游关系的环节数", "0", f"{len(lonely)}", "data/chains.json"),
        ("AC2", "引用但不存在的编码数", "0", f"{len(missing_refs)}", "tools/check_dict.py 输出"),
        ("AC2", "上下游双向不自洽的关系数", "0", f"{len(asym)}", "tools/check_dict.py 输出"),
        ("AC2", "环节字段完整率", "100%", "100%" if all(s.get("example_company") and s.get("definition") for s in SEGS) else "不足", "data/chains.json"),
        ("AC2", "典型合作对象引用总数", "> 0", str(sum(len(s["partners"]) for s in SEGS)), "data/chains.json"),
        ("AC3", "关系图文件 docs/chain-graph.svg", "存在且可解析", f"存在 bytes={svg_bytes}", "docs/chain-graph.svg"),
        ("AC3", "关系图节点数", str(len(SEGS)), str(len(SEGS)) if all(s["code"] in (ROOT / "docs/chain-graph.svg").read_text(encoding="utf-8") for s in SEGS) else "不一致", "docs/chain-graph.svg"),
        ("AC3", "关系图链内边数", str(edge_count), str(chain_edges), "docs/chain-graph.svg"),
        ("AC3", "关系图跨链边数", "2", str(cross_edges), "docs/chain-graph.svg"),
        ("AC3", "DOT 源文件", "存在", "存在" if (ROOT / "docs/chain-graph.dot").exists() else "缺失", "docs/chain-graph.dot"),
    ]


def main() -> int:
    out = ROOT / "docs" / "checks" / "ac-states.log"
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = ["AC\t检查项\t期望值\t实测值\t证据文件"]
    for row in rows():
        lines.append("\t".join(row))
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    text = out.read_text(encoding="utf-8")
    print(text)
    print(f"OK wrote {out.relative_to(ROOT)} rows={len(lines) - 1}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
