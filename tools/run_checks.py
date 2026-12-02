"""一键生成证据：结构校验 + 关系图 + 测试日志。

用法：
    python tools/run_checks.py

步骤顺序与失败语义：
    1. build-xlsx   由 JSON 重建 dist/chains.xlsx
    2. render-graph 导出 DOT；本机有 Graphviz 时再导出 SVG。没装 Graphviz 时以退出码 3 结束，
                    这是**已降级**而不是失败（DOT 已生成，SVG 交给下一步）
    3. svg-fallback 内置纯 Python 渲染器导出 SVG（无 Graphviz 时由它产出关系图）
    4. check-dict   全量断言（含 SVG/DOT 与 JSON 的一致性），日志 docs/checks/check-dict.log
    5. pytest       python -m pytest -v，日志 docs/checks/pytest.log
    6. ac-states    逐条 AC 的期望/实测/证据表，日志 docs/checks/ac-states.log

汇总口径：任何一步返回非零都进 failed[]（只有 render-graph 的降级码 3 记入 degraded[]），
failed[] 非空即整体退出码 1。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ROOT / "docs" / "checks"

# 没有 Graphviz 时 render_graph.py 的返回码：DOT 已写、SVG 交给 svg_fallback
DEGRADED_CODES = {"render-graph": 3}

STEPS = [
    ("build-xlsx", [sys.executable, "tools/build_xlsx.py"], "build-xlsx.log"),
    ("render-graph", [sys.executable, "tools/render_graph.py"], "render-graph.log"),
    ("svg-fallback", [sys.executable, "tools/svg_fallback.py"], "svg-fallback.log"),
    ("check-dict", [sys.executable, "tools/check_dict.py"], "check-dict.log"),
    ("pytest", [sys.executable, "-m", "pytest", "-v"], "pytest.log"),
    ("ac-states", [sys.executable, "tools/ac_states.py"], "ac-states.log"),
]


def main() -> int:
    CHECKS.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONWARNINGS="ignore")
    results: list[tuple[str, int]] = []
    for name, cmd, log_name in STEPS:
        completed = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=env)
        body = (completed.stdout or "") + (completed.stderr or "")
        header = f"# step={name} exit={completed.returncode} cmd={' '.join(cmd)}\n"
        (CHECKS / log_name).write_text(header + body, encoding="utf-8")
        results.append((name, completed.returncode))
        tag = "" if completed.returncode == 0 else " (degraded)" if DEGRADED_CODES.get(name) == completed.returncode else " (FAILED)"
        print(f"[run] {name:<14} exit={completed.returncode}{tag} log=docs/checks/{log_name}")

    failed = [name for name, code in results if code != 0 and DEGRADED_CODES.get(name) != code]
    degraded = [name for name, code in results if code != 0 and DEGRADED_CODES.get(name) == code]
    svg_ok = (ROOT / "docs" / "chain-graph.svg").exists()
    print(f"[summary] steps={len(results)} failed={failed} degraded={degraded} svg={'present' if svg_ok else 'missing'}")
    if degraded and not svg_ok:
        print("[FAIL] render-graph 已降级，但 svg-fallback 也没有产出 docs/chain-graph.svg")
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
