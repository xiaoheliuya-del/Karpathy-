#!/usr/bin/env python3
"""
export.py — Export wiki/ to a single HTML file (printable to PDF).

Usage:
    python 脚本/export.py

Output:
    产出/edu-knowledge-base.html    (可直接在浏览器中打开 → Ctrl+P 打印为 PDF)

Features:
    - 将所有 wiki/ 页面合并为单个 HTML 文件
    - [[wikilink]] 自动转换为锚点链接
    - 自动生成目录 (TOC)
    - 保留 Frontmatter 元数据作为卡片头部
    - 打印样式优化 (适合导出 PDF)
"""

import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

# ── Fix Windows console encoding ──
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# ── Configuration ──────────────────────────────────────────────────────────

VAULT = Path(__file__).resolve().parent.parent
WIKI = VAULT / "wiki"
OUTPUT_DIR = VAULT / "产出"
TIMESTAMP = datetime.now().strftime("%Y-%m-%d %H:%M")

# Files / dirs to exclude
SYSTEM_FILES = {"log.md", "index.md", "overview.md", "QUESTIONS.md"}
SYSTEM_DIRS = {"模板", "输出"}

# ── Markdown Helpers ───────────────────────────────────────────────────────

def convert_wikilinks(text: str) -> str:
    """Convert [[page]] / [[page|alias]] → anchor links."""
    def _replacer(m):
        target = m.group(1)
        alias = None
        if "|" in target:
            target, alias = target.split("|", 1)
        display = alias or target
        anchor = re.sub(r"[^\w一-鿿\-]", "", target)
        return f'<a href="#{anchor}" class="wikilink">{display}</a>'
    return re.sub(r"(?<!!)\[\[([^\]]+)\]\]", _replacer, text)


def strip_frontmatter(content: str) -> tuple[str, dict]:
    """Strip YAML frontmatter, return (body, metadata_dict)."""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", content, re.DOTALL)
    meta = {}
    if m:
        for line in m.group(1).split("\n"):
            kv = line.split(":", 1)
            if len(kv) == 2:
                key = kv[0].strip()
                value = kv[1].strip().strip('"').strip("'")
                meta[key] = value
        content = content[m.end():]
    return content.strip(), meta


def md_to_html(md_text: str) -> str:
    """
    Minimal Markdown → HTML converter (no external deps needed).
    Supports: headings, bold, italic, lists, code, links, paragraphs.
    """
    html = md_text

    # Escape HTML tags in content (prevent XSS / render issues)
    html = html.replace("&", "&amp;")
    html = html.replace("<", "&lt;")
    html = html.replace(">", "&gt;")

    # Convert wikilinks first
    html = convert_wikilinks(html)

    # Inline code
    html = re.sub(r"`([^`]+)`", r"<code>\1</code>", html)

    # Bold & italic
    html = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", html)
    html = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html)
    html = re.sub(r"\*(.+?)\*", r"<em>\1</em>", html)

    # Images: ![[image.png]] → <img>
    html = re.sub(r"!\[\[([^\]]+)\]\]", r'<img src="../\1" alt="\1" class="embed-img" loading="lazy">', html)

    # External links [text](url)
    html = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" class="external-link">\1</a>', html)

    # Headings (需要放在前面，避免被段落包裹)
    html = re.sub(r"^#### (.+)$", r"<h4>\1</h4>", html, flags=re.MULTILINE)
    html = re.sub(r"^### (.+)$", r"<h3>\1</h3>", html, flags=re.MULTILINE)
    html = re.sub(r"^## (.+)$", r"<h2>\1</h2>", html, flags=re.MULTILINE)

    # Horizontal rules
    html = re.sub(r"^---+\s*$", r"<hr>", html, flags=re.MULTILINE)

    # Blockquotes
    html = re.sub(r"^&gt; (.+)$", r"<blockquote>\1</blockquote>", html, flags=re.MULTILINE)

    # Unordered lists (simple: lines starting with - or *)
    lines = html.split("\n")
    result = []
    in_list = False
    for line in lines:
        stripped = line.strip()
        if re.match(r"^[-*]\s", stripped):
            content = re.sub(r"^[-*]\s+", "", stripped)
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

    # Code blocks (```...```)
    html = re.sub(
        r"```(\w*)\n(.*?)```",
        lambda m: f"<pre><code>{m.group(2).strip()}</code></pre>",
        html,
        flags=re.DOTALL,
    )
    # Indented code blocks (4 spaces)
    html = re.sub(
        r"(?:^|(?<=\n))((?: {4}[^\n]*\n?)+)",
        lambda m: f"<pre><code>{m.group(1).strip()}</code></pre>\n",
        html,
    )

    # Paragraphs: wrap remaining text in <p>
    paragraphs = []
    for block in html.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        # Skip if already wrapped in block-level tags
        if re.match(r"^<(h[1-4]|ul|ol|li|pre|blockquote|hr|table)", block):
            paragraphs.append(block)
        else:
            # Clean up single newlines within paragraphs
            block = re.sub(r"(?<!\n)\n(?!\n)", " ", block)
            paragraphs.append(f"<p>{block}</p>")
    html = "\n".join(paragraphs)

    return html


