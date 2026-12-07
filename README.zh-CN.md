# icme-submission-reviewer

[English](README.md) · **简体中文**

面向 **ICME 2027 投稿作者** 的 LaTeX 论文压页、双盲检查与格式体检工具（适配[官方最新模板](https://www.overleaf.com/latex/templates/ieee-signal-processing-society-conference-and-workshop-template/xdqvgfmfghwj)与[投稿要求](https://2027.ieeeicme.org/authors/initial-author-instructions)）。支持 **Claude Code**、**OpenAI Codex** 等 AI Agent 直接调用，也可作为命令行脚本单独运行。

投稿前你最担心的四件事，它帮你一次解决：
- **论文超页了**，想压进 **6 页上限（含参考文献）**，但**不想让 AI 乱改你的文字、乱删实验图表**；
- **怕违反双盲规定被直接拒稿**（漏删致谢或基金号、第一人称自引、实名代码链接、PDF 隐藏属性带出作者真名）；
- **怕初稿刚好卡满 6 页**，录用后加回真实作者、多单位和致谢直接**撑爆到第 7 页**；
- **怕格式细节踩坑**（字体未嵌入、Type 3 字体、图表编号乱序、BibTeX 静默丢文献、改排版不小心弄丢实验数据）。

---

## 核心功能

1. **无损压页（默认一个字不改、不删任何图表内容）**
   - 分三步走：**先测量缺口 → 再压图表与表格留白 → 最后做正文微排版与文献紧凑化**。
   - **严守红线**：绝不擅自改写句子、不砍表格指标列、不删子图、不违规改页边距。如果纯排版手段用尽还差几行，只会把“删哪 2～3 个词能省 1 行”列成建议交给你拍板。
2. **ICME 2027 格式合规体检**
   - 自动检查总页数（常规论文 ≤ 6 页 / Demo ≤ 2 页 / Rebuttal ≤ 1 页）、纸张尺寸、字号规范、摘要词数（100–150 词）、禁用页码、字体 100% 嵌入与无 Type 3 字体。
3. **双盲泄密排查 & 终稿空间预警**
   - 自动扫描审稿 PDF 中的真实姓名、单位、邮箱、PDF 隐藏元数据、未隐藏的致谢/基金脚注、`"our previous work"` 类自引和实名 GitHub 链接。
   - 提前测算录用后切回实名模式（`cameraready`）所需的额外空间，防止终稿超页。
4. **文献核对与实验数字防丢**
   - 检查正文引用与参考文献列表是否一一对应，揪出缺页码/年份及 `.bib` 语法错误导致的漏文献。
   - 每次修改后自动比对前后两版 PDF 的全部数字，确保实验结果零丢失。

---

## 使用说明

### 1. 安装

需已安装 TeX 环境（含 `latexmk`）和 Python 3.8+（建议同时装好 `poppler-utils` / `brew install poppler` 用于字体检查）：

```bash
pip install pymupdf
```

将本仓库克隆到你常用的 AI Agent 技能目录（或直接克隆到本地使用脚本）：

```bash
# Claude Code
git clone https://github.com/Taoger-Xu/icme-submission-reviewer.git ~/.claude/skills/icme-submission-reviewer

# OpenAI Codex
git clone https://github.com/Taoger-Xu/icme-submission-reviewer.git ~/.codex/skills/icme-submission-reviewer
```

### 2. 动手前先备份论文源码

排版压页随时可能需要回退，开始前请务必备份整个源码目录并留一份初始 PDF：

```bash
git add -A && git commit -m "backup before condense"
mkdir -p backup && cp main.pdf backup/baseline.pdf
```

### 3. 开始使用

#### 方式一：交给 AI Agent 自动处理（推荐）

在你的论文目录下打开 Claude Code 或 Codex，直接输入：

- **双盲初稿压页 + 合规检查**：
  > 用 `icme-submission-reviewer` 帮我把这篇论文压进 ICME 2027 的 6 页限制（双盲模式），并留出终稿加回作者和致谢的空间。先只做测量并给出缺口报告，停下等我确认；不要改我的文字，不要删图表内容。

- **录用后终稿（Camera-Ready）恢复实名防超页**：
  > 论文已录用，用 `icme-submission-reviewer`（`camera-ready` 模式）恢复作者、单位和致谢，确保全文含参考文献控制在 6 页内且末页双栏对齐。

- **Demo 赛道（2 页单盲）**：
  > 用 `icme-submission-reviewer` 按 ICME 2027 `demo` 赛道（2 页上限，单盲）检查并压缩当前论文版面。

#### 方式二：命令行直接跑体检脚本

在论文目录下运行（将 `$SKILL_DIR` 替换为本仓库路径，如 `~/.claude/skills/icme-submission-reviewer`）：

```bash
# 一键编译并跑完所有检查（版面 + 双盲 + 孤行 + 文献 + 数字防丢）
bash $SKILL_DIR/scripts/verify_all.sh main.tex --backup backup/baseline.pdf
```

也可以按需单独运行某个脚本：

| 脚本 | 作用 |
|---|---|
| `scripts/measure_layout.py main.pdf` | 检查页数、溢出行数、字号、字体嵌入、摘要字数与编译警告（Demo 加 `--track demo`） |
| `scripts/check_anonymity.py main.pdf --main main.tex` | 检查双盲泄密隐患，并评估终稿恢复作者后的第 6 页剩余空间（终稿加 `--mode camera-ready`） |
| `scripts/find_runts.py main.pdf --main main.tex` | 找出末行只有 1～2 个词、白占一行的段落与图表标题 |
| `scripts/check_citations.py --main main.tex` | 检查漏引、未引、重复文献以及 `.bib` 常见格式错误 |
| `scripts/diff_numbers.py backup/baseline.pdf main.pdf` | 对比修改前后两版 PDF，确认没有弄丢任何实验数字 |
| `scripts/corpus_baseline.py papers/ --also main.pdf` | 将你的论文版面指标与本地收集的已录用论文做并排对比 |

---

## 开源许可

MIT License —— 详见 [LICENSE](LICENSE)。Copyright (c) 2026 Jintao Xu ([Taoger-Xu](https://github.com/Taoger-Xu))；衍生自 [WaIdo/icassp-paper-condense](https://github.com/WaIdo/icassp-paper-condense)（MIT © 2026 WaIdo）。投稿前请始终以 [ICME 2027 官网](https://2027.ieeeicme.org/) 最新通知为准。
