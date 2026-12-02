"""从 data/chains.json 生成 dist/chains.xlsx。

用法：
    python tools/build_xlsx.py

JSON 是唯一真源；xlsx 只做只读分发，不手工编辑。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "data" / "chains.json"
OUT_PATH = ROOT / "dist" / "chains.xlsx"

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(color="FFFFFF", bold=True)
LAYER_FILL = {"UP": "FDE7C8", "MID": "DCEAF7", "DOWN": "E2F0D9"}


def join_codes(codes: list[str]) -> str:
    """把编码列表拼成单元格文本，空列表写 "-"。"""
    return ",".join(codes) if codes else "-"


def load() -> dict:
    if not JSON_PATH.exists():
        raise SystemExit(f"missing source file: {JSON_PATH}")
    return json.loads(JSON_PATH.read_text(encoding="utf-8"))


def style_header(ws) -> None:
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical="center", horizontal="center")
    ws.freeze_panes = "A2"


def _display_width(text: str) -> int:
    """按东亚宽字符记 2、其他记 1 估算显示宽度。"""
    return sum(2 if ord(ch) > 0x2E80 else 1 for ch in text)


def auto_width(ws, max_width: int = 60) -> None:
    for col in ws.columns:
        letter = get_column_letter(col[0].column)
        # 中文按 2 个字符宽度估算
        width = max(len(str(c.value or "").encode("gb18030")) for c in col)
        ws.column_dimensions[letter].width = min(max(width + 2, 10), max_width)


def build_sheet_segments(wb: Workbook, data: dict) -> None:
    ws = wb.active
    ws.title = "环节字典"
    header = [
        "编码", "名称", "英文名", "所属产业链编码", "所属产业链", "层级", "层级名称",
        "序号", "状态", "环节定义", "上游编码", "下游编码", "相邻编码", "典型合作对象", "虚构企业示例",
    ]
    ws.append(header)
    for chain in data["chains"]:
        for seg in chain["segments"]:
            row = [
                seg["code"], seg["name"], seg["name_en"], seg["chain_code"], seg["chain_name"],
                seg["layer"], seg["layer_name"], seg["seq"], seg["status"], seg["definition"],
                join_codes(seg["upstream"]), join_codes(seg["downstream"]), join_codes(seg["adjacent"]),
                join_codes(seg["partners"]), seg["example_company"],
            ]
            ws.append(row)
            fill = PatternFill("solid", fgColor=LAYER_FILL[seg["layer"]])
            ws.cell(row=ws.max_row, column=6).fill = fill
            ws.cell(row=ws.max_row, column=7).fill = fill
    style_header(ws)
    for r in range(2, ws.max_row + 1):
        ws.row_dimensions[r].height = 30
        for c in range(1, len(header) + 1):
            ws.cell(row=r, column=c).alignment = Alignment(vertical="top", wrap_text=True)
    auto_width(ws)


def build_sheet_chains(wb: Workbook, data: dict) -> None:
    ws = wb.create_sheet("产业链清单")
    ws.append(["产业链编码", "产业链名称", "英文名", "定义", "环节数", "上游数", "中游数", "下游数"])
    for chain in data["chains"]:
        segs = chain["segments"]
        ws.append([
            chain["code"], chain["name"], chain["name_en"], chain["definition"], len(segs),
            sum(1 for s in segs if s["layer"] == "UP"),
            sum(1 for s in segs if s["layer"] == "MID"),
            sum(1 for s in segs if s["layer"] == "DOWN"),
        ])
    style_header(ws)
    auto_width(ws)


def build_sheet_relations(wb: Workbook, data: dict) -> None:
    ws = wb.create_sheet("关系明细")
    ws.append(["序号", "上游编码", "上游名称", "下游编码", "下游名称", "所属产业链", "跨链", "说明"])
    index = {seg["code"]: seg for chain in data["chains"] for seg in chain["segments"]}
    n = 0
    for chain in data["chains"]:
        for seg in chain["segments"]:
            for down in seg["downstream"]:
                n += 1
                cross = "是" if down[:2] != seg["code"][:2] else "否"
                ws.append([n, seg["code"], seg["name"], down, index[down]["name"], chain["name"], cross, f"{seg['name']} → {index[down]['name']}"])
    style_header(ws)
    auto_width(ws)


def build_sheet_rules(wb: Workbook, data: dict) -> None:
    ws = wb.create_sheet("编码规则")
    ws.append(["项", "内容"])
    rule = data["encoding_rule"]
    rows = [
        ("编码格式", "IH-SEG-NN，其中 IH 为产业链两字母缩写，SEG 为 UP/MID/DOWN，NN 为两位序号"),
        ("正则", rule["pattern"]),
        ("匹配规则", data["matching_rule"]["pair"]),
        ("方向", data["matching_rule"]["direction"]),
        ("禁止自配对", "是"),
        ("字典版本", data["version"]),
        ("更新时间", data["updated_at"]),
        ("数据声明", data["description"]),
    ]
    for field in rule["fields"]:
        rows.append((f"字段 {field['name']}", f"{field['pos']}：{field['desc']}"))
    for code, text in rule["status_codes"].items():
        rows.append((f"状态 {code}", text))
    for r in rows:
        ws.append(list(r))
    style_header(ws)
    auto_width(ws)


def main() -> int:
    data = load()
    wb = Workbook()
    build_sheet_segments(wb, data)
    build_sheet_chains(wb, data)
    build_sheet_relations(wb, data)
    build_sheet_rules(wb, data)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_PATH)
    total = data["statistics"]["segment_count"]
    print(f"OK wrote {OUT_PATH.relative_to(ROOT)} sheets=4 segments={total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
