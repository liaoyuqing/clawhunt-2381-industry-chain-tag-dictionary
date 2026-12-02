"""字典断言测试：覆盖 AC1（覆盖度）、AC2（引用完整性）、AC3（关系图）与 xlsx 交叉核对。

运行：
    python -m pytest -v
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import check_dict  # noqa: E402

DATA = json.loads((ROOT / "data" / "chains.json").read_text(encoding="utf-8"))
SEGMENTS = [seg for chain in DATA["chains"] for seg in chain["segments"]]
INDEX = {seg["code"]: seg for seg in SEGMENTS}


def test_dataset_loads():
    assert DATA["chains"], "chains.json 没有产业链"
    assert DATA["statistics"]["segment_count"] == len(SEGMENTS)


@pytest.mark.parametrize("chain", DATA["chains"], ids=[c["code"] for c in DATA["chains"]])
def test_ac1_chain_has_at_least_six_segments(chain):
    """AC1：每条产业链不少于 6 个环节。"""
    assert len(chain["segments"]) >= 6, f"{chain['code']} 只有 {len(chain['segments'])} 个环节"


@pytest.mark.parametrize("chain", DATA["chains"], ids=[c["code"] for c in DATA["chains"]])
def test_ac1_chain_covers_all_three_layers(chain):
    """AC1：上、中、下游齐全，且每层至少 2 个环节。"""
    layers = {seg["layer"] for seg in chain["segments"]}
    assert layers == {"UP", "MID", "DOWN"}
    for layer in ("UP", "MID", "DOWN"):
        count = sum(1 for seg in chain["segments"] if seg["layer"] == layer)
        assert count >= 2, f"{chain['code']} 的 {layer} 只有 {count} 个环节"


def test_ac1_at_least_five_chains():
    assert len(DATA["chains"]) >= 5


def test_ac2_every_segment_has_upstream_or_downstream():
    """AC2：每个环节都写明上下游关系。"""
    lonely = [seg["code"] for seg in SEGMENTS if not seg["upstream"] and not seg["downstream"]]
    assert lonely == []


def test_ac2_all_referenced_codes_exist():
    """AC2：引用的编码都存在。"""
    missing = []
    for seg in SEGMENTS:
        for field in ("upstream", "downstream", "adjacent", "partners"):
            for ref in seg[field]:
                if ref not in INDEX:
                    missing.append((seg["code"], field, ref))
    assert missing == []


def test_ac2_no_self_reference():
    for seg in SEGMENTS:
        for field in ("upstream", "downstream", "adjacent", "partners"):
            assert seg["code"] not in seg[field], f"{seg['code']} 的 {field} 自指"


def test_ac2_upstream_downstream_are_reciprocal():
    """AC2：A 列 B 为下游，则 B 必须列 A 为上游；反向同理。"""
    for seg in SEGMENTS:
        for down in seg["downstream"]:
            assert seg["code"] in INDEX[down]["upstream"], f"{seg['code']} → {down} 缺少反向指认"
        for up in seg["upstream"]:
            assert seg["code"] in INDEX[up]["downstream"], f"{up} → {seg['code']} 缺少反向指认"


def test_ac2_adjacent_matches_upstream_plus_downstream():
    for seg in SEGMENTS:
        assert sorted(seg["adjacent"]) == sorted(seg["upstream"] + seg["downstream"]), seg["code"]


def test_graph_is_acyclic():
    assert not [f for f in _run_checks()], "关系图存在环或结构错误"


def test_every_segment_has_required_fields():
    for seg in SEGMENTS:
        for key in ("code", "name", "chain_code", "chain_name", "layer", "layer_name",
                    "partners", "example_company", "definition"):
            assert seg.get(key) not in (None, "", []), f"{seg['code']} 缺 {key}"
        assert seg["upstream"] or seg["downstream"], f"{seg['code']} 没有任何上下游关系"


def test_codes_follow_encoding_rule():
    pattern = re.compile(DATA["encoding_rule"]["pattern"])
    for seg in SEGMENTS:
        assert pattern.match(seg["code"]), seg["code"]
        assert seg["code"][:2] == seg["chain_code"]
        assert seg["code"].split("-")[1] == seg["layer"]
        assert seg["code"].endswith(f"-{seg['seq']:02d}")


def test_all_examples_are_fictional():
    for seg in SEGMENTS:
        assert seg["example_company"].startswith("示例企业-"), seg["code"]


def test_xlsx_matches_json():
    """xlsx 是 JSON 派生产物：行数一致且每个编码都在。"""
    path = ROOT / "dist" / "chains.xlsx"
    assert path.exists(), "缺少 dist/chains.xlsx，请先运行 tools/build_xlsx.py"
    wb = load_workbook(path, read_only=True)
    assert wb.sheetnames[:4] == ["环节字典", "产业链清单", "关系明细", "编码规则"]
    ws = wb["环节字典"]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    wb.close()
    codes = [row[0] for row in rows]
    assert len(codes) == len(SEGMENTS)
    assert set(codes) == set(INDEX)
    for row in rows:
        seg = INDEX[row[0]]
        assert row[1] == seg["name"]
        assert row[9] == seg["definition"]
        assert row[14] == seg["example_company"]


def test_xlsx_relations_sheet_edge_count():
    wb = load_workbook(ROOT / "dist" / "chains.xlsx", read_only=True)
    ws = wb["关系明细"]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    wb.close()
    assert len(rows) == DATA["statistics"]["relation_count"]
    for row in rows:
        assert row[1] in INDEX and row[3] in INDEX
        assert row[3] in INDEX[row[1]]["downstream"]


def test_ac3_svg_exists_and_contains_every_segment():
    """AC3：关系图已导出，且包含全部环节编码。"""
    svg = ROOT / "docs" / "chain-graph.svg"
    assert svg.exists(), "缺少 docs/chain-graph.svg"
    text = svg.read_text(encoding="utf-8")
    assert text.lstrip().startswith("<svg"), "SVG 文件头异常"
    for seg in SEGMENTS:
        assert seg["code"] in text, f"关系图缺少节点 {seg['code']}"
    assert "跨链" in text
    assert DATA["statistics"]["chain_count"] > 0


def test_ac3_dot_matches_json_edge_count():
    dot = (ROOT / "docs" / "chain-graph.dot").read_text(encoding="utf-8")
    edges = [line for line in dot.splitlines() if "->" in line and "legend" not in line and "跨链" not in line]
    assert len(edges) == DATA["statistics"]["relation_count"]
    for seg in SEGMENTS:
        assert f'"{seg["code"]}" [label=' in dot


def _run_checks():
    rep = check_dict.Report()
    check_dict.check_structure(rep, DATA)
    check_dict.check_coverage(rep, DATA)
    check_dict.check_references(rep, DATA)
    check_dict.check_acyclic(rep, DATA)
    check_dict.check_partners(rep, DATA)
    check_dict.check_cross_chain(rep, DATA)
    check_dict.check_examples(rep, DATA)
    check_dict.check_xlsx(rep, DATA)
    return rep.failures


def test_check_dict_full_suite_passes():
    failures = _run_checks()
    assert failures == [], failures[:10]


def test_check_dict_script_exit_code_zero():
    """check_dict.py 作为命令行工具可直接运行并返回 0。

    子进程在非交互管道下不会继承终端的 UTF-8 编码，所以显式注入 PYTHONIOENCODING，
    避免控制台默认代码页（如 GBK）写中文时解码失败。
    """
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check_dict.py")],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    assert result.returncode == 0, (result.stdout or "")[-2000:] + (result.stderr or "")[-2000:]
    assert "RESULT: PASS" in (result.stdout or "")


def test_negative_control_broken_reference_is_detected():
    """反向对照：故意把一处下游编码改错，校验必须报错（证明检查真的会变红）。"""
    broken = json.loads(json.dumps(DATA))
    seg = broken["chains"][0]["segments"][0]
    seg["downstream"] = seg["downstream"] + ["ZZ-MID-99"]
    rep = check_dict.Report()
    check_dict.check_references(rep, broken)
    assert rep.failures, "存在不存在的引用却没有报错"
    assert any("ZZ-MID-99" in f for f in rep.failures)


def test_negative_control_broken_symmetry_is_detected():
    """反向对照：只删一侧的上游指认，双向自洽检查必须报错。"""
    broken = json.loads(json.dumps(DATA))
    seg = broken["chains"][0]["segments"][1]
    victim = seg["downstream"][0]
    for candidate in broken["chains"][0]["segments"]:
        if candidate["code"] == victim:
            candidate["upstream"] = [u for u in candidate["upstream"] if u != seg["code"]]
    rep = check_dict.Report()
    check_dict.check_references(rep, broken)
    assert any("双向不自洽" in f for f in rep.failures), rep.failures


def test_negative_control_missing_chain_is_detected():
    """反向对照：删掉一条产业链后覆盖度检查必须报错。"""
    broken = json.loads(json.dumps(DATA))
    broken["chains"] = broken["chains"][:4]
    rep = check_dict.Report()
    check_dict.check_structure(rep, broken)
    assert any("产业链数不足" in f for f in rep.failures)
