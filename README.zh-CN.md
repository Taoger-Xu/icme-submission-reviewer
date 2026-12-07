# icme-submission-reviewer

[English](README.md) · **简体中文**

面向课题组准备投稿 **“自查与无损压页 → 模拟审稿挑刺 → 签字放行”** 全流程的 **IEEE ICME 2027 投稿助手**（适配[官方最新模板 `ieeeconf.cls` v1.1](https://www.overleaf.com/latex/templates/ieee-signal-processing-society-conference-and-workshop-template/xdqvgfmfghwj) 与[投稿要求](https://2027.ieeeicme.org/authors/initial-author-instructions)）。支持 **Claude Code** 与 **OpenAI Codex**，也可直接用命令行运行。

![ICME 2027 Submission Reviewer 总体手绘海报](assets/poster-usagi.png)

重点解决课题组投稿 ICME 2027 最头疼的五件事：
- **论文超页**：想压进 **6 页上限（含参考文献）**，又怕 AI 乱改文字、乱砍图表、弄丢实验数据；
- **终稿爆页陷阱**：双盲初稿刚好卡满 6 页，录用后加回作者、多单位和致谢直接爆到第 7 页；
- **双盲与格式被直接拒稿**：漏删致谢/基金号、第一人称自引、补充材料 `.zip` 内部带出真名、字体未嵌入或含 Type 3 字体；
- **AI 幻觉假文献**：用大模型辅助整理 `.bib` 混入了不存在或张冠李戴的引用；
- **团队把关难**：实验是否有明显硬伤？负责人/导师审阅同意后，上传前文件又被误改了怎么办？

![ICME 2027 投稿审查与无损压页全局总览](assets/overview-zh.png)

---

## 核心功能（对应课题组三步流程）

### 第一步：自查与无损压页（`quick` + `condense`）

![第一步：自查与无损压页](assets/step1-self-check.png)

- **日常秒级自查（`quick`，只读）**：快速扫描格式违禁宏（如 `\resizebox`、负 `\vspace`、图上表下颠倒）、双盲隐患与夸大措辞，每次最多只列**最紧迫的 5 项修改**。
- **无损压页排版（`condense`，默认一字不改）**：按“先测缺口 → 压图表留白 → 正文微排版与文献紧凑化”把论文压进 6 页（Demo 为 2 页），**绝不删改句子、不砍表格列或子图、自动核对前后所有实验数字零丢失**，并提前留出终稿加回作者的空间。若纯排版不够，只列删词建议由作者决定。

### 第二步：资深审稿人模拟压力测试（`reviewer`，只读）

![第二步：资深审稿人模拟压力测试](assets/step2-reviewer.png)

- 模拟挑剔的多媒体顶会审稿人，从 **5 个维度**（创新定位、公式与跨模态机制、算力/FPS 公平对比与消融解耦、定性可视化说服力、可复现性）及 **12 类高频拒稿攻击点**打分（`1–10` 分 + `READY: YES / ALMOST / NO`），给出最小补救方案与 **Rebuttal 答辩防御看板（Defense Board）**。

### 第三步：终版八道铁闸与签字锁（`release`，只读 + 防篡改）

![第三步：终版 G0-G7 八道铁闸与签字锁](assets/step3-release-gates.png)

- **八道准入关卡（`G0–G7`）**：生成可视化看板图 `GATE_DASHBOARD.png` 与关键页截图，按表逐关筛查直接拒稿隐患：

| 关卡 | 筛查项 | 关键筛查内容与注意事项 |
|---|---|---|
| **G0** | 赛道与文件清点 | 确认投稿赛道（Regular `6` 页双盲 / Demo `2` 页单盲 / Rebuttal `1` 页），锁定生效的 `.tex`、`.bib` 与 `main.pdf` |
| **G1** | 隔离编译与违禁宏 | 独立沙盒 `latexmk` 重编译并比对 PDF 内容（防“改了源码忘重编”）；严查 `geometry`、`savetrees`、`titlesec`、负 `\vspace`、表格 `\resizebox` 等违规改版宏（`hyperref` 与 `cleveref` 为 `ieeeconf.cls` v1.1 原生支持，可正常使用） |
| **G2** | 版面、页数与图表标题 | 总页数 ≤ `6` 页（**含参考文献**，Demo ≤ `2` 页）、US Letter 纸张、正文 `10pt`（图表注/表格/文献 `8pt`）、**严禁带页码**、无孤立子节（只有 `X.1` 无 `X.2`）、严格满足**图题在下、表题在上** |
| **G3** | 双盲匿名与外链 | 须开启 `[doubleanonymous]`；严查未隐藏的致谢/基金号、PDF 元数据 `/Author` 残留、第一人称自引（如 `our previous work`）及暴露个人/机构身份的 GitHub/主页链接（Demo 单盲赛道自动放行） |
| **G4** | 补充材料与终稿余量 | 免解压扫描补充材料单文件 `.zip`（Regular ≤ `20 MB`，Demo ≤ `100 MB`）内部文件名、文本及元数据，严查真名/单位残留与 `__MACOSX`、`.git`；同时预警第 6 页余量是否够录用后加回作者、多单位与致谢 |
| **G5** | 字体嵌入与页面视觉 | 核验字体 **100% 嵌入且零 Type 3 位图字体**（重点防范 Matplotlib 导出的未嵌字或 Type 3 图表 PDF）；生成页面截图复核无公式裁切、无图表内文字过小 |
| **G6** | 文献真伪与主张核对 | 离线排查 `.bib` 隐患（如 `@entry` 内误写 `%` 注释、缺年份/页码），并**联网查 Crossref / arXiv 逐条核验文献真伪**（拦截大模型幻觉假文献）；核对摘要/引言核心主张均有实验图表支撑 |
| **G7** | 提交清单与哈希锁定 | 为全套 `.tex`、`.bib`、`main.pdf` 及补充材料 `.zip` 生成 SHA-256 哈希清单，供签字放行与上传 CMT 前防篡改校验 |

- **签字哈希防篡改锁**：`G0–G7` 全部过关并经导师/课题组负责人确认后，生成绑定全套文件 SHA-256 哈希的 `FINAL_APPROVED.png`。**此后哪怕改动 1 个字节，上传前校验即刻失效**，杜绝带病抢交。

---

## 使用说明

### 1. 安装

需已安装 TeX 环境（含 `latexmk`）、Python 3.8+ 及 `poppler-utils`（macOS: `brew install poppler`；Ubuntu: `sudo apt install poppler-utils`）：

```bash
pip install pymupdf
git clone https://github.com/Taoger-Xu/icme-submission-reviewer.git ~/.claude/skills/icme-submission-reviewer
# Codex 用户克隆到：~/.codex/skills/icme-submission-reviewer
```

### 2. 三步标准用法（支持 AI 对话或命令行）

压页前请先在论文目录做好备份：`git add -A && git commit -m "backup"`，并留存一份 `backup/baseline.pdf`。

#### ① 自查与无损压页
- **在 Claude Code / Codex 中说**：
  > 用 `icme-submission-reviewer` 先对当前论文做一次 `quick` 快速自查；如果超过 6 页，启动 `condense` 无损压页（双盲模式，预留终稿作者空间）：先只测量并给出缺口报告停下等我确认，不要改我的文字，不要删图表内容。
- **或用命令行**：
  ```bash
  # 日常快速自查（输出最多 5 条待修项）
  python3 $SKILL_DIR/scripts/audit.py --mode quick --input .
  # 压页过程中一键重编译 + 版面/双盲/孤行/文献/实验数字防丢全检
  bash $SKILL_DIR/scripts/verify_all.sh main.tex --backup backup/baseline.pdf
  ```

#### ② 模拟审稿挑刺（定稿前压力测试）
- **在 Claude Code / Codex 中说**：
  > 用 `icme-submission-reviewer` 的 `reviewer` 模式模拟 ICME 资深审稿人，给这篇论文 1-10 打分，按风险排序指出最容易被拒稿的漏洞和最小补救方案，给出 `READY: YES/ALMOST/NO` 结论及 Defense Board。

#### ③ 终版 `G0–G7` 铁闸与签字放行（交 CMT 前必跑）
```bash
# 1. 跑终版八道关卡（隔离编译 + 联网查假文献 + 扫补充材料 zip + 出看板图和截图）
python3 $SKILL_DIR/scripts/audit.py --mode release --track regular \
  --input . --supplement supp.zip \
  --identity-term "YourInstituteOrCompany" --identity-term "YourGroupName" \
  --output ./icme27-audit

# 2. 按提示填完 manual/ 下两份视觉与主张核对 JSON 后解锁 G5、G6，把 GATE_DASHBOARD.png 和 screenshots/ 提交审阅

# 3. 拿到导师/负责人明确同意后，记录签字并锁定全套文件哈希
python3 $SKILL_DIR/scripts/gate_tool.py approve --audit-dir ./icme27-audit \
  --approver "负责人姓名" --confirmation "已审阅看板截图与终版PDF，同意提交CMT。"

# 4. 上传 CMT 前最后一秒校验文件未被篡改
python3 $SKILL_DIR/scripts/gate_tool.py verify --audit-dir ./icme27-audit
```
*（注：投 Demo 赛道将 `--track regular` 换为 `--track demo`；录用后排终稿在 `verify_all.sh` 加 `--mode camera-ready`。）*

---

## 仓库脚本速查

| 脚本 | 作用 |
|---|---|
| `scripts/audit.py` | `quick` 日常自查（Top-5 待办）与 `release` 终版 `G0–G7` 八道铁闸审计 |
| `scripts/gate_tool.py` | 录入人工核验记录、口头签字放行（`approve`）与上传前 SHA-256 校验（`verify`） |
| `scripts/online_citations.py` | 离线 `.bib` 查错 + 联网请求 Crossref / arXiv 核验参考文献真伪 |
| `scripts/verify_all.sh` | 压页阶段一键重编译 + 串联版面、双盲、孤行、文献、实验数字零丢失检查 |
| `scripts/measure_layout.py` / `check_anonymity.py` / `find_runts.py` / `diff_numbers.py` | 单项版面测量、双盲与终稿余量检查、末行孤词定位、修改前后实验数字比对 |

---

## 测试与可用性验证

本工具链已通过**自动化回归测试套件**与 **ICME 2026 真实录用论文源码实测**，可直接用于课题组实际投稿：

- **自动化回归测试（`7/7` 全通过）**：本地运行 `python3 tests/test_icme_suite.py -v` 即可一键复现，完整覆盖 `ieeeconf.cls` 模板零误报与违禁宏拦截、双盲页边行号抗干扰、压页前后实验数字零丢失、Crossref / arXiv 假文献查杀、`supp.zip` 内部泄密扫描，以及签字后改动 `1` 字节即刻失效的 SHA-256 防篡改锁。
- **ICME 2026 真实论文全链路实测**：基于 arXiv 上 6 篇 ICME 2026 录用论文（含完整 `.tex` + `.bib` 源码与 PDF，如 `arXiv:2611.16269`、`arXiv:2610.14663`、`arXiv:2611.10089` 等）跑通三步全流程：
  - **无损压页测算**：对 7 页初稿精准测出第 7 页仅溢出 `12.4 mm`（约 `2.9` 行正文），自动定位 6 处 `≤ 2` 词的末行孤词（一字不改即可回收 `> 18 mm` 压回 6 页）；
  - **格式与双盲排雷**：精准检出宏包冲突导致的首页遗留页码、负 `\vspace`、未隐藏致谢/基金号，以及 Matplotlib 图表 PDF 中未嵌入的 `ArialMT` 字体；
  - **文献与联网核验**：自动过滤神经网络维度数组（如 `[256, 128, 64, 64, 32]`）等非引用括号干扰，实现正文与参考文献 `100%` 对齐并通过 Crossref / arXiv 在线核验。

---

## 开源许可与致谢

MIT License —— 详见 [LICENSE](LICENSE) 与 [NOTICE](NOTICE)。Copyright (c) 2026 Jintao Xu ([Taoger-Xu](https://github.com/Taoger-Xu))。致谢 [SuDIS-ZJU/sudis-aaai-submission-reviewer](https://github.com/SuDIS-ZJU/sudis-aaai-submission-reviewer)。投稿前请始终以 [ICME 2027 官网](https://2027.ieeeicme.org/) 最新公告为准。

---

## Star History

<a href="https://www.star-history.com/#Taoger-Xu/icme-submission-reviewer&Date">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=Taoger-Xu/icme-submission-reviewer&type=Date&theme=dark" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=Taoger-Xu/icme-submission-reviewer&type=Date" />
   <img alt="Star History Chart" src="https://api.star-history.com/svg?repos=Taoger-Xu/icme-submission-reviewer&type=Date" />
 </picture>
</a>
