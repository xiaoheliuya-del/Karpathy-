#!/usr/bin/env python3
"""
report_to_html.py — 将实验报告渲染为精美独立 HTML 文件。

用法：
    python 脚本/report_to_html.py

输出：
    产出/实验报告.html   (可直接浏览器打开，Ctrl+P → PDF)
"""

import re, sys
from pathlib import Path
from datetime import datetime

VAULT = Path(__file__).resolve().parent.parent
MD_PATH = VAULT / "产出" / "实验报告.md"
HTML_PATH = VAULT / "产出" / "实验报告.html"


def parse_md(filepath: Path) -> dict:
    """Parse the report markdown — extract cover, abstract, sections, references."""
    text = filepath.read_text(encoding="utf-8", errors="replace")
    lines = text.split("\n")

    # Strip YAML frontmatter
    m = re.match(r"^---.*?---\s*\n?", text, re.DOTALL)
    if m:
        text = text[m.end():]

    return {"raw": text, "lines": text.split("\n")}


def md_to_html(md_text: str) -> str:
    """Convert markdown to HTML (same style as export.py)."""
    html = md_text

    # Escape HTML
    html = html.replace("&", "&amp;")
    html = html.replace("<", "&lt;")
    html = html.replace(">", "&gt;")

    # Convert wikilinks [[page]] → styled spans
    html = re.sub(r"(?<!!)\[\[([^\]]+)\]\]", r'<span class="wikilink">\1</span>', html)

    # Inline code
    html = re.sub(r"`([^`]+)`", r"<code>\1</code>", html)

    # Bold & italic
    html = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", html)
    html = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html)
    html = re.sub(r"\*(.+?)\*", r"<em>\1</em>", html)

    # External links [text](url)
    html = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" class="ext-link">\1</a>', html)

    # Headings
    html = re.sub(r"^#### (.+)$", r"<h4>\1</h4>", html, flags=re.MULTILINE)
    html = re.sub(r"^### (.+)$", r"<h3>\1</h3>", html, flags=re.MULTILINE)
    html = re.sub(r"^## (.+)$", r"<h2>\1</h2>", html, flags=re.MULTILINE)

    # Tables
    html = re.sub(
        r"\|(.+)\|\n\|[-| ]+\|\n((?:\|.+\|\n?)*)",
        lambda m: _render_table(m.group(0)),
        html,
        flags=re.MULTILINE,
    )

    # Horizontal rules
    html = re.sub(r"^---+", r"<hr>", html, flags=re.MULTILINE)

    # Blockquotes
    html = re.sub(r"^&gt;\s(.+)$", r"<blockquote>\1</blockquote>", html, flags=re.MULTILINE)

    # Lists
    lines = html.split("\n")
    result = []
    in_list = False
    for line in lines:
        s = line.strip()
        if re.match(r"^[-*]\s", s):
            content = re.sub(r"^[-*]\s+", "", s)
            if not in_list:
                result.append("<ul>")
                in_list = True
            result.append(f"<li>{content}</li>")
        else:
            if in_list:
                result.append("</ul>")
                in_list = False
            result.append(line)
    if in_list:
        result.append("</ul>")
    html = "\n".join(result)

    # Code blocks
    html = re.sub(r"```(\w*)\n(.*?)```", lambda m: f"<pre><code>{m.group(2).strip()}</code></pre>", html, flags=re.DOTALL)

    # Paragraphs
    paragraphs = []
    for block in html.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        if re.match(r"^<(h[1-4]|ul|ol|li|pre|blockquote|hr|table|div)", block):
            paragraphs.append(block)
        else:
            block = re.sub(r"(?<!\n)\n(?!\n)", " ", block)
            paragraphs.append(f"<p>{block}</p>")
    html = "\n".join(paragraphs)

    return html


def _render_table(table_text: str) -> str:
    """Render a markdown table to HTML."""
    rows = []
    for line in table_text.strip().split("\n"):
        line = line.strip()
        if line.startswith("|") and "---" not in line:
            cells = [c.strip() for c in line.split("|")[1:-1]]
            rows.append(cells)
    if not rows:
        return table_text
    html = "<table>\n"
    # Header row
    html += "  <thead><tr>" + "".join(f"<th>{c}</th>" for c in rows[0]) + "</tr></thead>\n"
    if len(rows) > 1:
        html += "  <tbody>\n"
        for row in rows[1:]:
            html += "    <tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>\n"
        html += "  </tbody>\n"
    html += "</table>"
    return html


