---
title: "课后作业：构建Karpathy风格长上下文知识库 · 杭州轨物科技有限公司"
source: "https://thingcom.yuque.com/hhbmft/te650k/fy5gyehqnx0bu0kv?singleDoc="
author:
published:
created: 2026-04-27
description: "课后作业：构建Karpathy风格长上下文知识库适用对..."
tags:
  - "clippings"
---
课后作业：构建Karpathy风格长上下文知识库

适用对象

：物联网/计算机专业大三学生

建议周期

：2-3周

作业形式

：个人/小组（1-2人）

核心理念

：

无向量检索、长上下文LLM直接阅读、Markdown作为唯一存储格式

一、作业背景：为什么不用RAG？

1.1 Karpathy的核心洞察

Andrej Karpathy（OpenAI联合创始人）在2026年提出

"LLM Knowledge Base"

新范式：

"Personal scale knowledgebases don't need RAG. Just make an LLM read the entire knowledgebase, write structured markdown wiki, and maintain it."

传统RAG的问题

：

●

文档分块→向量化→检索Top-K，信息丢失严重

●

跨文档关联推理困难（只能看到检索片段）

●

架构复杂（向量DB+Embedding+重排序）

Karpathy方案的优势

：

●

完美召回

：LLM看到完整知识库，无信息丢失

●

自动关联

：LLM自动发现跨文档概念联系

●

架构极简

：纯Markdown文件，零基础设施

1.2 适用场景判断

| 场景 | 推荐方案 | 原因 |
| --- | --- | --- |
| 个人学习笔记（<50万字） | ✅  Karpathy方案 | 规模小，长上下文可覆盖 |
| 企业级文档（>100万字） | 传统RAG | 规模超上下文窗口 |
| 需要精确引用溯源 | 混合方案 | 长上下文+关键词索引 |
| 多用户协作编辑 | 传统RAG+数据库 | 需要版本控制、权限管理 |

本作业聚焦于个人知识库场景

。

二、系统架构：六阶段管道
┌────────────────────────────────────────────────────────────────┐
│  Stage 1: Ingest (数据摄入层)                                   │
│  └── 原始资料 → raw/目录 (PDF/网页/笔记，零预处理)               │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│  Stage 2: Compile (知识编译层) ⭐ 核心创新                       │
│  └── LLM读取全部raw/ → 生成结构化wiki/                          │
│  └── 自动提取：实体、概念、摘要、双向链接[[concept]]              │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│  Stage 3: Obsidian IDE (可视化层)                               │
│  └── 使用Obsidian打开wiki/目录                                  │
│  └── 享受图谱视图、反向链接、Markdown渲染                        │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│  Stage 4: Query (查询问答层)                                     │
│  └── 用户提问 → LLM阅读整个wiki → 生成答案                       │
│  └── 支持：事实检索、跨文档综合、开放推理                        │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│  Stage 5: Output Filing (输出归档层)                            │
│  └── 问答结果 → 可选保存为新wiki页面                            │
│  └── 知识库自我增强、持续演化                                   │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│  Stage 6: Lint (健康检查层)                                     │
│  └── LLM定期扫描wiki：死链检测、矛盾识别、孤立页面发现           │
│  └── 自动修复建议 → 人工确认                                    │
└────────────────────────────────────────────────────────────────┘

三、功能要求（100分）

3.1 核心功能（85分）

| 模块 | 功能描述 | 技术要点 | 分值 |
| --- | --- | --- | --- |
| Ingest | 支持多格式文档导入 | PDF解析、网页剪藏(Markdown)、图片OCR(可选) | 10分 |
| Compile  ⭐ | LLM自动编译知识库 | 长上下文提示工程、实体识别、链接生成 | 25分 |
| Wiki管理 | Markdown文件组织 | Frontmatter元数据、目录结构、命名规范 | 10分 |
| Query | 长上下文问答 | 整库加载、多轮对话、引用溯源 | 20分 |
| Visualization | 知识图谱展示 | 使用Obsidian或自建图谱可视化 | 10分 |
| Export | 多种格式导出 | PDF/HTML/Markdown导出 | 5分 |
| Documentation | 实验报告 | 架构说明、关键代码、效果对比 | 5分 |

3.2 进阶功能（15分）

