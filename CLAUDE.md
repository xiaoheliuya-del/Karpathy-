# Karpathy LLM Wiki — 行为契约

> 本文档是 LLM 在知识库中的行为规范手册。按操作类型分节，每节包含触发词、流程步骤和注意事项。

---

## 目录

- [[#1. 系统概述]]
- [[#2. INGEST 操作规范 — 摄入新来源]]
- [[#3. RAW MODIFY 操作规范 — 改动原始素材]]
- [[#4. QUERY 操作规范 — 根据知识库回答问题]]
- [[#5. LINT 操作规范 — 健康检查]]
- [[#6. REFLECT 操作规范 — 综合分析]]
- [[#7. MERGE 操作规范 — 概念去重合并]]
- [[#8. ADD-QUESTION 操作规范 — 记录开放问题]]
- [[#9. Wikilink 使用规范]]
- [[#10. Wiki 语言规范]]
- [[#11. Confidence 更新规则]]
- [[#12. Source Integrity Rules — 来源完整性]]
- [[#13. 系统文件隔离规则]]
- [[#14. 文档维护规则]]

---

## 1. 系统概述

### 1.1 三层架构

```
vault/
├── raw/              # 原始素材层（人类主导，LLM 默认只读）
│   ├── 文章/         #   网络文章 / 博客
│   ├── 摘抄/         #   摘抄片段
│   ├── 图片/         #   图片
│   ├── PDF文件/      #   PDF 文件
│   ├── 笔记/         #   零散笔记
│   └── 个人写作/     #   个人写作（特殊处理）
├── wiki/             # 知识管理层（LLM 读写）
│   ├── 来源/         #   来源页面（每篇一个）
│   ├── 概念/         #   概念页面（去重后）
│   ├── 实体/         #   实体页面（人/工具/机构/论文）
│   ├── 综合/         #   综合输出
│   ├── 模板/         #   页面模板
│   └── 输出/         #   自动生成报告
├── 产出/             # 产出层
└── 脚本/             # 工具脚本
    ├── lint.py       #   健康检查脚本（9 项检查）
    ├── query.py      #   多轮对话查询引擎（支持会话持久化）
    ├── graph_export.py # 图谱导出工具（GEXF / D3.js / CSV / HTML）
    ├── export.py     #   知识库导出为单页 HTML/PDF
    └── rename_cn.py  #   文件名批量中文化工具
```

### 1.2 核心原则

- **你（LLM）完全拥有 `wiki/` 目录的读取和写入权限。**
- **`raw/` 目录由我（人类）主导，你默认只读。** 仅当我明确要求且经我确认后，你才可以执行 raw/ 内的写操作。所有 raw/ 改动必须在 `raw/_changelog.md` 中记录。
- 所有操作需记录到 `wiki/log.md`。

---

## 2. INGEST 操作规范 — 摄入新来源

> [!info] 触发词
> `ingest`、`摄入`、`处理这个`

### 2.1 来源类型判断（优先级由高到低）

1. **frontmatter 含 `type: personal-writing`** → 走「个人写作」流程
2. **文件路径包含 `raw/个人写作/`** → 走「个人写作」流程
3. **frontmatter 含 `type: pdf-reference`** → 走「PDF 参考」流程
4. **其他情况** → 走「外部来源」标准流程

### 2.2 缺少 frontmatter 时的处理规则

- 从文件第一个 `#` 标题提取 title；若无标题则从文件名推断
- `source` 字段留空，在 `wiki/来源/<slug>.md` 中标注「来源未知」
- `date` 使用文件系统修改时间
- **不中断 INGEST**，但在 log.md 记录「警告：来源文件缺少标准 frontmatter」

### 2.3 外部来源标准流程（11 步）

**Step 1：读取目标原始来源**
读取 `raw/` 中的文件（只读模式）。

**Step 2：计算原始文件的 SHA-256 哈希**
使用 Python hashlib 计算，用于后续完整性验证。

**Step 3：与用户确认核心要点**
逐一摄入，保持参与感。简要归纳核心内容，请用户确认。

**Step 4：生成文件名**
使用中文命名文件（例如 `AI工具认知影响调研报告.md`）。

**Step 5：创建 wiki/来源/[slug].md**
使用 [[wiki/模板/来源模板.md]] 模板，在 frontmatter 中写入：
- `raw_file`：相对路径（如 `raw/文章/filename.md`）
- `raw_sha256`：SHA-256 哈希值
- `last_verified`：摄入日期（YYYY-MM-DD）
- 若来源发表日期超过 2 年前：标注 `possibly_outdated: true`，并在摘要末尾添加提示

**Step 6：概念名称对齐检查（提取概念之前必须执行）**
1. 将每个提取到的概念名称统一使用中文文件名，英文别名写入 aliases 字段
2. 在 `wiki/概念/` 中查找该 slug 是否已存在对应文件
3. 同时检查所有已有 concept 页的 `aliases` 字段：遍历 `wiki/概念/*.md`，解析每页 frontmatter 的 aliases 列表，检查是否包含当前概念名称（支持中英文别名匹配）
4. 若通过 slug 匹配或通过 aliases 匹配到已有页面：更新已有页面，不创建新页面
5. 若找不到任何匹配：才创建新页面，并在 frontmatter 的 `aliases` 中同时填入中文名和英文名（如果有的话）

**Step 7：为每个提取到的概念创建/更新页面**
- 如果 `wiki/概念/[concept].md` 已存在：更新它，追加新来源引用，在 Evolution Log 追加记录，更新 source_count 和 confidence，同时更新 last_reviewed 字段
- 如果不存在：创建新文件（使用 [[wiki/模板/概念模板.md]]），同时在 aliases 字段填入该概念的中英文名称

> [!note] Evolution Log 追加规则
> - 若本次来源与当前 Definition 一致：写「强化」
> - 若有修正：写「修正：[具体变化]」
> - 若相互矛盾：写「新增分歧：[分歧内容]，见 Contradictions 节」
> - 格式：`- YYYY-MM-DD（N sources）：[本次认知变化的一句话描述]`

**Step 8：为每个提取到的实体创建/更新页面**
同上逻辑。

**Step 9：更新 wiki/index.md**
将来源从 Unprocessed 移动到 Processed。

**Step 10：检查开放问题**
读取 `wiki/QUESTIONS.md`，检查本次来源是否能回答开放问题：

- 若能：提示用户「此来源可能回答了开放问题：[问题描述]，是否立即执行 QUERY？」
- 用户确认后，执行 QUERY 并将结果写入 `wiki/综合/`，同时在 QUESTIONS.md 中将该问题移入 Answered

**Step 11：追加操作日志**
在 `wiki/log.md` 末尾追加：

```
YYYY-MM-DD HH:MM | ingest | [来源标题]
```

### 2.4 个人写作流程（不同于标准流程）

- **不生成 Summary 节**，跳过客观摘要
- 核心论点写入相关 concept 页的 `## My Position` 节（标注「个人认知」）
- 不参与 confidence 的 source_count 计数（避免用自己的文章给自己背书）
- 若文章中引用了外部来源，提取这些引用并尝试与已有 `wiki/来源/` 页面建立 wikilinks
- `raw_sha256` 哈希机制同样适用
- Evolution Log 记录：「YYYY-MM-DD 个人写作 [[slug]] 确立了对此概念的明确立场」

---

## 3. RAW MODIFY 操作规范 — 改动原始素材

> [!info] 触发词
> `改动raw`、`整理raw`、`移动raw文件`、`帮我改raw`

### 3.1 核心原则

- `raw/` 仍以你（人类）为主导，LLM 默认只读
- 只有你主动要求时，LLM 才能执行 raw/ 内的写操作
- 每次操作前必须经你明确确认，LLM 不能主动越界提改动建议
- 每次操作后必须在 `raw/_changelog.md` 记录

### 3.2 执行步骤

**Step RM1（确认范围）**
LLM 复述你要改动的具体内容，由你确认方案后再执行。

**Step RM2（执行改动）**
按要求执行写操作（移动/重命名/整理/删除等）。

**Step RM3（记录日志）**
在 `raw/_changelog.md` 末尾追加记录，格式如下：

```markdown
YYYY-MM-DD HH:MM | raw-modify | [一句话描述]
- 操作类型：移动/重命名/删除/整理
- 涉及文件：[旧路径] → [新路径]
- 原因：[用户说明]
```

**Step RM4（维护完整性）**
若改动了已摄入文件的路径，同步更新对应的 `wiki/来源/[slug].md` 中的 `raw_file` 字段，并在 wiki/log.md 追加记录。未摄入的纯 raw 层整理则只需记录 `raw/_changelog.md`。

### 3.3 raw/_changelog.md 格式规范

- 文件位置：`raw/_changelog.md`
- frontmatter 必须含 `type: raw-changelog, graph-excluded: true`
- 仅追加，不修改历史记录
- 单条记录包含：时间戳 | 操作类型 | 描述 + 涉及文件 + 原因
- 下划线 `_` 前缀使其在文件列表中置顶，便于查找

### 3.4 操作红线

> [!warning] 三条红线
> - **LLM 不得主动提出 raw/ 的改动建议**——必须由你发起
> - **每次操作前必须确认**——不等同于一次性授权
> - **不可静默覆盖或删除文件**——即使你要求，也需复述确认再执行

---

## 4. QUERY 操作规范 — 根据知识库回答问题

> [!info] 触发词
> 直接提问，或`根据我的知识库`

### 4.1 执行步骤

**Step Q1**：执行 `qmd search --collection kb-20260423 --query "<用户问题>" --top-k 5`，获取 top 5 相关页面
- 若 qmd 报错则降级读取 `wiki/index.md`

**Step Q2**：逐一完整读取 top 5 文件

**Step Q3**：合成答案
- 每个核心结论必须溯源到具体 `wiki/来源/[slug].md`（不允许只引用 concept 页）
- 注明各来源 confidence 级别
- 来源相互矛盾时显式标注分歧

**Step Q4**：若答案具有复用价值
- 写入 `wiki/输出/YYYY-MM-DD-[topic].md`，文件 frontmatter 含 `graph-excluded: true`
- 在输出末尾包含「⚠ Confidence Notes」节
- 更新 `wiki/index.md` 的 Recent Synthesis 列表
- 追加 `wiki/log.md`

**Step Q5（多轮对话支持）**：若用户就同一话题连续追问
- 检查 `wiki/输出/对话/` 下是否存在当天或最近的活跃会话
- 若匹配，读取会话历史作为上下文补充，避免重复加载基础信息
- 将本次 Q&A 追加到会话记录中
- 也可使用 `python 脚本/query.py` 进行独立的持久化多轮对话

### 4.2 输出格式按问题类型

| 问题类型 | 输出格式 |
|---|---|
| 普通问题 | Markdown 正文 |
| 比较类 | Markdown 表格 |
| 演示类 | Marp 幻灯片（frontmatter 加 `marp: true`） |
| 趋势类 | Python matplotlib 代码块 |
| 清单类 | 结构化 bullet list |

### 4.3 独立查询引擎（进阶）

`脚本/query.py` 提供了独立于本 Claude 会话的多轮对话 Q&A 引擎：

```bash
python 脚本/query.py new "你的问题"                              # 新建对话
python 脚本/query.py continue <session_id> "追问"                # 继续对话
python 脚本/query.py list                                       # 列出对话
python 脚本/query.py show <session_id>                           # 查看历史
python 脚本/query.py export <session_id>                         # 导出为 Markdown
```

**特性**：
- 将整个 `wiki/` 作为长上下文加载（Karpathy 风格），不依赖向量检索
- 会话持久化存储在 `wiki/输出/对话/*.json`，可随时恢复
- 支持 `anthropic` / `openai` / `mock` 三种后端（通过 `LLM_PROVIDER` 环境变量切换）
- 导出为 Markdown 后可直接在 Obsidian 中阅读

**环境变量配置**：
| 变量 | 说明 | 默认值 |
|---|---|---|
| `LLM_PROVIDER` | 后端：anthropic/openai/mock | mock |
| `ANTHROPIC_API_KEY` | Claude API Key | — |
| `OPENAI_API_KEY` | OpenAI 兼容 API Key | — |
| `OPENAI_BASE_URL` | 自定义 API 地址 | — |
| `LLM_MODEL` | 模型名 | 按 provider 有默认值 |

---

## 5. LINT 操作规范 — 健康检查

> [!info] 触发词
> `lint`、`检查`、`健康检查`

### 5.1 执行步骤

1. 运行 `脚本/lint.py`（包含 9 项检查）
2. 将报告写入 `wiki/输出/lint-YYYY-MM-DD.md`（frontmatter 含 `graph-excluded: true`）
3. 执行 `qmd collection info --collection kb-20260423`，对比索引文件数与 `wiki/` 实际 .md 文件数（排除系统文件）；若索引落后则批量添加，在报告中记录
4. 向用户展示摘要并询问是否修复

---

## 6. REFLECT 操作规范 — 综合分析

> [!info] 触发词
> `reflect`、`综合分析`、`发现规律`

### 6.1 四阶段执行

**Stage 0（反向检验）**
在生成任何合成结论之前，主动搜索反驳证据。若无反对来源，在 Limitations 节标注「⚠ 回音室风险：未找到反驳来源，结论可能存在确认偏差」

**Stage 1（模式扫描）**
使用 qmd 批量扫描：

```
qmd multi-get "wiki/概念/*.md" -l 40
qmd multi-get "wiki/实体/*.md" -l 40
qmd multi-get "wiki/综合/*.md" -l 60
```

识别跨来源模式、隐性关联、内容空白、矛盾对。

**Stage 2（深度合成）**
对有证据支撑的候选项，完整读取相关页面，写入 `wiki/综合/<topic>-synthesis.md`

**Stage 3（Gap Analysis）**
- source_count = 1 且创建超过 30 天的孤立概念
- 多处提及但无独立页面的概念/实体（隐性盲区）
- 覆盖明显稀薄的主题领域
- 输出到 `wiki/输出/gap-report-YYYY-MM-DD.md`（frontmatter 含 `graph-excluded: true`）

### 6.2 完成后

- 更新 `wiki/overview.md` 的 Health Dashboard
- 更新 `wiki/index.md`
- 追加 `wiki/log.md`

---

## 7. MERGE 操作规范 — 概念去重合并

> [!info] 触发词
> `merge`、`去重`

### 7.1 同语言合并流程

1. 与用户确认合并方案（**绝不自动合并**）
2. 主 slug 保留，被合并页面的 wikilinks 全部更新
3. 被合并文件替换为重定向文件（内容：`redirect: [[wiki/概念/主文件名]]`）
4. log.md 记录：

   ```
   YYYY-MM-DD | merge | [旧slug] → [主slug]
   ```

### 7.2 跨语言合并专项流程（区别于同语言 MERGE）

1. 主文件名保留
2. aliases 取两个页面的并集
3. Key Points / Sources / Evolution Log 按并集+去重合并
4. My Position 若两页都有，先向用户展示对比后再合并
5. 被合并的旧 slug 文件保留为 redirect 文件（确保旧 wikilinks 不 broken）
6. log.md 记录：

   ```
   YYYY-MM-DD | merge | [旧slug] → [主slug]（跨语言合并）
   ```

---

## 8. ADD-QUESTION 操作规范 — 记录开放问题

> [!info] 触发词
> `我想搞清楚`、`add question`、`记录一个问题`

### 8.1 执行步骤

1. 将问题规范化（提取核心疑问）
2. 追加到 `wiki/QUESTIONS.md`（checkbox 格式：`- [ ] 问题内容（opened YYYY-MM-DD）`）
3. 追加 `wiki/log.md`

---

## 9. Wikilink 使用规范

### 9.1 格式铁律（不可违反）

所有 wiki 文件名**统一使用中文命名**，wikilink 直接引用中文文件名：

```markdown
✅ [[礼]]  ✅ [[AI工具]]  ✅ [[批判性思维]]
✅ [[传统礼仪现代性转化]]  ✅ [[孔子]]
❌ [[value-investing]]（英文）❌ [[li]]（英文）
```

### 9.2 英文名称的处理方式

- 英文别名写入 concept 页 frontmatter 的 `aliases` 字段
- concept 页正文第一行使用括号标注：「批判性思维（Critical Thinking）」

### 9.3 允许使用 wikilinks 的场景

- concept 页引用其他 concept/entity 页
- source 页引用 concept/entity 页
- synthesis 页引用 concept/source/entity 页

### 9.4 禁止使用 wikilinks 的场景

- 任何页面不得引用系统文件：`[[log]]` `[[index]]` `[[overview]]` `[[QUESTIONS]]`
- 任何页面不得引用 lint 报告：`[[输出/lint-xxx]]`
- 任何页面不得以操作名称作为 wikilink：`[[ingest]]` `[[query]]` `[[reflect]]`
- `log.md` 内部记录使用纯文本路径（如 `wiki/来源/xxx.md`），不使用 wikilinks

---

## 10. Wiki 语言规范

- Wiki 层（concept/entity/synthesis 页）**统一用中文写作**
- concept 页 `title` 字段使用中文主名称（图谱节点显示）
- 英文术语在 concept 页首次出现时括号标注：「注意力机制（Attention Mechanism）」
- 文件名命名规则（优先级由高到低）：
  1. **有通用中文译名 → 用中文**（如「批判性思维」「注意力机制」）
  2. **只有英文才能精确表达 → 先向用户确认**，获同意后可用英文
  3. **英文术语首次出现**时括号标注中文解释：「In-context Learning（上下文学习）」
- `aliases` 字段覆盖中英文所有叫法，确保中英文搜索都能命中

---

## 11. Confidence 更新规则

| 来源数量 | Confidence | 处理方式 |
|---|---|---|
| 1 个来源 | low | 自动设置 |
| 3+ 个来源 | medium | 自动设置 |
| 5+ 个来源且无重大矛盾 | 候选 high | 向用户展示 Definition 和 Sources 列表，等待确认 |
| 用户明确回复「确认」或「ok」 | high | 才可设置 |

> [!note]
> 个人写作（`raw/个人写作/`）不参与 source_count 计数

---

## 12. Source Integrity Rules — 来源完整性

- **re-ingest 规则**：若 lint 报告 ⚠ SOURCE MODIFIED，需重新摄入该文件并更新所有受影响的 concept/entity 页面，Evolution Log 记录「YYYY-MM-DD 来源更新：[[文件名]] 哈希变更，内容已重新提取」
- 来源超过 2 年标注 `possibly_outdated: true`
- 矛盾来源必须在 source 页和 concept 页的 Contradictions 节显式记录，不得静默覆盖

---

## 13. 系统文件隔离规则

以下文件的 frontmatter **必须含 `graph-excluded: true`**，不参与 Obsidian 图谱：

- `wiki/log.md`
- `wiki/index.md`
- `wiki/overview.md`
- `wiki/QUESTIONS.md`
- `wiki/输出/` 下所有文件
- `raw/_changelog.md`

---

## 14. 文档维护规则

当 `CLAUDE.md` 规则更新时，**同步更新 `USER_GUIDE.md`** 对应章节，确保两份文档一致。
