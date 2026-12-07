# icme-paper-condense

[English](README.md) · **简体中文**

专为 **IEEE ICME 2027**（[官方投稿指南](https://2027.ieeeicme.org/authors/initial-author-instructions)）及强制 **IEEE SPS 官方 LaTeX 模板 (`ieeeconf.cls` v1.1)**（[Overleaf 官方模板](https://www.overleaf.com/latex/templates/ieee-signal-processing-society-conference-and-workshop-template/xdqvgfmfghwj)）打造的论文无损压页排版、双盲匿名审查与事实核查工具链。

既可作为 **Agent Skill** 在 **Claude Code**、**OpenAI Codex**、**Google Antigravity** 中驱动 AI 自动完成分阶段合规压页，也可作为**纯命令行（CLI）检测工具**独立集成到你的本地写作与 CI 流程中。

- **适用赛道**：Regular & Special Session（**≤ 6 页全包 + 双盲审稿**）、Demo Papers（**≤ 2 页全包 + 单盲**）、Author Rebuttal（**≤ 1 页**）。
- **核心原则**：**只改排版，默认绝不删改你的任何文字、图表内容与实验主张**；每一次改动均通过 PDF 物理坐标测量与自动化闸门验证，彻底告别肉眼盲调。

---

## 一、 核心功能

### 1. 物理坐标级版面测量与 `ieeeconf.cls` 合规体检（`measure_layout.py`）
- **精确量化版面与溢出账本**：以 `0.1 mm` / `0.1 pt` 精度测量页数、US Letter 纸张尺寸（`612 × 792 pt`）、每页左右双栏底部坐标、末页双栏不平衡度，以及超出页数上限的精确毫米数与折算正文行数（`10 pt` 正文 `1 行 ≈ 4.22 mm`，`8 pt` 参考文献 `1 行 ≈ 3.15 mm`）。
- **原生适配 `ieeeconf.cls` v1.1 新规范**：自动校验 `10 pt` 正文 + `14 pt` 首字母大写一级标题 + `8 pt` 图表标题/表格/脚注/参考文献字号阶梯；检测章节标题净留白是否跌破模板下限；**自动拦截违规孤立单子节**（如仅有 `4.1` 而无 `4.2`）。
- **提交系统硬性红线全覆盖**：检查摘要词数（官方建议 `100–150` 词）、非法页码、PDF 文件体积上限、`.log` 溢出框（`Overfull \hbox`）与未定义引用，并调用 `pdffonts` 验证 **100% 字体嵌入且零 Type 3 位图字体**。
- **审稿行号智能剥离**：基于版心物理列边界自动过滤 `[doubleanonymous]` / `[singleanonymous]` 生成的页边行号，避免行号数字污染词数、孤行与数值统计。

### 2. ICME 双盲匿名深度防泄密与“终稿爆页”预警（`check_anonymity.py`）
- **六维双盲静默泄密拦截**：
  1. 校验 `.tex` 是否正确开启 `\documentclass[...,doubleanonymous]{ieeeconf}`；
  2. 拦截手写 `\section*{Acknowledgments}`（会绕过模板自动隐藏直接印进审稿 PDF！）及写在正文里的基金资助 `\footnote`；
  3. 扫描 PDF 首页标题与摘要之间的渲染文本，拦截残留邮箱、机构关键词与作者行；
  4. 审计 PDF 文档元数据（`/Author`、`/Subject`、`/Keywords`、`/Creator` 等隐藏字段）；
  5. **作者真名全文反向检索**：自动提取 `.tex` 中 `\addauthor` 定义的所有共同作者姓名，在编译出的审稿 PDF 全文与元数据中做反向扫描，确保零漏网；
  6. 扫描正文第一人称自引（如 `"in our previous work [3]"`、`"we previously proposed"`）与非匿名代码链接（`github.com/<user>`、`huggingface.co/<user>` 等，放行 `anonymous.4open.science`）。
- **终稿（Camera-Ready）空间预留预警**：双盲初稿若刚好压满 `6.00` 页，录用后切回 `[cameraready]` 恢复多行作者、多单位、首页 `\thanks` 脚注与文末致谢通常会激增 **`35–55 mm`** 高度，直接顶出第 7 页。脚本会在双盲投稿阶段自动估算终稿膨胀量并对比第 6 页剩余留白，提前给出预警。

### 3. 三阶段无损排版压缩策略与三条红线（`SKILL.md` + `references/compression.md`）
- **恪守三条红线**：
  - **文字零删改**：默认只能改变“同样的词怎么排”，绝不擅自删词、改句；当排版杠杆用尽仍超页时，按孤行记账公式输出“删哪 2–3 个冗余词可省 1 整行”的建议清单交由作者决定。
  - **图表零阉割 & 版心零违规**：不删对比表格指标列、不砍多面板子图，绝不使用篡改 `\textwidth` 或滥加负 `\vspace` 等违反 `ieeeconf.cls` 规定的黑魔法。
  - **科学主张零弱化**：不过度修正；发现非数值类事实表述风险（如最高级缺少表格限定域、跨硬件 FPS 直接对比）时，附证据与建议措辞向作者汇报。
- **10 项合规高收益排版杠杆**：涵盖 `microtype` 字偶微调（实测常可无损省出半栏至一栏）、多媒体定性对比图内部 PDF 白边裁剪、`booktabs` + `siunitx` 紧缩表格、连字符与 `\looseness=-1` 孤行消除、`IEEEtran.bst` 的 `@IEEEtranBSTCTL` 文献 URL 瘦身及 `\IEEEtriggeratref{XX}` 第 6 页双栏底部对齐。

### 4. 段落与图表标题“末行孤词（Runts）”定位（`find_runts.py`）
- 递归解析 `\input` 与 `\include`，将 `.tex` 中的每个正文段落（含紧跟在 `\section` 后的首段）和 `\caption` 与渲染 PDF 末行精确对齐，列出所有末行 `≤ 2` 个词的孤行及水平填充率——每通过连字符或微排版消除一处孤行，立省 `4.22 mm`（正文）或 `3.15 mm`（Caption）。

### 5. 文献死角审计、实验数值防丢与一键守门（`check_citations.py` / `diff_numbers.py` / `verify_all.sh`）
- **BibTeX 静默故障拦截**：核对 `\cite` ↔ `.bib` ↔ `.bbl` 数量与键值一致性；专门查杀 `.bib` 条目花括号内部含 `%` 注释导致 BibTeX 静默吞掉整条文献的经典陷阱；检查缺少年份/页码、重复标题与 `IEEEtran.bst` 作者截断规范，并打印每处引用的前文语境以防错引。
- **实验数值防丢比对**：提取编辑前后两版 PDF 全部 6 页的小数与整数多重集做精确差分，任何未解释的数值消失都会被立即捕获。
- **一键总闸门**：`verify_all.sh` 自动执行 `latexmk` 重编译、检查 `.blg` 原始日志，并串联全部 5 项合规与质量闸门，任一环节不过均返回非零状态码。

---

## 二、 使用说明

### 1. 环境准备与安装

#### 基础依赖
确保系统已安装 Python 3.8+、支持 `latexmk` 的 TeX 发行版（TeX Live / MacTeX），以及可选的 `poppler-utils`（用于 `pdffonts` 字体嵌入检查）：

```bash
# 1. 安装 Python 依赖（PyMuPDF）
pip install pymupdf>=1.24

# 2. （推荐）安装 Poppler 以启用 pdffonts 字体嵌入与 Type-3 检测
# Ubuntu / Debian:
sudo apt-get install poppler-utils
# macOS:
brew install poppler
```

#### 安装为 AI Agent Skill（推荐）
将本仓库克隆到对应 Agent 的全局 skills 目录（或放入你论文项目的 `.claude/skills/icme-paper-condense` 目录下），Agent 会根据 `SKILL.md` 自动识别并加载：

```bash
# Claude Code
git clone https://github.com/Taoger-Xu/icme-paper-condense.git ~/.claude/skills/icme-paper-condense

# OpenAI Codex
git clone https://github.com/Taoger-Xu/icme-paper-condense.git ~/.codex/skills/icme-paper-condense

# 仅作为本地 CLI 工具使用
git clone https://github.com/Taoger-Xu/icme-paper-condense.git
cd icme-paper-condense && pip install -r requirements.txt
```

---

### 2. 动手前先备份（必做！）

多轮排版调整具有强耦合性，开始任何压页前请先对**整个论文源码目录**打快照，并留存一份初始编译好的 `baseline.pdf`（供后续 `diff_numbers.py` 核对实验数字是否完好）：

```bash
cd /path/to/your-icme2027-paper
git add -A && git commit -m "chore: snapshot before ICME 2027 condensation"
mkdir -p backup && cp main.pdf backup/baseline.pdf
```

---

### 3. 方式 A：通过 AI Agent（Claude Code / Codex / Antigravity）全流程辅助

在你的论文目录下启动 Agent，直接复制对应场景的提示词即可：

#### 场景 1：常规 / Special Session 双盲初稿压页（超页 → 6 页内 + 双盲体检 + 预留终稿空间）
> 使用 `icme-paper-condense` 将当前论文压进 ICME 2027 的 6 页全包上限（双盲模式），并预留好未来切换 `cameraready` 恢复作者和致谢的空间。先执行阶段 0：备份并跑全套测量与双盲检查，输出缺口账单（Gap Ledger）后停下等我确认。严禁删改正文文字、严禁删减图表内容、严禁违规修改 `ieeeconf.cls` 页边距，每次修改后用 `scripts/verify_all.sh` 验证。

#### 场景 2：录用后 Camera-Ready 终稿去匿名化与防爆页
> 论文已被 ICME 2027 录用，请使用 `icme-paper-condense`（`camera-ready` 模式）切换到 `\documentclass[10pt,cameraready]{ieeeconf}`，按紧凑配方排布全部作者、单位与致谢，并用无损排版杠杆确保终稿严格控制在 6 页以内且双栏底部对齐，最后跑通 `verify_all.sh --mode camera-ready` 全量检查。

#### 场景 3：Demo 赛道短文（2 页全包，单盲）
> 使用 `icme-paper-condense` 按 ICME 2027 `demo` 赛道规则（总计不超过 2 页，单盲模式）测量并无损紧凑化当前 `main.tex`，通过 `verify_all.sh --track demo --mode single-blind` 验证。

**Agent 标准执行节奏**：
1. **阶段 0（只测不动）**：编译保存基线 PDF → 输出超页毫米数、终稿余量需求、双盲隐患、孤行与文献问题构成的**缺口账单** → **停下等你确认**。
2. **阶段 A（图表与表格）**：裁剪图片内部多余白边、紧缩表格与子图间距、理顺浮动体置顶与引用顺序 → 汇报实测省出的空间并确认。
3. **阶段 B（正文微排版、文献与终检）**：启用 `microtype`、连字符/`\looseness=-1` 消孤行、`IEEEtran.bst` 文献瘦身与双栏平衡、事实核查 → 跑通 `verify_all.sh` 全部闸门。

---

### 4. 方式 B：命令行独立运行脚本工具链

你也可以随时在论文工程目录中直接调用 `scripts/` 下的各个脚本（假设技能安装在 `SKILL_DIR=~/.claude/skills/icme-paper-condense`）：

#### ① 一键重编译并跑完所有合规闸门（日常最常用）
```bash
# Regular / Special Session 双盲投稿（6 页上限 + 双盲审查 + 与上一版 PDF 核对全部数字）
bash $SKILL_DIR/scripts/verify_all.sh main.tex --backup backup/baseline.pdf --track regular --mode double-blind

# 录用后 Camera-Ready 终稿验证（6 页上限 + 实名检查）
bash $SKILL_DIR/scripts/verify_all.sh main.tex --backup backup/baseline.pdf --track regular --mode camera-ready

# Demo 赛道验证（2 页上限 + 单盲）
bash $SKILL_DIR/scripts/verify_all.sh main.tex --track demo --mode single-blind
```

#### ② 单独运行版面测量与格式体检
```bash
python3 $SKILL_DIR/scripts/measure_layout.py main.pdf --track regular
# 输出机器可读 JSON（便于集成自动化脚本）：
python3 $SKILL_DIR/scripts/measure_layout.py main.pdf --track regular --json
# 若投稿的 Workshop 明确允许 9pt 正文，可加 --allow-9pt：
python3 $SKILL_DIR/scripts/measure_layout.py main.pdf --track regular --allow-9pt
```

#### ③ 单独运行 ICME 双盲泄密审查与终稿余量预测
```bash
# 自动从 main.tex 提取 \addauthor 作者名单并在 PDF 中反向检索，同时检查终稿恢复空间：
python3 $SKILL_DIR/scripts/check_anonymity.py main.pdf --main main.tex --mode double-blind

# 额外指定严禁出现在审稿 PDF 中的实验室简称、医院名或项目内部代号：
python3 $SKILL_DIR/scripts/check_anonymity.py main.pdf --main main.tex --forbid "Xiamen Univ" "MediaLab"
```

#### ④ 查找浪费行数的“末行孤词（Runts）”
```bash
# 列出所有末行 <= 2 个词的正文段落与图表 Caption（退出码为检出的孤行数）：
python3 $SKILL_DIR/scripts/find_runts.py main.pdf --main main.tex

# 打印全篇所有段落和 Caption 的末行词数与填充率：
python3 $SKILL_DIR/scripts/find_runts.py main.pdf --main main.tex --show-all
```

#### ⑤ 文献与 `.bib` 隐患深度核查
```bash
python3 $SKILL_DIR/scripts/check_citations.py --main main.tex
```

#### ⑥ 修改前后 PDF 实验数值防丢比对
```bash
python3 $SKILL_DIR/scripts/diff_numbers.py backup/baseline.pdf main.pdf --pages 6
```

#### ⑦ 实测本地已录用论文语料基线并与当前草稿对比
```bash
python3 $SKILL_DIR/scripts/corpus_baseline.py /path/to/accepted_icme_pdfs/ --also main.pdf
```

---

## 三、 仓库目录结构

```text
icme-paper-condense/
├── SKILL.md                            # Agent 工作流、三条红线、闸门与参考文档按需加载入口
├── agents/
│   └── openai.yaml                     # Agent 界面展示元数据与默认启动提示词
├── references/                         # 领域知识库（按操作阶段动态加载）
│   ├── rules.md                        # ICME 2027 各赛道硬性规则、时间节点与 ieeeconf.cls v1.1 机制
│   ├── measurements.md                 # 官方 ieeeconf.cls v1.1 实测版心几何基线与双盲/终稿空间账本
│   ├── compression.md                  # 6 页缺口账单、10 项合规排版压缩杠杆与孤行数学公式
│   ├── anonymity-and-authors.md        # 6 类双盲泄密防范清单与紧凑多单位作者块 LaTeX 配方
│   ├── fact-check.md                   # 多媒体论文高频非数值事实错误模式与防过度修正四问
│   └── pitfalls.md                     # ieeeconf.cls、页边审稿行号、浮动体与 BibTeX 静默失败清单
├── scripts/                            # 确定性测量与自动化合规守门脚本
│   ├── measure_layout.py               # 版心几何、字号阶梯、字体嵌入、孤立子节与溢出测量
│   ├── check_anonymity.py              # 双盲匿名六维审计与 Camera-Ready 第 6 页余量预测
│   ├── find_runts.py                   # 段落/Caption 末行孤词（<=2 词）映射定位
│   ├── check_citations.py              # 引用 <-> bib <-> bbl 审计、% 注释陷阱拦截与语境核对
│   ├── diff_numbers.py                 # 两版 PDF 间浮点数/整数多重集差分（防误删实验结果）
│   ├── corpus_baseline.py              # 批量录用论文版面几何与标点密度基线统计
│   └── verify_all.sh                   # latexmk 重编译 + 串联全部 5 大合规闸门的一键脚本
├── requirements.txt                    # Python 依赖声明（pymupdf>=1.24）
└── LICENSE                             # MIT 开源许可证
```

---

## 四、 开源许可与致谢

本项目基于 **MIT License** 开源 —— 详见 [LICENSE](LICENSE)。

- Copyright (c) 2026 Jintao Xu ([github.com/Taoger-Xu](https://github.com/Taoger-Xu))
- 核心测量驱动理念与基础架构衍生自 [WaIdo/icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense)（Copyright (c) 2026 WaIdo, MIT License）。二次分发或修改时请保留各脚本与文档中的版权声明及 `SPDX-License-Identifier: MIT` 标识。

**免责与版权边界**：本仓库仅包含排版测量脚本与经验规范文档，不分发任何 IEEE 官方模板文件或第三方论文。`ieeeconf.cls` 与 `IEEEtran.bst` 的权利归属 IEEE / IEEE Signal Processing Society（遵循 LPPL 1.3c 及 IEEE 相关条款），请在投稿前始终以 [ICME 2027 官方网站](https://2027.ieeeicme.org/) 最新公告为准。
