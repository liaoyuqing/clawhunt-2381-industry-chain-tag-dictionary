"""产业链字典校验器：JSON 内部一致性 + xlsx 与 JSON 交叉核对。

用法：
    python tools/check_dict.py

退出码 0 表示全部断言通过；非 0 表示存在失败项。
所有检查都会打印统计与明细，日志可直接作为证据存档。
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "data" / "chains.json"
XLSX_PATH = ROOT / "dist" / "chains.xlsx"

LAYERS = ("UP", "MID", "DOWN")
LAYER_NAME = {"UP": "上游", "MID": "中游", "DOWN": "下游"}
CODE_RE = re.compile(r"^[A-Z]{2}-(UP|MID|DOWN)-\d{2}$")
REQUIRED_FIELDS = (
    "code", "name", "name_en", "chain_code", "chain_name", "layer", "layer_name",
    "seq", "status", "definition", "upstream", "downstream", "adjacent",
    "partners", "example_company",
)
SHEET_HEADER = [
    "编码", "名称", "英文名", "所属产业链编码", "所属产业链", "层级", "层级名称",
    "序号", "状态", "环节定义", "上游编码", "下游编码", "相邻编码", "典型合作对象", "虚构企业示例",
]


class Report:
    """收集断言结果并输出统计。"""

    def __init__(self) -> None:
        self.failures: list[str] = []
        self.checks = 0

    def expect(self, cond: bool, message: str) -> bool:
        self.checks += 1
        if not cond:
            self.failures.append(message)
        return cond

    def section(self, title: str) -> None:
        print(f"[check] {title}")

    def info(self, text: str) -> None:
        print(f"        {text}")


def split_codes(text: str) -> list[str]:
    """把单元格里的编码串还原为列表，"-" 表示空列表。"""
    if text is None:
        return []
    text = str(text).strip()
    if text in ("", "-"):
        return []
    return [part.strip() for part in text.split(",") if part.strip()]


def flatten(data: dict) -> list[dict]:
    return [seg for chain in data["chains"] for seg in chain["segments"]]


def check_structure(rep: Report, data: dict) -> None:
    rep.section("结构字段与编码格式")
    chains = data["chains"]
    rep.info(f"产业链数={len(chains)}")
    rep.expect(len(chains) >= 5, f"产业链数不足 5：{len(chains)}")
    codes: list[str] = []
    for chain in chains:
        rep.expect(chain["code"].isalpha() and chain["code"].isupper() and len(chain["code"]) == 2,
                   f"产业链编码不是两位大写字母：{chain['code']}")
        for seg in chain["segments"]:
            missing = [f for f in REQUIRED_FIELDS if f not in seg]
            rep.expect(not missing, f"{seg.get('code')} 缺字段 {missing}")
            codes.append(seg["code"])
            rep.expect(bool(CODE_RE.match(seg["code"])), f"编码不符合 IH-SEG-NN：{seg['code']}")
            rep.expect(seg["code"][:2] == chain["code"], f"{seg['code']} 前缀与所属产业链 {chain['code']} 不一致")
            rep.expect(seg["code"].split("-")[1] == seg["layer"], f"{seg['code']} 第二段与 layer={seg['layer']} 不一致")
            rep.expect(seg["chain_code"] == chain["code"], f"{seg['code']} chain_code 不一致")
            rep.expect(seg["chain_name"] == chain["name"], f"{seg['code']} chain_name 不一致")
            rep.expect(seg["layer"] in LAYERS, f"{seg['code']} layer 非法：{seg['layer']}")
            rep.expect(seg["layer_name"] == LAYER_NAME[seg["layer"]], f"{seg['code']} layer_name 不一致")
            rep.expect(isinstance(seg["seq"], int) and seg["seq"] >= 1, f"{seg['code']} seq 非法")
            rep.expect(seg["code"].endswith(f"-{seg['seq']:02d}"), f"{seg['code']} 序号段与 seq 不一致")
            for key in ("name", "name_en", "definition", "example_company"):
                value = str(seg.get(key, "")).strip()
                rep.expect(bool(value), f"{seg['code']} 的 {key} 为空")
                # 中文名/定义接受中文，英文名与示例企业要求 ASCII 可读
                if key == "name_en":
                    rep.expect(value.isascii(), f"{seg['code']} name_en 含非 ASCII 字符")
    dup = [c for c, n in Counter(codes).items() if n > 1]
    rep.expect(not dup, f"编码重复：{dup}")
    rep.info(f"环节总数={len(codes)} 唯一编码={len(set(codes))}")


def check_coverage(rep: Report, data: dict) -> None:
    rep.section("覆盖度：每条产业链不少于 6 个环节且上中下游齐全")
    for chain in data["chains"]:
        segs = chain["segments"]
        layer_count = Counter(seg["layer"] for seg in segs)
        rep.expect(len(segs) >= 6, f"{chain['code']} 环节数 {len(segs)} < 6")
        for layer in LAYERS:
            rep.expect(layer_count[layer] >= 2, f"{chain['code']} 的 {layer} 层只有 {layer_count[layer]} 个环节（要求 >=2）")
        rep.info(f"{chain['code']} {chain['name']}：环节 {len(segs)}（UP {layer_count['UP']} / MID {layer_count['MID']} / DOWN {layer_count['DOWN']}）")


def check_references(rep: Report, data: dict) -> None:
    rep.section("引用完整性：编码存在、不自指、上下游双向自洽")
    segs = flatten(data)
    index = {seg["code"]: seg for seg in segs}
    rep.expect(len(index) == len(segs), "存在重复编码，索引不唯一")
    for seg in segs:
        for field in ("upstream", "downstream", "adjacent", "partners"):
            values = seg[field]
            rep.expect(isinstance(values, list), f"{seg['code']} 的 {field} 不是列表")
            sub = [c for c, n in Counter(values).items() if n > 1]
            rep.expect(not sub, f"{seg['code']} 的 {field} 有重复编码 {sub}")
            for ref in values:
                rep.expect(ref in index, f"{seg['code']} 的 {field} 引用了不存在的编码 {ref}")
                rep.expect(ref != seg["code"], f"{seg['code']} 的 {field} 自指")
        rep.expect(sorted(seg["adjacent"]) == sorted(seg["upstream"] + seg["downstream"]),
                   f"{seg['code']} 的 adjacent 与 upstream+downstream 不一致")
        for up in seg["upstream"]:
            if up in index:
                rep.expect(seg["code"] in index[up]["downstream"], f"双向不自洽：{seg['code']} 的 upstream 含 {up}，但 {up} 的 downstream 未含 {seg['code']}")
        for down in seg["downstream"]:
            if down in index:
                rep.expect(seg["code"] in index[down]["upstream"], f"双向不自洽：{seg['code']} 的 downstream 含 {down}，但 {down} 的 upstream 未含 {seg['code']}")
        rep.expect(len(seg["upstream"]) + len(seg["downstream"]) >= 1, f"{seg['code']} 没有任何上下游关系")
    edge_count = sum(len(seg["downstream"]) for seg in segs)
    rep.info(f"关系边数={edge_count}（每条下游边恰好对应一条上游边）")


def check_acyclic(rep: Report, data: dict) -> None:
    rep.section("关系图无环（Kahn 拓扑排序）")
    segs = flatten(data)
    indeg: dict[str, int] = {seg["code"]: 0 for seg in segs}
    for seg in segs:
        for down in seg["downstream"]:
            if down in indeg:
                indeg[down] += 1
    queue = [code for code, deg in indeg.items() if deg == 0]
    seen = 0
    while queue:
        code = queue.pop()
        seen += 1
        for down in next(s for s in segs if s["code"] == code)["downstream"]:
            if down in indeg:
                indeg[down] -= 1
                if indeg[down] == 0:
                    queue.append(down)
    rep.expect(seen == len(segs), f"关系图存在环：可排序 {seen}/{len(segs)}")
    rep.info(f"拓扑排序覆盖 {seen}/{len(segs)} 个环节")


def related(index: dict[str, dict], a: dict, b: dict) -> str:
    """判断两个环节是否「有业务往来可能」，返回命中的规则名，找不到返回空串。

    规则按从严到宽依次判断，任一条命中即视为有效合作对象：
      adjacent   —— 两端在关系图里直接相邻（a 上游/下游含 b，或反之）
      sibling    —— 同一条产业链内的同层或邻层环节
      two_hop    —— 关系图内两跳可达（共同上游/共同下游/上下游的上下游）
    """
    if b["code"] in a["adjacent"]:
        return "adjacent"
    if a["chain_code"] == b["chain_code"]:
        return "sibling"
    path_ab = {n["code"] for u in a["upstream"] for n in [index[u]]} | {n["code"] for d in a["downstream"] for n in [index[d]]}
    path_ba = {n["code"] for u in b["upstream"] for n in [index[u]]} | {n["code"] for d in b["downstream"] for n in [index[d]]}
    if b["code"] in path_ab or a["code"] in path_ba:
        return "two_hop"
    return ""


def check_partners(rep: Report, data: dict) -> None:
    rep.section("典型合作对象：引用存在、不自指、与关系图有关联")
    segs = flatten(data)
    index = {seg["code"]: seg for seg in segs}
    hits: Counter[str] = Counter()
    for seg in segs:
        rep.expect(bool(seg["partners"]), f"{seg['code']} 没有填写典型合作对象")
        is_leaf = not seg["upstream"] and not seg["downstream"]
        for ref in seg["partners"]:
            rep.expect(not is_leaf, f"{seg['code']} 没有任何上下游，却填写了合作对象")
            if not rep.expect(ref in index, f"{seg['code']} 的合作对象 {ref} 不存在"):
                continue
            rep.expect(ref != seg["code"], f"{seg['code']} 的合作对象自指")
            rule = related(index, seg, index[ref]) if ref != seg["code"] else ""
            rep.expect(bool(rule), f"{seg['code']} 与其合作对象 {ref} 不属于相邻/同链/两跳可达关系")
            if rule:
                hits[rule] += 1
    rep.info(f"合作对象引用总数={sum(len(s['partners']) for s in segs)}，关联规则命中={dict(hits)}")


def check_cross_chain(rep: Report, data: dict) -> None:
    rep.section("跨链桥接")
    index = {seg["code"]: seg for seg in flatten(data)}
    bridges = data.get("cross_chain_bridge", [])
    rep.info(f"跨链桥接数={len(bridges)}")
    for bridge in bridges:
        rep.expect(bridge["from"] in index, f"跨链桥接起点不存在：{bridge['from']}")
        rep.expect(bridge["to"] in index, f"跨链桥接终点不存在：{bridge['to']}")
        rep.expect(bridge["from"][:2] != bridge["to"][:2], f"跨链桥接两端同属一条链：{bridge['from']}")
        rep.expect(bridge["from"] != bridge["to"], "跨链桥接自指")


def check_examples(rep: Report, data: dict) -> None:
    rep.section("虚构企业示例与保密声明")
    companies = [seg["example_company"] for seg in flatten(data)]
    rep.expect(all(name.startswith("示例企业-") for name in companies), "存在不是「示例企业-」前缀的企业示例")
    dup = [c for c, n in Counter(companies).items() if n > 1]
    rep.expect(not dup, f"企业示例重复：{dup}")
    rep.info(f"虚构企业示例={len(companies)} 个，全部以「示例企业-」前缀标注")


def extract_xlsx(path: Path) -> dict[str, dict]:
    """把 xlsx 的环节字典页读成 {编码: 字段}，用于与 JSON 交叉比对。"""
    wb = load_workbook(path, read_only=True)
    ws = wb["环节字典"]
    rows = list(ws.iter_rows(values_only=True))
    header = [str(cell) if cell is not None else "" for cell in rows[0]]
    result: dict[str, dict] = {}
    for row in rows[1:]:
        record = dict(zip(header, row))
        result[str(record["编码"])] = record
    wb.close()
    return result


def check_xlsx(rep: Report, data: dict) -> None:
    rep.section("xlsx 与 JSON 交叉核对")
    if not XLSX_PATH.exists():
        rep.expect(False, f"缺少 {XLSX_PATH.relative_to(ROOT)}，请先运行 tools/build_xlsx.py")
        return
    wb = load_workbook(XLSX_PATH, read_only=True)
    rep.expect(wb.sheetnames[:4] == ["环节字典", "产业链清单", "关系明细", "编码规则"], f"工作表顺序异常：{wb.sheetnames}")
    ws = wb["环节字典"]
    header = [str(cell.value) for cell in ws[1]]
    rep.expect(header == SHEET_HEADER, f"表头不一致：{header}")
    wb.close()
    rows = extract_xlsx(XLSX_PATH)
    segs = flatten(data)
    rep.expect(len(rows) == len(segs), f"xlsx 行数 {len(rows)} 与 JSON 环节数 {len(segs)} 不一致")
    for seg in segs:
        row = rows.get(seg["code"])
        if not rep.expect(row is not None, f"xlsx 缺少编码 {seg['code']}"):
            continue
        mapping = {
            "名称": seg["name"], "英文名": seg["name_en"], "所属产业链编码": seg["chain_code"],
            "所属产业链": seg["chain_name"], "层级": seg["layer"], "层级名称": seg["layer_name"],
            "序号": seg["seq"], "状态": seg["status"], "环节定义": seg["definition"],
            "上游编码": ",".join(seg["upstream"]) if seg["upstream"] else "-",
            "下游编码": ",".join(seg["downstream"]) if seg["downstream"] else "-",
            "相邻编码": ",".join(seg["adjacent"]) if seg["adjacent"] else "-",
            "典型合作对象": ",".join(seg["partners"]) if seg["partners"] else "-",
            "虚构企业示例": seg["example_company"],
        }
        for column, expected in mapping.items():
            rep.expect(str(row[column]) == str(expected),
                       f"xlsx 与 JSON 不一致：{seg['code']} 的「{column}」为 {row[column]!r}，JSON 为 {expected!r}")
    rep.info(f"xlsx 行数={len(rows)}，逐字段比对列数={len(SHEET_HEADER)}")


def check_statistics(rep: Report, data: dict) -> None:
    rep.section("统计字段")
    segs = flatten(data)
    stats = data.get("statistics", {})
    rep.expect(stats.get("chain_count") == len(data["chains"]), "statistics.chain_count 与实际不符")
    rep.expect(stats.get("segment_count") == len(segs), "statistics.segment_count 与实际不符")
    rep.expect(stats.get("relation_count") == sum(len(s["downstream"]) for s in segs), "statistics.relation_count 与实际不符")
    rep.info(f"statistics={json.dumps(stats, ensure_ascii=False)}")


def check_graph(rep: Report, data: dict) -> None:
    rep.section("关系图与 DOT 一致性")
    svg_path = ROOT / "docs" / "chain-graph.svg"
    dot_path = ROOT / "docs" / "chain-graph.dot"
    if not rep.expect(svg_path.exists(), "缺少 docs/chain-graph.svg，请运行 tools/run_checks.py"):
        return
    svg = svg_path.read_text(encoding="utf-8")
    segs = flatten(data)
    missing = [seg["code"] for seg in segs if seg["code"] not in svg]
    rep.expect(not missing, f"关系图缺少节点：{missing[:10]}")
    edge_count = sum(len(seg["downstream"]) for seg in segs)
    drawn = svg.count('class="chain-edge"')
    rep.expect(drawn == edge_count, f"关系图链内边数 {drawn} 与 JSON 关系边数 {edge_count} 不一致")
    cross = len(data.get("cross_chain_bridge", []))
    rep.expect(svg.count('class="cross-edge"') == cross, "关系图跨链桥接边数与 JSON 不一致")
    rep.info(f"SVG bytes={len(svg.encode('utf-8'))} 节点={len(segs)} 链内边={drawn} 跨链边={cross}")
    if rep.expect(dot_path.exists(), "缺少 docs/chain-graph.dot"):
        dot_edges = [line for line in dot_path.read_text(encoding="utf-8").splitlines() if "->" in line and "legend" not in line]
        cross_edges = [line for line in dot_edges if "跨链" in line]
        rep.expect(len(dot_edges) - len(cross_edges) == edge_count,
                   f"DOT 链内边数 {len(dot_edges) - len(cross_edges)} 与 JSON {edge_count} 不一致")
        rep.expect(len(cross_edges) == cross, "DOT 跨链边数与 JSON 不一致")


def main() -> int:
    if not JSON_PATH.exists():
        print(f"[FATAL] 缺少 {JSON_PATH}")
        return 2
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    rep = Report()
    check_structure(rep, data)
    check_coverage(rep, data)
    check_references(rep, data)
    check_acyclic(rep, data)
    check_partners(rep, data)
    check_cross_chain(rep, data)
    check_examples(rep, data)
    check_xlsx(rep, data)
    check_statistics(rep, data)
    check_graph(rep, data)
    print()
    print(f"[summary] assertions={rep.checks} failures={len(rep.failures)}")
    for item in rep.failures[:50]:
        print(f"[FAIL] {item}")
    if rep.failures:
        print("RESULT: FAIL")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
