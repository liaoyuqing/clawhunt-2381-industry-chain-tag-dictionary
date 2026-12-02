"""纯 Python 的 Graphviz 渲染器：把 docs/chain-graph.dot 画成 docs/chain-graph.svg。

本机没有 Graphviz 可执行文件时，用这个脚本产出与 DOT 语义一致的 SVG（节点、链内边、跨链桥接边、图例），
保证仓库里始终有一份可直接打开的关系图。若安装了 Graphviz，优先用 tools/render_graph.py 的 dot 输出。

用法：
    python tools/svg_fallback.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "data" / "chains.json"
SVG_PATH = ROOT / "docs" / "chain-graph.svg"

LAYER_FILL = {"UP": "#FDE7C8", "MID": "#DCEAF7", "DOWN": "#E2F0D9"}
LAYER_STROKE = {"UP": "#C8862E", "MID": "#2F6DA8", "DOWN": "#4A8A3A"}
LAYER_ORDER = ("UP", "MID", "DOWN")
PANEL_TOP = 88
NODE_W, NODE_H, GAP_X, GAP_Y = 186, 48, 18, 14
PANEL_GAP = 20
ROW_LABEL_H = 20


def layout(data: dict) -> dict:
    """每条链一个面板：行 = 层级（UP/MID/DOWN），列 = 该层内序号。"""
    panels = []
    x = 40
    for chain in data["chains"]:
        by_layer = {layer: [s for s in chain["segments"] if s["layer"] == layer] for layer in LAYER_ORDER}
        cols = max(len(v) for v in by_layer.values())
        w = cols * NODE_W + (cols - 1) * GAP_X + 32
        h = len(LAYER_ORDER) * (NODE_H + GAP_Y) + (len(LAYER_ORDER) - 1) * ROW_LABEL_H + 26
        pos = {}
        for row, layer in enumerate(LAYER_ORDER):
            for col, seg in enumerate(by_layer[layer]):
                nx = x + 20 + col * (NODE_W + GAP_X)
                ny = PANEL_TOP + 30 + row * (NODE_H + GAP_Y + ROW_LABEL_H)
                pos[seg["code"]] = (nx, ny)
        panels.append({"chain": chain, "x": x, "w": w, "h": h, "pos": pos})
        x += w + PANEL_GAP
    return {"panels": panels, "width": x + 10}


def escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render(data: dict, view: dict) -> str:
    panels = view["panels"]
    width = view["width"]
    height = PANEL_TOP + max(p["h"] for p in panels) + 34
    out: list[str] = []
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif">')
    out.append('  <defs>')
    out.append('    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">')
    out.append('      <path d="M 0 0 L 10 5 L 0 10 z" fill="#2F6DA8"/>')
    out.append('    </marker>')
    out.append('    <marker id="arrowCross" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">')
    out.append('      <path d="M 0 0 L 10 5 L 0 10 z" fill="#D9822B"/>')
    out.append('    </marker>')
    out.append('  </defs>')
    out.append(f'  <rect x="0" y="0" width="{width}" height="{height}" fill="#FFFFFF"/>')
    stats = data["statistics"]
    title = f'产业链上下游关系图（{stats["chain_count"]} 条产业链 / {stats["segment_count"]} 个环节 / {stats["relation_count"]} 条关系边）'
    out.append(f'  <text x="{width/2:.0f}" y="30" text-anchor="middle" font-size="20" font-weight="bold" fill="#1F2D3D">{escape(title)}</text>')
    legend_y = 52
    for i, layer in enumerate(LAYER_ORDER):
        lx = 40 + i * 150
        out.append(f'  <rect x="{lx}" y="{legend_y}" width="22" height="14" rx="4" fill="{LAYER_FILL[layer]}" stroke="{LAYER_STROKE[layer]}" stroke-width="1.4"/>')
        out.append(f'  <text x="{lx+30}" y="{legend_y+12}" font-size="12" fill="#333333">{layer}</text>')
    out.append(f'  <line class="legend" x1="{40+3*150+10}" y1="{legend_y+7}" x2="{40+3*150+60}" y2="{legend_y+7}" stroke="#2F6DA8" stroke-width="1.2" marker-end="url(#arrow)"/>')
    out.append(f'  <text x="{40+3*150+68}" y="{legend_y+12}" font-size="12" fill="#333333">链内上下游（上游 → 下游）</text>')
    out.append(f'  <line class="legend" x1="{40+3*150+250}" y1="{legend_y+7}" x2="{40+3*150+300}" y2="{legend_y+7}" stroke="#D9822B" stroke-width="1.6" stroke-dasharray="6 4" marker-end="url(#arrowCross)"/>')
    out.append(f'  <text x="{40+3*150+308}" y="{legend_y+12}" font-size="12" fill="#333333">跨链桥接</text>')

    # 面板
    for panel in panels:
        chain = panel["chain"]
        out.append(f'  <rect x="{panel["x"]}" y="{PANEL_TOP}" width="{panel["w"]}" height="{panel["h"]}" rx="10" fill="none" stroke="#BBBBBB" stroke-dasharray="5 4"/>')
        out.append(f'  <text x="{panel["x"]+14}" y="{PANEL_TOP+19}" font-size="14" font-weight="bold" fill="#1F2D3D">{escape(chain["name"])}（{chain["code"]}）</text>')
        for row, layer in enumerate(LAYER_ORDER):
            label = {"UP": "上游", "MID": "中游", "DOWN": "下游"}[layer]
            ly = PANEL_TOP + 30 + row * (NODE_H + GAP_Y + ROW_LABEL_H) - 5
            out.append(f'  <text x="{panel["x"]+12}" y="{ly}" font-size="10" fill="#8A8A8A">—— {label} {layer}</text>')

    # 边（先画边，节点覆盖其上）
    all_pos = {}
    for panel in panels:
        all_pos.update(panel["pos"])
    for panel in panels:
        for seg in panel["chain"]["segments"]:
            x1, y1 = all_pos[seg["code"]]
            for down in seg["downstream"]:
                x2, y2 = all_pos[down]
                if x1 == x2:
                    sx, sy, ex, ey = x1 + NODE_W / 2, y1 + NODE_H, x2 + NODE_W / 2, y2
                else:
                    sx, sy, ex, ey = x1 + NODE_W / 2, y1 + NODE_H / 2, x2 + NODE_W / 2, y2 + NODE_H / 2
                    # 用曲线避免穿过节点
                    mx = (sx + ex) / 2
                    my = (sy + ey) / 2 + (30 if x1 < x2 else -30)
                    out.append(f'  <path class="chain-edge" d="M {sx:.0f} {sy:.0f} Q {mx:.0f} {my:.0f} {ex:.0f} {ey:.0f}" fill="none" stroke="#2F6DA8" stroke-width="1.2" marker-end="url(#arrow)"/>')
                    continue
                out.append(f'  <line class="chain-edge" x1="{sx:.0f}" y1="{sy:.0f}" x2="{ex:.0f}" y2="{ey:.0f}" stroke="#2F6DA8" stroke-width="1.2" marker-end="url(#arrow)"/>')
    for bridge in data.get("cross_chain_bridge", []):
        x1, y1 = all_pos[bridge["from"]]
        x2, y2 = all_pos[bridge["to"]]
        sx, sy = x1 + (NODE_W if x2 > x1 else 0), y1 + NODE_H / 2
        ex, ey = x2 + (0 if x2 > x1 else NODE_W), y2 + NODE_H / 2
        mx = (sx + ex) / 2
        out.append(f'  <path class="cross-edge" d="M {sx:.0f} {sy:.0f} C {mx:.0f} {sy-40:.0f} {mx:.0f} {ey-40:.0f} {ex:.0f} {ey:.0f}" fill="none" stroke="#D9822B" stroke-width="1.6" stroke-dasharray="6 4" marker-end="url(#arrowCross)"/>')

    # 节点
    for panel in panels:
        for seg in panel["chain"]["segments"]:
            x, y = panel["pos"][seg["code"]]
            out.append(f'  <g><rect x="{x}" y="{y}" width="{NODE_W}" height="{NODE_H}" rx="8" fill="{LAYER_FILL[seg["layer"]]}" stroke="{LAYER_STROKE[seg["layer"]]}" stroke-width="1.4"/>')
            out.append(f'    <text x="{x+NODE_W/2:.0f}" y="{y+19}" text-anchor="middle" font-size="12" font-weight="bold" fill="#1F2D3D">{escape(seg["code"])}</text>')
            out.append(f'    <text x="{x+NODE_W/2:.0f}" y="{y+37}" text-anchor="middle" font-size="12" fill="#333333">{escape(seg["name"])}</text></g>')
    out.append('</svg>')
    return "\n".join(out) + "\n"


def main() -> int:
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    view = layout(data)
    SVG_PATH.write_text(render(data, view), encoding="utf-8")
    print(f"OK wrote {SVG_PATH.relative_to(ROOT)} bytes={SVG_PATH.stat().st_size}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
