"""一键生成证据：结构校验 + 关系图 + 测试日志。

用法：
    python tools/run_checks.py

会依次执行：
    1. tools/build_xlsx.py        —— 由 JSON 重建 dist/chains.xlsx
    2. tools/render_graph.py      —— 导出 DOT；本机有 Graphviz 时再导出 SVG
    3. tools/svg_fallback.py      —— 无 Graphviz 时用内置渲染器导出 SVG
    4. tools/check_dict.py        —— 全量断言（含 SVG/DOT 一致性），日志写 docs/checks/check-dict.log
    5. python -m pytest -v        —— 日志写 docs/checks/pytest.log
    6. tools/ac_states.py         —— 逐条 AC 的期望/实测/证据，写 docs/checks/ac-states.log

任一步失败即返回非 0。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ROOT / "docs" / "checks"

STEPS = [
    ("build-xlsx", [sys.executable, "tools/build_xlsx.py"], "build-xlsx.log"),
    # 先生成关系图，check_dict 需要拿最新的 SVG/DOT 做一致性核对
    ("render-graph", [sys.executable, "tools/render_graph.py"], "render-graph.log"),
    ("svg-fallback", [sys.executable, "tools/svg_fallback.py"], "svg-fallback.log"),
    ("check-dict", [sys.executable, "tools/check_dict.py"], "check-dict.log"),
    ("pytest", [sys.executable, "-m", "pytest", "-v"], "pytest.log"),
    ("ac-states", [sys.executable, "tools/ac_states.py"], "ac-states.log"),
]


def main() -> int:
    CHECKS.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONWARNINGS="ignore")
    results = []
    for name, cmd, log_name in STEPS:
        completed = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=env)
        body = completed.stdout + completed.stderr
        header = f"# step={name} exit={completed.returncode} cmd={' '.join(cmd)}\n"
        (CHECKS / log_name).write_text(header + body, encoding="utf-8")
        results.append((name, completed.returncode))
        print(f"[run] {name:<14} exit={completed.returncode} log=docs/checks/{log_name}")
        # render_graph 在无 Graphviz 时返回 3，属于预期降级，交给 svg_fallback 兜底
        if completed.returncode != 0 and not (name == "render-graph" and completed.returncode == 3):
            print(f"[FAIL] {name} 未通过，后续步骤仍会执行以便查看完整日志")
    failed = [name for name, code in results if code != 0 and not (name == "render-graph" and code == 3)]
    print(f"[summary] steps={len(results)} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