def build_html() -> str:
    """Build the complete standalone HTML."""
    content = MD_PATH.read_text(encoding="utf-8", errors="replace")

    # Strip YAML frontmatter
    m = re.match(r"^---.*?---\s*\n?", content, re.DOTALL)
    if m:
        content = content[m.end():]

    # ── Pre-process cover section ──
    # Keep cover line breaks by inserting HTML <br> before md conversion
    cover_end = content.find("【摘要】")
    if cover_end == -1:
        cover_end = content.find("【摘  要】")
    if cover_end > 0:
        cover_section = content[:cover_end]
        # Replace single newlines in cover with <br>
        lines = cover_section.split("\n")
        processed_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped == "---":
                processed_lines.append("---")
            elif stripped == "":
                processed_lines.append("")
            elif re.match(r'^[《（]', stripped) or re.match(r'^课程实践', stripped) or re.match(r'^20\d{3}', stripped):
                # Cover structural lines
                processed_lines.append(stripped)
            elif re.match(r'^[题型对姓上]', stripped) or re.match(r'^题', stripped):
                # Cover info lines: 题    目：, 姓    名： etc.
                processed_lines.append(stripped)
            else:
                processed_lines.append(stripped)
        # Rejoin with double newlines to preserve as separate paragraphs
        content = "\n\n".join(processed_lines) + "\n\n" + content[cover_end:]

    # ── Split into sections by 一、二、三、…… (plain text, no ##) ──
    section_pattern = re.compile(
        r'^((?:一|二|三|四|五|六|七)、[^\n]+)$',
        re.MULTILINE
    )
    parts = section_pattern.split(content)

    # parts[0] = cover + abstract (everything before first section heading)
    cover_abstract_md = parts[0] if parts else ""
    cover_abstract_html = md_to_html(cover_abstract_md)

    # Post-process abstract block: detect 【摘  要】 in paragraphs
    # The abstract text starts after 【摘  要】 and goes until 【关键词】
    abstract_match = re.search(r'<p>(【摘\s*要】)(.*?)</p>', cover_abstract_html, re.DOTALL)
    if abstract_match:
        abstract_text = abstract_match.group(2).strip()
        cover_abstract_html = cover_abstract_html.replace(
            abstract_match.group(0),
            f'<div class="abstract-block"><h3>📝 摘要</h3><p>{abstract_text}</p>'
        )
    # Handle 【关键词】
    kw_match = re.search(r'<p>【关键词】(.*?)</p>', cover_abstract_html)
    if kw_match:
        kw_text = kw_match.group(1).strip()
        cover_abstract_html = cover_abstract_html.replace(
            kw_match.group(0),
            f'<h3 style="margin-top:16px;">🔑 关键词</h3><p>{kw_text}</p></div>'
        )
    # Remove 【正文】 marker
    cover_abstract_html = re.sub(r'<p>【正文】</p>', '', cover_abstract_html)

    # Process each section
    section_htmls = []
    for i in range(1, len(parts), 2):
        heading = parts[i].strip()  # "一、架构对比分析"
        body = parts[i+1] if i+1 < len(parts) else ""
        body_html = md_to_html(body.strip())
        # Generate section id
        sec_idx = (i+1)//2
        sec_id = f"sec{sec_idx}"
        section_htmls.append(
            f'<div class="section-card" id="{sec_id}">\n'
            f'  <h2 class="section-title">{heading}</h2>\n'
            f'  {body_html}\n'
            f'</div>'
        )

    body_html = cover_abstract_html + "\n\n" + "\n\n".join(section_htmls)

    # Post-process inside sections
    body_html = re.sub(r"<h3>([^<]+)</h3>", r'<h3 class="sub-title">\1</h3>', body_html)
    body_html = re.sub(r"<h4>([^<]+)</h4>", r'<h4 class="sub-sub-title">\1</h4>', body_html)
    body_html = re.sub(r"<table>", r'<div class="table-wrap"><table>', body_html)
    body_html = re.sub(r"</table>", r"</table></div>", body_html)
    body_html = re.sub(r"<blockquote>", r'<blockquote class="note">', body_html)

    # Highlight test case sections
    body_html = re.sub(
        r'(<p>(?:问题|回答要点)[^<]*</p>)',
        lambda m: f'<div class="test-case">{m.group(1)}',
        body_html
    )
    # Close test-case divs at appropriate points
    body_html = re.sub(
        r'(<p>涉及来源[^<]*</p>)',
        lambda m: f'{m.group(1)}</div>',
        body_html
    )

    # Confidence notes
    body_html = re.sub(
        r'(<p>⚠[^<]*</p>)',
        lambda m: f'<div class="confidence-note"><strong>⚠ Confidence Notes</strong><br>{m.group(1)[3:-4]}</div>',
        body_html
    )

    # Wrap 参考文献 in a section card
    body_html = re.sub(
        r'(<h2 class="section-title">参考文献</h2>)',
        r'</div><div class="section-card" id="refs">\1',
        body_html
    )
    # Style reference items
    body_html = re.sub(r'<p>\[(\d+)\]', r'<p class="refs">[\1', body_html)

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    HTML = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>实验报告：构建 Karpathy 风格知识库</title>
<style>
  :root {{
    --bg: #f5f7fa;
    --card: #ffffff;
    --text: #1a1a2e;
    --muted: #6b7280;
    --border: #e5e7eb;
    --accent: #2563eb;
    --accent-light: #eff6ff;
    --code-bg: #f4f4f5;
    --tag-bg: #f0f0f0;
    --green: #059669;
    --orange: #d97706;
  }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    font-family: -apple-system, "Noto Sans SC", "Microsoft YaHei", sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.8;
    max-width: 960px;
    margin: 0 auto;
    padding: 30px 20px;
  }}
  .header {{
    background: linear-gradient(135deg, #1e3a5f, #2563eb);
    color: white;
    border-radius: 12px;
    padding: 40px;
    margin-bottom: 30px;
    text-align: center;
  }}
  .header h1 {{ font-size: 26px; margin-bottom: 8px; }}
  .header .subtitle {{ font-size: 16px; opacity: 0.9; }}
  .header .meta {{ margin-top: 18px; font-size: 14px; opacity: 0.85; }}
  .header .meta span {{ display: inline-block; margin: 4px 12px; }}

  /* Cover section */
  .cover {{
    background: var(--card);
    border: 2px solid var(--border);
    border-radius: 12px;
    padding: 48px 36px;
    margin-bottom: 30px;
    text-align: center;
    page-break-inside: avoid;
  }}
  .cover-course {{ font-size: 20px; font-weight: bold; margin-bottom: 4px; }}
  .cover-semester {{ font-size: 18px; font-weight: bold; margin-bottom: 4px; }}
  .cover-report {{ font-size: 20px; font-weight: bold; margin: 16px 0 24px; padding: 12px 0; border-top: 2px solid var(--border); border-bottom: 2px solid var(--border); }}
  .cover-info {{ font-size: 15px; margin: 6px 0; color: var(--muted); }}
  .cover-date {{ font-size: 15px; margin-top: 24px; }}

  /* Abstract block */
  .abstract-block {{
    background: var(--accent-light);
    border-left: 4px solid var(--accent);
    border-radius: 0 8px 8px 0;
    padding: 20px 24px;
    margin-bottom: 24px;
  }}
  .abstract-block h3 {{ color: var(--accent); font-size: 16px; margin-bottom: 8px; }}

  /* Section styling */
  .section-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 24px 28px;
    margin-bottom: 20px;
    page-break-inside: avoid;
  }}
  h2.section-title {{
    font-size: 20px;
    color: var(--accent);
    padding-bottom: 8px;
    border-bottom: 2px solid var(--accent-light);
    margin-bottom: 14px;
  }}
  h3.sub-title {{ font-size: 17px; color: #374151; margin: 16px 0 8px; }}
  h4.sub-sub-title {{ font-size: 15px; color: #4b5563; margin: 12px 0 6px; }}

  /* Body elements */
  p {{ margin: 8px 0; text-align: justify; font-size: 15px; }}
  ul, ol {{ margin: 6px 0 6px 22px; }}
  li {{ margin: 3px 0; font-size: 15px; }}
  code {{
    background: var(--code-bg);
    padding: 2px 5px;
    border-radius: 4px;
    font-size: 13px;
    font-family: "SF Mono", "Consolas", monospace;
  }}
  pre {{
    background: #1e293b;
    color: #e2e8f0;
    padding: 14px 16px;
    border-radius: 8px;
    overflow-x: auto;
    margin: 10px 0;
    font-size: 13px;
    line-height: 1.6;
  }}
  pre code {{ background: none; padding: 0; color: inherit; }}

  blockquote.note {{
    border-left: 3px solid var(--accent);
    background: var(--accent-light);
    padding: 10px 14px;
    margin: 10px 0;
    border-radius: 0 6px 6px 0;
    color: #4b5563;
    font-size: 14px;
  }}
  hr {{ margin: 20px 0; border: none; border-top: 1px solid var(--border); }}

  .wikilink {{
    color: var(--accent);
    text-decoration: none;
    border-bottom: 1px dashed var(--accent);
    font-weight: 500;
  }}
  .ext-link {{ color: var(--green); text-decoration: none; }}
  .ext-link:hover {{ text-decoration: underline; }}

  .table-wrap {{ overflow-x: auto; margin: 10px 0; }}
  table {{
    border-collapse: collapse;
    width: 100%;
    font-size: 14px;
    min-width: 500px;
  }}
  th, td {{
    border: 1px solid var(--border);
    padding: 8px 10px;
    text-align: left;
  }}
  th {{ background: var(--tag-bg); font-weight: 600; }}

  /* Test case highlighting */
  .test-case {{
    background: #faf5ff;
    border: 1px solid #e9d5ff;
    border-radius: 8px;
    padding: 16px 20px;
    margin: 12px 0;
  }}
  .test-case .q {{ font-weight: 600; color: #7c3aed; }}
  .test-case .a {{ margin-top: 6px; }}

  /* References */
  .refs {{ font-size: 13px; color: var(--muted); }}
  .refs p {{ margin: 3px 0; font-size: 13px; }}

  /* Confidence note */
  .confidence-note {{
    background: #fffbeb;
    border: 1px solid #fde68a;
    border-radius: 8px;
    padding: 14px 18px;
    margin: 14px 0;
    font-size: 14px;
  }}
  .confidence-note strong {{ color: var(--orange); }}

  .footer {{
    text-align: center;
    padding: 30px;
    color: var(--muted);
    font-size: 12px;
    border-top: 1px solid var(--border);
    margin-top: 30px;
  }}

  @media print {{
    body {{ background: white; padding: 10px; }}
    .header {{ background: #1e3a5f !important; -webkit-print-color-adjust: exact; }}
    .section-card {{ break-inside: avoid; border: 1px solid #ddd; }}
  }}
</style>
</head>
<body>

<div class="header">
  <h1>实验报告：构建 Karpathy 风格知识库</h1>
  <p class="subtitle">从 RAG 解释器到 LLM 编译器的范式升级</p>
  <div class="meta">
    <span>👥 祝一帆 · 骆子聪</span>
    <span>📚 24010302 · 24010305</span>
    <span>🧑‍🏫 陈科明</span>
    <span>📅 2026年4月</span>
  </div>
</div>

<div class="cover">
  <p class="cover-course">《习近平新时代中国特色社会主义思想概论》</p>
  <p class="cover-semester">（2025-2026-2）学期</p>
  <p class="cover-report">课程实践调研报告</p>
  <p class="cover-info">题    目：构建Karpathy风格长上下文知识库</p>
  <p class="cover-info">姓    名：祝一帆、骆子聪</p>
  <p class="cover-info">对应学号：24010302、24010305</p>
  <p class="cover-info">任课教师：陈科明</p>
  <p class="cover-info">上课时间：周三第3-5节</p>
  <p class="cover-date">2026年4月</p>
</div>

<div id="toc" class="section-card">
  <h2 class="section-title">📖 目录</h2>
  <ul>
    <li><a href="#sec1">一、架构对比分析：传统 RAG vs Karpathy LLM Wiki</a></li>
    <li><a href="#sec2">二、系统架构设计</a></li>
    <li><a href="#sec3">三、Prompt 工程细节</a></li>
    <li><a href="#sec4">四、QUERY 测试案例</a></li>
    <li><a href="#sec5">五、性能评估</a></li>
    <li><a href="#sec6">六、反思与展望</a></li>
    <li><a href="#sec7">七、实验结论</a></li>
    <li><a href="#refs">参考文献</a></li>
  </ul>
</div>

{body_html}

<div class="footer">
  <p>由 report_to_html.py 自动生成 | 适用浏览器打印 (Ctrl+P) → 另存为 PDF</p>
</div>

</body>
</html>"""

    return HTML


def main():
    html = build_html()
    HTML_PATH.parent.mkdir(parents=True, exist_ok=True)
    HTML_PATH.write_text(html, encoding="utf-8")
    print(f"OK. Report HTML generated: {HTML_PATH.relative_to(VAULT)} ({len(html)//1024} KB)")


if __name__ == "__main__":
    main()
