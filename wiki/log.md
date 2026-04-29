---
type: system-log
graph-excluded: true
---

# 操作日志

仅追加，格式：YYYY-MM-DD | 操作类型 | 说明

---

2026-04-23 | init | 知识库系统初始化
2026-04-23 | ingest | 礼之"意"与"仪"：从跪拜礼看传统礼仪的现代性转化（来源：raw/articles/礼仪作业.docx）
2026-04-23 | ingest | 效率的代价：AI工具对大学生深度阅读与独立思考能力的侵蚀性影响调研报告（来源：raw/articles/周一上午李强毛概实践作业.pdf）
2026-04-23 | update | CLAUDE.md 新增 RAW MODIFY 操作规范，核心原则改为 raw/ 默认只读+受控写；创建 raw/_changelog.md
2026-04-25 | raw-modify | 移动 raw/articles/周一上午李强毛概实践作业.pdf → raw/pdfs/（已更新对应 source 页的 raw_file 字段）
2026-04-25 | ingest | 思政课报告格式要求（学校官方标准）（来源：raw/文章/思政课报告格式要求.docx）
2026-04-27 | raw-modify | 目录重命名：raw/ 下子目录、outputs/、scripts/ 全部改为中文名；重建 脚本/lint.py
2026-04-27 | raw-modify | wiki/ 子目录重命名：sources→来源, concepts→概念, entities→实体, synthesis→综合, templates→模板, outputs→输出
2026-04-27 | fix | 修复 wiki/来源/思政课报告格式要求.md 中旧路径 wikilink wiki/templates/paper-template.md → paper-template
2026-04-27 | fix | 更新 脚本/lint.py 中所有旧英文子目录引用为中文
2026-04-27 | fix | 更新 CLAUDE.md 架构图中 wiki/ 子目录名为中文，更新 raw/personal/ → raw/个人写作/
2026-04-27 | beautify | 整体美化 CLAUDE.md 排版：添加目录、编号层级、Obsidian callout 标注框、增加空行分隔
2026-04-27 | lesson | 📌 教训：Markdown 中 `<slug>` 之类的尖括号会被 Obsidian 解析器当成 HTML 标签，导致后续所有 `**加粗**` 失效显示为纯文本。应避免在 Markdown 正文中使用 `<...>`，改用 `[slug]` 或反引号 `` `slug` ``
2026-04-27 | update | 全面完成 wiki/ 文件名中文化：更新 CLAUDE.md Step 6/7/10/12 中英文slug规则→中文命名，修复 Step 5/7/RM4/Q3/Q4 中残留的 `<angle brackets>` 为 `[brackets]`，修复 MERGE 节路径引用；重写 lint.py check_wikilink_format 接受中文wikilink，修复 jaccard_similarity 单字假阳性，修复 `concepts/`→`概念/` 路径；lint 全9项通过 0 errors
2026-04-27 | setup | 搭建 qmd 语义索引（collection: kb-20260423，24文件已索引）；创建 export.py 导出脚本
2026-04-27 | report | 撰写实验报告 产出/实验报告.md（含架构对比、Prompt工程、测试案例、性能评估、反思与展望）
2026-04-27 | add | 新增 脚本/query.py — 多轮对话持久化 Q&A 引擎（会话存储于 wiki/输出/对话/）
2026-04-27 | add | 新增 脚本/graph_export.py — 知识图谱导出工具（4格式：GEXF/D3.js JSON/CSV/HTML可视化），输出于 产出/kb-graph.*
2026-04-27 | update | CLAUDE.md §4 QUERY 增加 Step Q5 多轮对话支持和 §4.3 独立查询引擎；系统架构图补充 query.py/graph_export.py
2026-04-27 | raw-modify | 合并 raw/个人写作/ 下4个文件为 [[句子收藏集]]（6主题分类，去重合并）
2026-04-27 | ingest | 个人写作 [[句子收藏集]] 完成概念提取：新增 光、自由、爱、成长、本心 5个概念页，补充 批判性思维 个人立场
2026-04-27 | ingest | 批量摄入 raw/笔记/读后感/ 下21篇读书笔记——新增 检索式学习、情绪接纳、共情沟通、面子心理、精力管理 5个概念页，强化 认知范式、成长、本心 3个已有概念
2026-04-29 | ingest | 书页翻动的声音，AI听不见（来源：raw/Clippings/书页翻动的声音，AI听不见.md）
2026-04-29 | ingest | 数字时代，为何仍需深度阅读（来源：raw/Clippings/數字時代，為何仍需深度閱讀.md）
2026-04-29 | update | 更新概念页：深度阅读（3 sources→medium）、AI工具（3 sources→medium）、独立思考（2 sources）、批判性思维（2 sources）
2026-04-29 16:00 | ingest | 在技术浪潮中坚守教育的人文根基（来源：raw/Clippings/在技术浪潮中坚守教育的人文根基_大思政课_中国青年网.md）
2026-04-29 16:00 | update | 新增概念：人文素养、技术异化；新增实体：约瑟夫·希发基思
2026-04-29 16:00 | update | 更新概念：批判性思维（2→3 sources→medium）、深度阅读（3→4 sources）、独立思考（2→3 sources→medium）
2026-04-29 20:21 | query | AI时代还有深度阅读的必要吗 → 写入 [[输出/2026-04-29-深度阅读的必要性]]
