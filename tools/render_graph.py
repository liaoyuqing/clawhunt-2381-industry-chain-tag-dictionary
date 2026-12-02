"""把 data/chains.json 渲染成 Graphviz DOT。

用法：
    python tools/render_graph.py            # 写完 docs/chain-graph.dot 后调用 dot 导出 svg
    python tools/render_graph.py --dot-only # 只写 DOT，不调用 dot

节点 = 编码 + 名称；边区分上下游：
    实线蓝 = 链内上下游关系（上游 → 下游）
    虚线橙 = 跨链桥接（cross_chain_bridge）
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "data" / "chains.json"
DOT_PATH = ROOT / "docs" / "chain-graph.dot"
SVG_PATH = ROOT / "docs" / "chain-graph.svg"

LAYER_STYLE = {
    "UP": {"fillcolor": "#FDE7C8", "color": "#C8862E"},
    "MID": {"fillcolor": "#DCEAF7", "color": "#2F6DA8"},
    "DOWN": {"fillcolor": "#E2F0D9", "color": "#4A8A3A"},
}


def esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def build_dot(data: dict) -> str:
    lines: list[str] = []
    lines.append("digraph chain {")
    lines.append('  graph [rankdir=TB, splines=true, nodesep=0.28, ranksep=0.75, fontname="Microsoft YaHei", bgcolor="white", fontsize=20, label="产业链上下游关系图（共 '
                 + str(data["statistics"]["chain_count"]) + ' 条产业链 / ' + str(data["statistics"]["segment_count"]) + ' 个环节 / '
                 + str(data["statistics"]["relation_count"]) + ' 条关系边）", labelloc="t"];')
    lines.append('  node [shape=box, style="rounded,filled", fontname="Microsoft YaHei", fontsize=11, penwidth=1.4, margin="0.14,0.08"];')
    lines.append('  edge [fontname="Microsoft YaHei", fontsize=9, arrowsize=0.7];')
    lines.append("")
    lines.append('  subgraph cluster_legend { label="图例"; fontsize=12; color="#999999"; style="dashed"; node [shape=box];')
    lines.append('    legend_up [label="UP 上游", fillcolor="#FDE7C8", color="#C8862E"];')
    lines.append('    legend_mid [label="MID 中游", fillcolor="#DCEAF7", color="#2F6DA8"];')
    lines.append('    legend_down [label="DOWN 下游", fillcolor="#E2F0D9", color="#4A8A3A"];')
    lines.append('    legend_up -> legend_mid -> legend_down [color="#2F6DA8", label="上下游（链内）"];')
    lines.append('  }')
    lines.append("")
    for chain in data["chains"]:
        lines.append(f'  subgraph cluster_{chain["code"]} {{')
        lines.append(f'    label="{esc(chain["name"])}（{chain["code"]}）"; fontsize=15; color="#BBBBBB";')
        for seg in chain["segments"]:
            style = LAYER_STYLE[seg["layer"]]
            label = f'{seg["code"]}\\n{seg["name"]}'
            lines.append(f'    "{seg["code"]}" [label="{esc(label)}", fillcolor="{style["fillcolor"]}", color="{style["color"]}"];')
        lines.append("  }")
    lines.append("")
    for chain in data["chains"]:
        for seg in chain["segments"]:
            for down in seg["downstream"]:
                lines.append(f'  "{seg["code"]}" -> "{down}" [color="#2F6DA8", penwidth=1.2];')
    for bridge in data.get("cross_chain_bridge", []):
        lines.append(f'  "{bridge["from"]}" -> "{bridge["to"]}" [style=dashed, color="#D9822B", penwidth=1.4, label="跨链"];')
    lines.append("}")
    return "\n".join(lines) + "\n"


def find_dot() -> str | None:
    exe = shutil.which("dot")
    if exe:
        return exe
    for candidate in (
        Path("C:/Program Files/Graphviz/bin/dot.exe"),
        Path("C:/Program Files (x86)/Graphviz/bin/dot.exe"),
    ):
        if candidate.exists():
            return str(candidate)
    return None


def main(argv: list[str]) -> int:
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    DOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOT_PATH.write_text(build_dot(data), encoding="utf-8")
    print(f"OK wrote {DOT_PATH.relative_to(ROOT)}")
    if "--dot-only" in argv:
        return 0
    exe = find_dot()
    if not exe:
        print("ERR 未找到 Graphviz dot，可安装 Graphviz 后重跑；DOT 已生成")
        return 3
    subprocess.run([exe, "-Tsvg", str(DOT_PATH), "-o", str(SVG_PATH)], check=True)
    size = SVG_PATH.stat().st_size
    print(f"OK wrote {SVG_PATH.relative_to(ROOT)} bytes={size}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
