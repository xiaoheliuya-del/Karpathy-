#!/usr/bin/env python3
"""Generate experiment report as Word document"""
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import os

doc = Document()

# ── Page setup ──
section = doc.sections[0]
section.page_width = Cm(21.0)
section.page_height = Cm(29.7)
section.top_margin = Cm(2.54)
section.bottom_margin = Cm(2.54)
section.left_margin = Cm(3.17)
section.right_margin = Cm(3.17)


def set_run_font(run, name="宋体", size=12, bold=False):
    run.font.size = Pt(size)
    run.font.name = name
    run.bold = bold
    r = run._element
    rPr = r.find(qn("w:rPr"))
    if rPr is None:
        rPr = OxmlElement("w:rPr")
        r.insert(0, rPr)
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:eastAsia"), name)
    rFonts.set(qn("w:ascii"), name)
    rFonts.set(qn("w:hAnsi"), name)


def add_p(text, font_name="宋体", font_size=12, bold=False,
          alignment=WD_ALIGN_PARAGRAPH.CENTER, space_before=0,
          space_after=0, line_spacing=1.5, first_indent=None):
    p = doc.add_paragraph()
    p.alignment = alignment
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    if first_indent:
        p.paragraph_format.first_line_indent = Cm(first_indent)
    run = p.add_run(text)
    set_run_font(run, font_name, font_size, bold)
    return p


def add_blank(n=1):
    for _ in range(n):
        add_p("", font_size=10)


# ═══════════════ COVER ═══════════════

logo = "raw/图片/hud_logo.png"

if os.path.exists(logo):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(logo, width=Cm(9.5))

add_blank(1)

add_p("《习近平新时代中国特色社会主义思想概论》", font_size=18, bold=True)
add_p("（2025-2026-2）学期", font_size=18, bold=True)
add_p("课程实践调研报告", font_size=18, bold=True, space_after=20)

add_blank(1)

cover_data = [
    ("题    目：", "构建Karpathy风格长上下文知识库\n——从RAG解释器到LLM编译器的范式升级"),
    ("姓    名：", "祝一帆、骆子聪"),
    ("对应学号：", "24010302、24010305"),
    ("任课教师：", "陈科明"),
    ("上课时间：", "周三第3-5节"),
]
for label, value in cover_data:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.8
    r1 = p.add_run(label)
    set_run_font(r1, "微软雅黑", 14)
    r2 = p.add_run(value)
    set_run_font(r2, "微软雅黑", 14)
    r2.underline = True
    set_run_font(r2, "微软雅黑", 14)

add_blank(2)
add_p("2026年4月", font_size=14, space_before=10)

doc.add_page_break()

# ═══════════════ BODY ═══════════════