| 功能 | 描述 | 分值 |
| --- | --- | --- |
| Incremental Compile | 增量编译：新文档只更新相关wiki页面，不重新生成全部 | 5分 |
| Auto-Lint | 自动健康检查：检测\[\[死链\]\]、矛盾陈述、孤立概念 | 5分 |
| Multi-session Chat | 支持对话历史持久化，基于之前问答继续深入 | 3分 |
| Knowledge Graph Export | 导出为Gephi/D3.js可读的图谱格式 | 2分 |

四、关键技术实现指南

4.1 Compile阶段提示工程（核心）
COMPILATION_PROMPT = """
你是一个知识编译器。请将以下原始资料整理成结构化的Markdown知识库。

## 任务要求：

1. **实体识别**：提取所有重要概念、人名、术语，创建独立页面
2. **自动链接**：使用[[双向链接]]语法连接相关概念
3. **层级结构**：
   - 每个实体一个Markdown文件
   - Frontmatter包含：title, date, tags, sources
   - 正文包含：摘要、详细说明、相关链接、待探索问题
4. **冲突处理**：如果多个来源信息矛盾，保留并标注争议点
5. **索引生成**：创建README.md作为知识库入口

## 输出格式示例：

```markdown
---
title: "注意力机制"
date: 2026-04-08
tags: ["深度学习", "Transformer"]
sources: ["attention-is-all-you-need.pdf", "karpathy-lecture.md"]
---

# 注意力机制

## 摘要
一种在[[深度学习]]中让模型关注输入特定部分的机制...

## 详细说明
...

## 相关概念
- [[Transformer]]
- [[自注意力]]
- [[BERT]]

## 待探索
- [ ] 与RNN的详细对比
原始资料：

{raw\_content}

```
"""

### 4.2 长上下文Query实现

```python
import os
import glob

class KarpathyKnowledgeBase:
    def __init__(self, wiki_dir="wiki/"):
        self.wiki_dir = wiki_dir
        self.context = self._load_wiki()
    
    def _load_wiki(self):
        """加载整个wiki作为上下文"""
        wiki_files = glob.glob(os.path.join(self.wiki_dir, "**/*.md"), recursive=True)
        full_context = []
        for f in wiki_files:
            with open(f, 'r', encoding='utf-8') as file:
                full_context.append(f"\n---\nFILE: {f}\n---\n{file.read()}")
        return "\n".join(full_context)
    
    def query(self, question, chat_history=None):
        """
        长上下文问答：将整个wiki传入LLM
        要求模型基于提供的知识库回答，不依赖预训练知识
        """
        system_prompt = """你是一个基于个人知识库的AI助手。
你拥有以下知识库的全部内容（由用户提供的Markdown文件组成）。
请仅基于这些材料回答问题，如果知识库中没有相关信息，请明确说明。
回答时引用具体文件来源。"""
        
        messages = [
            {"role": "system", "content": system_prompt + "\n\n知识库内容：\n" + self.context},
        ]
        
        if chat_history:
            messages.extend(chat_history)
        
        messages.append({"role": "user", "content": question})
        
        # 调用长上下文LLM (Claude 3.5 Sonnet 200K / GPT-4 Turbo 128K)
        response = llm_chat(messages, max_tokens=4000)
        return response
```

4.3 Lint健康检查
def lint_knowledge_base(wiki_dir):
    """
    扫描知识库问题：
    1. 死链：[[链接]]指向不存在的文件
    2. 孤立页面：没有被其他页面引用的页面
    3. 矛盾陈述：同一实体在不同页面的不一致描述
    4. 空页面：内容过少的页面
    """
    issues = []
    
    # 收集所有链接和页面
    all_pages = set()
    all_links = set()
    
    for md_file in glob.glob(f"{wiki_dir}/**/*.md", recursive=True):
        content = open(md_file).read()
        all_pages.add(os.path.basename(md_file).replace('.md', ''))
        
        # 提取[[双向链接]]
        links = re.findall(r'\[\[(.*?)\]\]', content)
        all_links.update(links)
    
    # 检查死链
    dead_links = all_links - all_pages
    if dead_links:
        issues.append(f"死链发现: {dead_links}")
    
    # 检查孤立页面（可选：主页和索引页面除外）
    orphan_pages = all_pages - all_links - {"README", "Index"}
    if orphan_pages:
        issues.append(f"孤立页面: {orphan_pages}")
    
    # 使用LLM检查内容矛盾（高级）
    contradiction_prompt = f"""
    检查以下知识库内容是否存在矛盾陈述：
    {load_all_content(wiki_dir)}
    
    列出发现的任何不一致之处。
    """
    # llm_check = call_llm(contradiction_prompt)
    
    return issues
