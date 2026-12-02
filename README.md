# clawhunt-2381-industry-chain-tag-dictionary

会员空间平台的**产业链环节标签字典**：用受控编码描述会员企业在产业链中的位置（上游 / 中游 / 下游 + 具体环节），
供匹配引擎做上下游配对、为资源对接与商机流转提供统一口径。

覆盖 5 条产业链、40 个环节、55 条上下游关系、2 条跨链桥接。所有企业与数据均为虚构样例，不含任何真实企业或个人信息。

| 交付物 | 路径 |
| --- | --- |
| 环节字典 JSON（唯一真源） | [data/chains.json](data/chains.json) |
| 环节字典 xlsx（由 JSON 生成） | [dist/chains.xlsx](dist/chains.xlsx) |
| 上下游关系图 SVG | [docs/chain-graph.svg](docs/chain-graph.svg) |
| 上下游关系图 DOT 源文件 | [docs/chain-graph.dot](docs/chain-graph.dot) |
| 校验器 | [tools/check_dict.py](tools/check_dict.py) |
| 测试 | [tests/test_dict.py](tests/test_dict.py) |
| 证据日志 | [docs/checks/](docs/checks/) |

## 一、依赖与运行环境

- Python 3.11+
- 运行依赖：`openpyxl>=3.1`（读写 xlsx）
- 测试依赖：`pytest>=8`
- 可选：Graphviz（`dot` 命令）用于导出 SVG；未安装时由内置渲染器 [tools/svg_fallback.py](tools/svg_fallback.py) 产出等价的 SVG
- 无数据库、无网络请求、无第三方 SaaS SDK，不向境外发送任何数据

安装与全量校验：

```bash
python -m pip install -r requirements.txt
python tools/run_checks.py
```

预期输出（末行为退出码 0）：

```text
[run] build-xlsx     exit=0 log=docs/checks/build-xlsx.log
[run] render-graph   exit=3 (degraded) log=docs/checks/render-graph.log
[run] svg-fallback   exit=0 log=docs/checks/svg-fallback.log
[run] check-dict     exit=0 log=docs/checks/check-dict.log
[run] pytest         exit=0 log=docs/checks/pytest.log
[run] ac-states      exit=0 log=docs/checks/ac-states.log
[summary] steps=6 failed=[] degraded=['render-graph'] svg=present
```

### 关系图的两条生成路径

仓库里的 `docs/chain-graph.svg` 由 `python tools/svg_fallback.py` 生成（生成环境未安装 Graphviz）：

```bash
python tools/render_graph.py     # 有 Graphviz：写 DOT 并调用 dot -Tsvg 导出 SVG，退出码 0
python tools/svg_fallback.py     # 无 Graphviz：纯 Python 渲染器直接写 SVG，退出码 0
```

**无 Graphviz 时自动降级**：`render-graph` 一步找不到 `dot` 会以退出码 3 结束并在 `docs/checks/render-graph.log` 里写明「未找到 Graphviz dot」，DOT 已经写出，SVG 由 `svg-fallback` 补上。
`run_checks` 把退出码 3 记为 `degraded=['render-graph']` 而**不是** failed，且会额外确认 `docs/chain-graph.svg` 确实存在；
若降级后 SVG 仍缺失则判失败。因此三种情况都不会误报：装了 Graphviz 走 dot、没装走降级、降级也失败才算失败。

## 二、目录结构

```text
data/chains.json          # 唯一真源：产业链、环节、上下游关系、跨链桥接、编码规则
dist/chains.xlsx          # 由 JSON 生成的 xlsx（4 个工作表，只读分发）
docs/chain-graph.dot      # Graphviz DOT 源文件
docs/chain-graph.svg      # 导出的关系图
docs/checks/*.log         # 真实命令输出（见下文证据）
tools/build_xlsx.py       # JSON -> xlsx
tools/check_dict.py       # 断言器：结构/覆盖/引用/无环/合作对象/xlsx 交叉核对/关系图一致性
tools/render_graph.py     # JSON -> DOT，并调用 dot 导出 SVG
tools/svg_fallback.py     # 无 Graphviz 时的纯 Python SVG 渲染器
tools/ac_states.py        # 生成逐条 AC 的期望值/实测值/证据文件
tools/run_checks.py       # 一键跑完全部步骤
tests/test_dict.py        # pytest 断言（含反向对照）
```

