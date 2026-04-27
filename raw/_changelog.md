---
type: raw-changelog
graph-excluded: true
---

# raw/ 目录改动日志

> 仅追加，不修改历史记录。
> 格式：YYYY-MM-DD HH:MM | raw-modify | 描述

---

2026-04-23 20:xx | raw-modify | 初始化 _changelog.md 文件
- 操作类型：创建
- 涉及文件：raw/_changelog.md（新文件）
- 原因：CLAUDE.md 新增 RAW MODIFY 操作规范，需要记录所有 raw/ 层的改动
2026-04-25 | raw-modify | 将毛概实践作业 PDF 从 articles 移入 pdfs 目录
- 操作类型：移动
- 涉及文件：raw/articles/周一上午李强毛概实践作业.pdf → raw/pdfs/周一上午李强毛概实践作业.pdf
- 原因：PDF 文件应归入 raw/pdfs/ 目录，而非 raw/articles/
2026-04-27 | raw-modify | 将 raw/ 下子目录名从英文改为中文
- 操作类型：重命名
- 涉及文件：
  raw/articles/ → raw/文章/
  raw/clippings/ → raw/摘抄/
  raw/images/ → raw/图片/
  raw/notes/ → raw/笔记/
  raw/pdfs/ → raw/PDF文件/
  raw/personal/ → raw/个人写作/
- 原因：用户不习惯英文目录名，统一改为中文
2026-04-27 | raw-modify | 将 outputs/ 和 scripts/ 改为中文目录名
- 操作类型：重命名
- 涉及文件：
  outputs/ → 产出/
  scripts/ → 脚本/
- 原因：与 raw/ 子目录同步统一为中文

> ⚠ 注意：本次改动导致 raw/PDF文件/ 中的来源文件丢失（已摄入的毛概实践作业 PDF），知识库已保留全部内容。lint.py 已在 脚本/ 中重建。
2026-04-27 | raw-modify | wiki/ 子目录同步改为中文名
- 操作类型：重命名
- 涉及文件：
  wiki/sources/ → wiki/来源/
  wiki/concepts/ → wiki/概念/
  wiki/entities/ → wiki/实体/
  wiki/synthesis/ → wiki/综合/
  wiki/templates/ → wiki/模板/
  wiki/outputs/ → wiki/输出/
- 原因：用户不习惯英文目录名，统一改为中文
- 同步修复：lint.py、CLAUDE.md、sizheng-report-format-requirements.md 中所有旧路径引用已更新