六、项目目录结构
karpathy-kb/
├── raw/                          # Stage 1: 原始资料（用户上传）
│   ├── papers/
│   ├── notes/
│   └── webclips/
│
├── wiki/                         # Stage 2: 编译后的知识库（LLM生成）
│   ├── README.md                 # 知识库入口索引
│   ├── concepts/                 # 概念实体页面
│   │   ├── 注意力机制.md
│   │   └── Transformer.md
│   ├── people/                   # 人物页面
│   │   └── Andrej_Karpathy.md
│   └── index/                    # 自动生成的索引
│       └── tags.json
│
├── outputs/                      # Stage 5: 问答输出归档
│   └── sessions/                 # 对话历史
│
├── src/
│   ├── __init__.py
│   ├── config.py                 # 配置(LLM API Key等)
│   ├── ingest.py                 # 文档加载与预处理
│   ├── compiler.py               # ⭐ 核心：知识编译器
│   ├── query_engine.py           # 长上下文问答引擎
│   ├── linter.py                 # 健康检查
│   └── obsidian_compat.py        # Obsidian兼容性处理
│
├── app.py                        # 主程序入口(命令行或Web)
├── requirements.txt
└── README.md                     # 项目说明
八、评分标准

| 维度 | 权重 | 优秀标准 |
| --- | --- | --- |
| Compile质量 | 35% | 实体识别准确、链接合理、结构清晰 |
| Query效果 | 30% | 回答准确、能跨文档综合、引用溯源 |
| 架构简洁性 | 15% | 代码简洁、无冗余组件、符合Karpathy哲学 |
| Obsidian兼容 | 10% | 能在Obsidian中正常展示图谱和链接 |
| 创新与优化 | 10% | 增量编译、Lint检查、额外功能 |

减分项

●

引入不必要的向量数据库（-10分）

●

使用传统RAG架构而非长上下文（-15分）

●

无法在长上下文模型上运行（-20分）

九、实验报告要求

必含内容

1

架构对比分析

（重点）

○

对比传统RAG vs Karpathy方案

○

说明你选择的设计决策

○

讨论长上下文模型的局限性（token成本、延迟）

2

Prompt工程细节

○

展示你的Compilation Prompt

○

解释如何迭代优化Prompt

3

测试案例

○

至少3个问答示例（展示跨文档综合能力）

○

编译前后的对比截图

4

性能评估

○

知识库规模（文档数、总字数、token数）

○

编译耗时、Query响应时间

○

API调用成本估算

5

反思与展望

○

该方案适合什么场景？不适合什么？

○

如果知识库增长到100万字，你会如何调整？

十、提交清单

源代码（GitHub仓库链接）

示例知识库（wiki/目录，至少包含10篇编译后的页面）

实验报告（PDF，含架构图、Prompt、测试案例）

5分钟演示视频（展示：上传→编译→问答→Obsidian查看）

十一、常见问题

Q1: 必须使用Obsidian吗？

A: 推荐但不强制。可以用任何Markdown编辑器，但Obsidian的双向链接图谱能最好展示知识库结构。

Q2: 长上下文API费用太高怎么办？

A: 支持使用国产长文本模型（DeepSeek、Kimi、通义千问），或使用Ollama本地部署长上下文模型（需较高显存）。

Q3: 知识库太大超出上下文窗口怎么办？

A: 这是Karpathy方案的局限性。可以：

●

分层编译：先按主题分库，再建总索引

●

混合方案：长上下文+轻量级关键词索引

Q4: 如何验证Compile质量？

A: 人工检查：

1

随机抽查5个实体页面，看摘要是否准确

2

检查链接是否指向正确页面

3

观察Obsidian图谱是否呈现合理的聚类结构

十二、参考资源

1

Karpathy原帖

（X/Twitter, 2026-04-02）：搜索"Karpathy LLM Knowledge Base"

2

Obsidian

:

[

https://obsidian.md/

](https://obsidian.md/)

作业提交：

第8周周末之前，提交到 keming\_teaching@163.com

作业目标：体验AI时代极简主义知识管理的魅力！

陈科明教授｜2026年4月｜v2.0（纯Karpathy方案）

2 人点赞

2