## 三、编码规则（机器可校验）

编码格式为 `IH-SEG-NN`：

| 位置 | 含义 | 示例 |
| --- | --- | --- |
| 第 1-2 位 `IH` | 产业链两字母缩写：`HW` 智能硬件、`MX` 新能源、`YX` 生物医药、`MY` 企业软件、`BP` 消费品牌 | `MX` |
| 第 4-6 位 `SEG` | 环节层级：`UP` 上游 / `MID` 中游 / `DOWN` 下游 | `MID` |
| 第 8-9 位 `NN` | 该产业链、该层级内的两位序号（从 01 起） | `02` |

完整编码示例：`MX-MID-02` 表示新能源链、中游的第 2 个环节（储能系统集成）。
正则见 `data/chains.json` 的 `encoding_rule.pattern`，由 [tools/check_dict.py](tools/check_dict.py) 与 [tests/test_dict.py](tests/test_dict.py) 对全部 40 个编码逐一断言，同时校验编码前缀与所属产业链、第二段与层级字段、尾段与序号字段三者一致。

状态位 `L1/L2/L3` 分别表示活跃、观察、停用，供匹配引擎按生命周期过滤。

## 四、字典内容

| 产业链 | 编码前缀 | 环节数 | 上游 | 中游 | 下游 |
| --- | --- | --- | --- | --- | --- |
| 智能硬件 | HW | 8 | 3 | 3 | 2 |
| 新能源 | MX | 8 | 2 | 3 | 3 |
| 生物医药 | YX | 8 | 3 | 3 | 2 |
| 企业软件 | MY | 8 | 3 | 3 | 2 |
| 消费品牌 | BP | 8 | 2 | 3 | 3 |
| **合计** | | **40** | 13 | 15 | 12 |

每个环节字段：`编码 / 名称 / 英文名 / 所属产业链编码 / 所属产业链 / 层级 / 层级名称 / 序号 / 状态 / 环节定义 / 上游编码 / 下游编码 / 相邻编码 / 典型合作对象 / 虚构企业示例`。

上下游关系用**单向边**表达（上游 → 下游，表示下游环节的成功依赖上游环节的供给），字典里同时冗余保存了 `upstream` 与 `downstream` 两侧，
校验器强制两侧互为镜像：A 的 downstream 含 B，则 B 的 upstream 必须含 A，反向亦然。

## 五、匹配引擎对接点

`data/chains.json` 的 `matching_rule` 给出了对接契约：

1. 企业在字典中的位置表示为 `chain_code + layer + segment_code`；
2. 若企业 A 所在环节存在指向企业 B 所在环节的边（任意一跳），则 A 是 B 的上游候选，B 是 A 的下游候选；
3. 不同产业链默认不配对，跨链只认 `cross_chain_bridge` 显式声明的桥接（本版 2 条）；
4. 禁止自配对。

接入方式：把 `chains[] -> segments[]` 灌进字典表（`code / chain_code / layer / seq / status`），
把 `downstream` 摊平成关系表（`from_code / to_code`），匹配引擎只读这两张表即可。
如需与会员数据中台对接，可按工单约定的业务表公共字段（`id / org_id / site_id / created_at / created_by / updated_at / deleted_at`）建表，
本仓库不建库、不连库，作为纯字典交付，与 CRM / 知识库等下游工单解耦。

## 六、逐条验收与测试

### AC1 至少 5 条产业链、每条不少于 6 个环节

- 入口：[data/chains.json](data/chains.json) 的 `chains[]`
- 操作：`python -m pytest -v`，用例 `test_ac1_at_least_five_chains`、`test_ac1_chain_has_at_least_six_segments[HW/MX/YX/MY/BP]`、`test_ac1_chain_covers_all_three_layers[...]`
- 预期：5 条产业链，每条 8 个环节，每条链上游/中游/下游齐全且每层至少 2 个环节
- 证据：[docs/checks/pytest.log](docs/checks/pytest.log)、[docs/checks/ac-states.log](docs/checks/ac-states.log)

### AC2 每个环节都写明上下游关系，引用的编码都存在

- 入口：`data/chains.json` 的 `segments[].upstream / downstream / adjacent / partners`
- 操作：`python tools/check_dict.py`
- 预期：`RESULT: PASS`，断言数 2536、失败 0；没有任何上下游关系的环节 0 个，引用不存在的编码 0 处，双向不自洽 0 处
- 证据：[docs/checks/check-dict.log](docs/checks/check-dict.log)