# ── File Collection ────────────────────────────────────────────────────────

REPORT_DIR = VAULT / "产出"

def collect_pages() -> list[tuple[Path, str, dict, str]]:
    """
    Collect all wiki/ content files + 产出/实验报告.md.
    Returns list of (path, relative_path_str, metadata, body_markdown).
    """
    pages = []
    for p in sorted(WIKI.rglob("*.md")):
        rel = p.relative_to(WIKI)
        parts = rel.parts
        if len(parts) >= 1 and parts[0] in SYSTEM_DIRS:
            continue
        if p.name in SYSTEM_FILES:
            continue
        raw = p.read_text(encoding="utf-8", errors="replace")
        body, meta = strip_frontmatter(raw)
        pages.append((p, str(rel.as_posix()), meta, body))

    # Also include 产出/实验报告.md if it exists
    report_md = REPORT_DIR / "实验报告.md"
    if report_md.exists():
        raw = report_md.read_text(encoding="utf-8", errors="replace")
        body, meta = strip_frontmatter(raw)
        pages.append((report_md, "产出/实验报告", meta, body))

    return pages


# ── HTML Template ──────────────────────────────────────────────────────────

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>知识库导出 — {timestamp}</title>
<style>
  :root {{
    --bg: #fafafa;
    --card-bg: #ffffff;
    --text: #1a1a1a;
    --text-muted: #666;
    --border: #e0e0e0;
    --accent: #2563eb;
    --accent-light: #eff6ff;
    --code-bg: #f4f4f5;
    --tag-bg: #f0f0f0;
  }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    font-family: -apple-system, "Noto Sans SC", "Microsoft YaHei", sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.7;
    max-width: 960px;
    margin: 0 auto;
    padding: 20px;
  }}

  /* ── Header ── */
  .header {{
    text-align: center;
    padding: 40px 0 30px;
    border-bottom: 2px solid var(--border);
    margin-bottom: 30px;
  }}
  .header h1 {{ font-size: 28px; color: var(--accent); }}
  .header p {{ color: var(--text-muted); font-size: 14px; margin-top: 8px; }}

  /* ── TOC ── */
  .toc {{
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 20px 24px;
    margin-bottom: 30px;
  }}
  .toc h2 {{ font-size: 18px; margin-bottom: 12px; }}
  .toc ul {{ list-style: none; padding: 0; columns: 2; column-gap: 30px; }}
  .toc li {{ margin: 4px 0; }}
  .toc a {{
    color: var(--accent);
    text-decoration: none;
    font-size: 14px;
  }}
  .toc a:hover {{ text-decoration: underline; }}
  .toc .toc-meta {{
    font-size: 12px;
    color: var(--text-muted);
    margin-left: 6px;
  }}

  /* ── Page Cards ── */
  .page {{
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 24px 28px;
    margin-bottom: 20px;
    page-break-inside: avoid;
  }}
  .page h2 {{
    font-size: 22px;
    margin-bottom: 4px;
    color: var(--accent);
  }}
  .page-meta {{
    font-size: 12px;
    color: var(--text-muted);
    margin-bottom: 16px;
    padding-bottom: 12px;
    border-bottom: 1px solid var(--border);
  }}
  .page-meta .tag {{
    display: inline-block;
    background: var(--tag-bg);
    padding: 1px 8px;
    border-radius: 4px;
    margin: 2px 3px;
    font-size: 11px;
  }}

  /* ── Content ── */
  .content h3 {{ font-size: 17px; margin: 18px 0 8px; }}
  .content h4 {{ font-size: 15px; margin: 14px 0 6px; }}
  .content p {{ margin: 8px 0; text-align: justify; }}
  .content ul, .content ol {{ margin: 6px 0 6px 20px; }}
  .content li {{ margin: 3px 0; }}
  .content code {{
    background: var(--code-bg);
    padding: 2px 5px;
    border-radius: 3px;
    font-size: 13px;
    font-family: "SF Mono", "Consolas", monospace;
  }}
  .content pre {{
    background: var(--code-bg);
    padding: 14px 16px;
    border-radius: 6px;
    overflow-x: auto;
    margin: 10px 0;
    font-size: 13px;
    line-height: 1.5;
  }}
  .content pre code {{ background: none; padding: 0; }}
  .content blockquote {{
    border-left: 3px solid var(--accent);
    background: var(--accent-light);
    padding: 10px 14px;
    margin: 10px 0;
    border-radius: 0 4px 4px 0;
    color: #444;
  }}
  .content hr {{ margin: 20px 0; border: none; border-top: 1px solid var(--border); }}
  .content a.wikilink {{
    color: var(--accent);
    text-decoration: none;
    border-bottom: 1px dashed var(--accent);
  }}
  .content a.external-link {{ color: #059669; }}
  .content img.embed-img {{ max-width: 100%; height: auto; border-radius: 4px; margin: 10px 0; }}
  .content table {{
    border-collapse: collapse;
    width: 100%;
    margin: 10px 0;
    font-size: 14px;
  }}
  .content th, .content td {{
    border: 1px solid var(--border);
    padding: 8px 10px;
    text-align: left;
  }}
  .content th {{ background: var(--tag-bg); font-weight: 600; }}

  /* ── Footer ── */
  .footer {{
    text-align: center;
    padding: 30px 0;
    color: var(--text-muted);
    font-size: 12px;
    border-top: 1px solid var(--border);
    margin-top: 30px;
  }}

  /* ── Print Styles ── */
  @media print {{
    body {{ background: white; padding: 0; max-width: 100%; }}
    .page {{ break-inside: avoid; border: 1px solid #ddd; }}
    .toc ul {{ columns: 1; }}
    .header {{ padding: 20px 0; }}
  }}
</style>
</head>
<body>

<div class="header">
  <h1>Karpathy LLM Wiki — 知识库导出</h1>
  <p>生成时间：{timestamp} | 共 {page_count} 个页面</p>
</div>

<div class="toc">
  <h2>📖 目录</h2>
  <ul>
{toc_items}
  </ul>
</div>

{page_content}

<div class="footer">
  <p>由 export.py 自动生成 | 适用浏览器打印 (Ctrl+P) → 另存为 PDF</p>
</div>

</body>
</html>"""


# ── Main ───────────────────────────────────────────────────────────────────

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    pages = collect_pages()
    if not pages:
        print("No pages found.")
        return

    # Sort: 来源 → 概念 → 实体 → 综合 → 其他
    dir_order = {"来源": 0, "概念": 1, "实体": 2, "综合": 3}
    pages.sort(key=lambda x: (dir_order.get(x[2].get("type", ""), 9), x[1]))

    toc_lines = []
    content_blocks = []

    for path, rel, meta, body_md in pages:
        # TOC entry
        title = meta.get("title", path.stem)
        anchor = re.sub(r"[^\w一-鿿\-]", "", path.stem)
        type_tag = meta.get("type", "")
        toc_lines.append(
            f'    <li><a href="#{anchor}">{title}</a>'
            f'<span class="toc-meta">[{rel}]</span></li>'
        )

        # Meta display
        meta_html = ""
        meta_parts = []
        if "date" in meta:
            meta_parts.append(f"📅 {meta['date']}")
        if type_tag:
            meta_parts.append(f"🏷 {type_tag}")
        if "source_count" in meta:
            meta_parts.append(f"📚 {meta['source_count']} sources")
        if "confidence" in meta:
            meta_parts.append(f" confidence: {meta['confidence']}")
        if meta_parts:
            meta_html = f'<div class="page-meta">{" | ".join(meta_parts)}'

        # Tags
        if "tags" in meta and meta["tags"]:
            tags_str = meta["tags"]
            if isinstance(tags_str, str):
                tags_list = [t.strip().strip("[]").strip('"') for t in tags_str.split(",")]
            else:
                tags_list = []
            if tags_list:
                meta_html += '<br>' + "".join(f'<span class="tag">{t}</span>' for t in tags_list)
        if meta_html:
            meta_html += "</div>"

        # Convert body
        body_html = md_to_html(body_md)

        content_blocks.append(
            f'<div class="page" id="{anchor}">\n'
            f'  <h2>{title}</h2>\n'
            f'  {meta_html}\n'
            f'  <div class="content">\n{body_html}\n  </div>\n'
            f"</div>"
        )

    # Render final HTML
    html = HTML_TEMPLATE.format(
        timestamp=TIMESTAMP,
        page_count=len(pages),
        toc_items="\n".join(toc_lines),
        page_content="\n\n".join(content_blocks),
    )

    out_path = OUTPUT_DIR / "edu-knowledge-base.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"✅ 导出成功: {out_path.relative_to(VAULT)}")
    print(f"   共 {len(pages)} 个页面，{(len(html) / 1024):.0f} KB")
    print(f"   在浏览器中打开 → Ctrl+P → 另存为 PDF")


if __name__ == "__main__":
    main()