add_p("构建Karpathy风格长上下文知识库", font_size=16, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
add_p("——从RAG解释器到LLM编译器的范式升级", font_size=12, alignment=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.line_spacing = 1.5
r1 = p.add_run("姓名：祝一帆、骆子聪")
set_run_font(r1, "宋体", 10.5)
r2 = p.add_run("    学号：24010302、24010305")
set_run_font(r2, "宋体", 10.5)

doc.add_paragraph()

# Abstract
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.LEFT
p.paragraph_format.line_spacing = 1.5
r = p.add_run("【摘  要】")
set_run_font(r, "黑体", 14, True)

abstract = (
    "2026年4月，Andrej Karpathy提出“LLM Wiki”新范式，主张在个人知识库场景中以“编译器模式”替代传统RAG的“解释器模式”。"
    "本实验基于Karpathy方案，以杭州电子科技大学物联网/计算机专业课程为背景，搭建了一套完整的三层架构知识库系统（raw/ → wiki/ → 产出/），"
    "实现了INGEST（摄入）、QUERY（查询）、LINT（健康检查）三大核心操作流程。"
    "实验验证了该方案在小于50K tokens规模下相比传统RAG具有架构更简洁、知识可累积、跨文档关联能力更强的优势。"
    "本实验产出一个含74个wiki页面、164条wikilinks、38个原始素材的知识库，以及配套的CLAUDE.md行为契约、lint.py健康检查脚本等完整工具链。"
)
p2 = doc.add_paragraph()
p2.alignment = WD_ALIGN_PARAGRAPH.LEFT
p2.paragraph_format.first_line_indent = Cm(0.74)
p2.paragraph_format.line_spacing = 1.5
r = p2.add_run(abstract)
set_run_font(r, "宋体", 10.5)

# Keywords
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.LEFT
p.paragraph_format.line_spacing = 1.5
r = p.add_run("【关键词】")
set_run_font(r, "黑体", 14, True)
r2 = p.add_run("Karpathy LLM Wiki；RAG；长上下文；知识编译；Obsidian；知识管理")
set_run_font(r2, "宋体", 10.5)

add_p("【正文】", font_name="黑体", font_size=14, bold=True,
      alignment=WD_ALIGN_PARAGRAPH.LEFT, space_before=6)

# ── Content sections ──
content = [
    ("一、架构对比分析：传统RAG vs Karpathy LLM Wiki", [
        ("1、研究背景",
         "2026年4月，Andrej Karpathy（OpenAI联合创始人）在X平台发布了一条引发广泛关注的推文，并同步公开了llm-wiki.md设计文档，提出了“LLM Knowledge Base”新范式。这一观点迅速在开发者社区引发热议，GitHub上相关衍生项目一周内获得超5000星，被多家科技媒体称为“RAG架构的范式级挑战”。\n\n"
         "Karpathy的核心洞察在于：传统RAG在个人知识库规模下存在根本性的效率问题。他在推文中指出，自己的知识库已增长到约100条条目、40万词，但LLM通过自动维护索引文件和摘要，仍然能够高效地读取所有重要内容——根本不需要“花哨的RAG”。他进一步尖锐地批评道：“LLM在每次回答问题时都在从头重新发现知识，没有积累。”\n\n"
         "这一洞察的本质是计算模型的转换。传统RAG是“解释器模式”（Interpreter Pattern）——每次查询都动态检索、动态合成，知识无状态；而Karpathy方案是“编译器模式”（Compiler Pattern）——在摄入阶段一次性完成知识的提取、关联和结构化，查询时直接读取编译产物。"),
        ("2、架构对比",
         "传统RAG与Karpathy方案在知识存储、信息检索、知识持久化等七个维度上存在根本差异。传统RAG依赖向量数据库（如Chroma、Pinecone），每次查询重新检索Top-K片段，知识无状态；Karpathy方案则以纯Markdown文件存储，LLM直接阅读整库或索引，每次摄入永久写入知识库。在跨文档关联方面，RAG只能看到检索片段，而Karpathy方案通过wikilinks自动建立网状关联。"),
        ("3、编译器 vs 解释器",
         "编译器模式的核心优势在于“编译一次，多次使用”。在传统RAG中，每次查询从头开始，没有知识积累。而在Karpathy方案中，摄入时产生永久性的知识资产。\n\n"
         "更重要的是“复利效应”（Compounding）。Karpathy特别强调：第100个来源的处理是建立在前99个来源已蒸馏的知识之上的。在LLM Wiki中，每一条新知识都会触发对已有知识的重新审视和链接强化。知识库不是在“堆积”，而是在“生长”。"),
    ]),
    ("二、系统架构设计", [
        ("1、整体架构",
         "本实验搭建的三层架构严格遵循Karpathy的设计哲学。vault/根目录下分raw/（原始素材层，LLM只读）、wiki/（知识管理层，LLM完全读写）、产出/（产出层）三大区域。wiki/下细分来源（28篇，每篇附SHA-256哈希）、概念（30个，含aliases中英文别名）、实体（14个）、综合、模板（6个）、输出六个子目录。脚本/目录包含lint.py（9项健康检查）、query.py（多轮对话引擎）、export.py、graph_export.py四个工具脚本。"),
        ("2、三大核心操作流程",
         "INGEST（摄入）为11步标准流程，从读取raw原文开始，经过SHA-256哈希校验、用户确认、创建来源页、概念名称对齐检查、创建/更新概念页、创建/更新实体页、更新索引、检查开放问题，最后记录日志。QUERY（查询）为5步流程，支持多轮对话和会话持久化。LINT（健康检查）实现9项自动检测。"),
    ]),
    ("三、Prompt工程细节", [
        ("1、Schema层：CLAUDE.md的设计哲学",
         "本实验不依赖一次性Prompt，而是将全部操作规范写入CLAUDE.md（行为契约文件），LLM在每次对话时自动加载此文件作为系统指令。这是Karpathy方案中“Schema层”的实际体现。CLAUDE.md共14节，按操作类型分节，每节包含触发词、执行步骤和注意事项。"),
        ("2、Prompt迭代历程",
         "本实验的CLAUDE.md经历了五次重要迭代。v1使用英文slug命名；v2改为中文文件名+aliases机制；v3修复了Obsidian兼容性Bug——将<slug>改为[slug]；v4增加了SHA-256哈希校验机制；v5增加了概念对齐检查，通过slug和aliases双重匹配避免概念重复创建。"),
    ]),
    ("四、测试案例", [
        ("1、传统礼仪的现代性转化",
         "本实验验证了知识库能够正确回答关于传统礼仪转化的问题，回答引用了来源页和概念页。来源：传统礼仪现代性转化（confidence: low）"),
        ("2、AI工具对大学生独立思考的影响",
         "知识库能够识别出思维外包、理性懒惰、清醒的沉溺、认知范式转变四种侵蚀机制，并溯源到调研报告。来源：AI工具认知影响调研报告（confidence: low）"),
        ("3、思政课报告的标准格式",
         "知识库能够准确提取学校官方的排版规范，包括封面要求、摘要格式、标题层级等。来源：思政课报告格式要求（confidence: low）"),
    ]),
]

for sec_title, subs in content:
    add_p(sec_title, font_name="宋体", font_size=14, bold=True,
          alignment=WD_ALIGN_PARAGRAPH.LEFT, space_before=12, space_after=6)
    for sub_title, body in subs:
        add_p(sub_title, font_name="宋体", font_size=12,
              alignment=WD_ALIGN_PARAGRAPH.LEFT, space_before=6, space_after=3)
        for para in body.split("\n\n"):
            para = para.strip()
            if not para:
                continue
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Cm(0.74)
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_after = Pt(3)
            r = p.add_run(para)
            set_run_font(r, "宋体", 10.5)

# ── References ──
doc.add_page_break()
add_p("参考文献", font_name="宋体", font_size=12, bold=True,
      alignment=WD_ALIGN_PARAGRAPH.LEFT, space_after=8)

refs = [
    "[1] Karpathy, A. LLM Knowledge Base. GitHub Gist, 2026-04.",
    "[2] Data Science Dojo. LLM Wiki Tutorial, 2026.",
    "[3] VentureBeat. Karpathy shares LLM Wiki architecture, 2026-04.",
    "[4] Atlan. LLM Wiki vs RAG: Enterprise Reality, 2026.",
    "[5] 阿里云开发者社区. Karpathy LLM Wiki：从解释器到编译器, 2026.",
    "[6] 陈科明. 思政课报告格式要求. 杭州电子科技大学, 2026.",
]
for ref in refs:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(ref)
    set_run_font(r, "宋体", 9)

# ── Save ──
out_dir = "产出"
os.makedirs(out_dir, exist_ok=True)
out_path = os.path.join(out_dir, "实验报告.docx")
doc.save(out_path)
print(f"OK: {out_path}")
print(f"Size: {os.path.getsize(out_path)/1024:.0f} KB")