校验器覆盖的检查项：

1. 结构：字段齐全、编码格式、前缀/层级/序号三处一致、编码唯一
2. 覆盖：每条链 ≥ 6 个环节，上中下游齐全且每层 ≥ 2
3. 引用：upstream/downstream/adjacent/partners 每个编码必须存在、不自指、无重复，adjacent 必须等于 upstream+downstream 的并集
4. 双向自洽：关系两侧互为镜像
5. 无环：Kahn 拓扑排序覆盖 40/40
6. 典型合作对象：存在、不自指，且必须与关系图有关联（相邻 / 同链 / 两跳可达三种规则之一）
7. 跨链桥接：两端存在且不同链
8. 虚构企业示例：全部以「示例企业-」前缀标注且不重复
9. xlsx 交叉核对：行数一致，15 列逐字段与 JSON 完全相等
10. 关系图一致性：SVG 含全部 40 个节点，链内边 55 条、跨链边 2 条，DOT 边数同值

### AC3 附关系图

- 入口：[data/chains.json](data/chains.json)
- 操作：`python tools/render_graph.py`（写 DOT 并调用 `dot -Tsvg`）；无 Graphviz 时 `python tools/svg_fallback.py`
- 预期：生成 [docs/chain-graph.svg](docs/chain-graph.svg)（SVG，约 25KB），每条产业链一个面板，节点为「编码 + 名称」，实线蓝边表示链内上下游，橙色虚线表示跨链桥接，左上角有图例
- 证据：[docs/chain-graph.svg](docs/chain-graph.svg)、[docs/chain-graph.dot](docs/chain-graph.dot)、[docs/checks/svg-fallback.log](docs/checks/svg-fallback.log)、用例 `test_ac3_svg_exists_and_contains_every_segment`、`test_ac3_dot_matches_json_edge_count`

## 七、测试结果

```text
$ python -m pytest -q
30 passed
```

`pytest -v` 的逐用例结果见 [docs/checks/pytest.log](docs/checks/pytest.log)，30 个用例全部 PASSED、退出码 0。

注意 `test_check_dict_script_exit_code_zero` 用子进程调用 `check_dict.py`：在中文 Windows 上子进程的 stdout 默认是 GBK（cp936），而读取方指定了 utf-8，中文会解码失败、`subprocess.run` 直接抛 `UnicodeDecodeError` 并让 `.stdout` 变成 `None`（表现为 `TypeError: argument of type 'NoneType' is not iterable`）。用例为此给子进程显式注入 `PYTHONIOENCODING=utf-8`，所以裸 `python -m pytest -q` 在任何控制台代码页下都稳定 30 passed。
其中 3 个是**反向对照**用例，故意构造坏数据来证明检查真的会变红：

- `test_negative_control_broken_reference_is_detected`：塞入不存在的编码 `ZZ-MID-99`，必须被判出
- `test_negative_control_broken_symmetry_is_detected`：只删一侧的上游指认，必须报「双向不自洽」
- `test_negative_control_missing_chain_is_detected`：删掉一条产业链，覆盖度检查必须报「产业链数不足」

## 八、复现命令汇总

```bash
python -m pip install -r requirements.txt
python tools/run_checks.py            # 一键：xlsx + 关系图 + 全量断言 + pytest + AC 状态表
python tools/check_dict.py            # 只跑断言器
python -m pytest -v                   # 只跑测试
python tools/render_graph.py          # 只重出关系图（需要 Graphviz）
python tools/svg_fallback.py          # 无 Graphviz 时用内置渲染器出图
```

## 九、已知边界

- 字典只覆盖 5 条常见产业链，是第一期样板口径，其余产业链按同一编码规则扩展，不需要改代码；
- 每个环节只给 1 个虚构企业示例，用于演示字段填法，不是企业清单；
- 跨链桥接目前只声明 2 条，匹配引擎对未声明的跨链组合一律不配对，这是刻意保守，避免误配；
- 关系图的 SVG 由 Python 直接排版，未安装 Graphviz 时与 DOT 的图形外观略有差异（节点位置不同），但节点、边与图例语义完全一致；
- 本仓库不含数据库 DDL 与接口实现，按工单「依赖：无（可先用接口桩或 mock）」交付，匹配引擎侧接入点见第五节。
