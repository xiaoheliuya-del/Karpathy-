#!/usr/bin/env python3
"""
graph_export.py — Knowledge Graph Export for Karpathy LLM Wiki

功能：
  扫描 wiki/ 目录，提取所有页面和 [[wikilink]] 关系，
  导出为三种图谱格式，供可视化工具使用。

  格式 1: GEXF (Gephi)              — 产出/kb-graph.gexf
  格式 2: D3.js JSON (Force Graph)  — 产出/kb-graph.json
  格式 3: CSV 节点/边表               — 产出/kb-nodes.csv + 产出/kb-edges.csv

用法：
  python 脚本/graph_export.py

依赖：
  无外部依赖（使用 Python 标准库）

可视化工具：
  - Gephi:      打开 .gexf 文件 → 布局 → 渲染
  - D3.js:      https://d3js.org/ 或使用 Obsidian 内置图谱
  - CSV:        导入到任何数据分析工具（Excel/Tableau/NetworkX）
"""

import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from xml.dom import minidom

# ── Fix Windows console ──
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# ── Configuration ─────────────────────────────────────────────────────────────

VAULT = Path(__file__).resolve().parent.parent
WIKI = VAULT / "wiki"
OUTPUT_DIR = VAULT / "产出"
TIMESTAMP = datetime.now().strftime("%Y-%m-%d %H:%M")

# 需要排除的系统文件和目录
SYSTEM_FILES = {"log.md", "index.md", "overview.md", "QUESTIONS.md"}
SYSTEM_DIRS = {"模板", "输出"}

# 节点分组颜色（用于 D3.js force graph）
GROUP_MAP = {
    "来源": 1,
    "概念": 2,
    "实体": 3,
    "综合": 4,
    "其他": 5,
}

COLOR_MAP = {
    "来源": "#4A90D9",   # 蓝色
    "概念": "#E67E22",   # 橙色
    "实体": "#27AE60",   # 绿色
    "综合": "#9B59B6",   # 紫色
    "其他": "#95A5A6",   # 灰色
}


# ── Markdown Helpers ──────────────────────────────────────────────────────────

def parse_frontmatter_simple(content: str) -> dict:
    """Simple frontmatter parser (no PyYAML needed)."""
    m = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
    if not m:
        return {}
    meta = {}
    for line in m.group(1).split("\n"):
        line = line.strip()
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta


def strip_frontmatter(content: str) -> str:
    """Remove YAML frontmatter from markdown content."""
    m = re.match(r"^---\s*\n.*?\n---\s*\n?", content, re.DOTALL)
    if m:
        return content[m.end():]
    return content


def extract_wikilinks(text: str) -> list[str]:
    """Extract [[wikilink]] targets (exclude ![[embeds]])."""
    return [m.group(1).split("|")[0].strip()
            for m in re.finditer(r"(?<!!)\[\[([^\]]+)\]\]", text)]


def is_graph_excluded(content: str) -> bool:
    """Check if file has graph-excluded: true in frontmatter."""
    m = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
    if not m:
        return False
    return 'graph-excluded: true' in m.group(1)


# ── Graph Building ────────────────────────────────────────────────────────────

def build_graph() -> tuple[list[dict], list[dict]]:
    """
    Scan wiki/ and build:
      - nodes: list of {id, label, type, dir, file_path}
      - edges: list of {source, target, type, source_dir, target_dir}

    Returns (nodes, edges).
    """
    nodes_map = {}   # id → node dict
    edges_set = set()
    file_index = {}   # slug → node id (for resolving wikilinks)

    # ── Pass 1: Collect all pages ──
    for path in sorted(WIKI.rglob("*.md")):
        try:
            rel = path.relative_to(WIKI)
        except ValueError:
            continue

        parts = rel.parts
        if len(parts) < 2:
            continue  # 跳过 wiki/ 根目录下的文件

        subdir = parts[0]
        slug = path.stem

        # 排除系统文件/目录
        if subdir in SYSTEM_DIRS:
            continue
        if path.name in SYSTEM_FILES:
            continue

        content = path.read_text(encoding="utf-8", errors="replace")

        # 排除 graph-excluded 文件
        if is_graph_excluded(content):
            continue

        node_id = f"{subdir}/{slug}"

        # 从 frontmatter 取标题
        meta = parse_frontmatter_simple(content)
        label = meta.get("title", slug)
        node_type = meta.get("type", subdir)

        nodes_map[node_id] = {
            "id": node_id,
            "label": label,
            "slug": slug,
            "type": subdir,        # 来源/概念/实体/综合
            "node_type": node_type,  # 更具体的类型（如 concept/entity/source）
            "dir": subdir,
            "file_path": str(rel.as_posix()),
            "title": label,
        }

        # 建立 slug → node_id 索引（支持无后缀名匹配）
        file_index[slug] = node_id
        file_index[node_id] = node_id

    # ── Pass 2: Extract edges from wikilinks ──
    for path in sorted(WIKI.rglob("*.md")):
        try:
            rel = path.relative_to(WIKI)
        except ValueError:
            continue

        parts = rel.parts
        if len(parts) < 2:
            continue

        subdir = parts[0]
        slug = path.stem

        if subdir in SYSTEM_DIRS or path.name in SYSTEM_FILES:
            continue

        source_id = f"{subdir}/{slug}"
        if source_id not in nodes_map:
            continue

        content = path.read_text(encoding="utf-8", errors="replace")
        body = strip_frontmatter(content)

        for target_slug in extract_wikilinks(body):
            # 尝试解析目标节点
            target_id = resolve_target(target_slug, file_index)
            if target_id and target_id != source_id:
                # 规范化方向：使边有序（避免重复）
                edge = tuple(sorted([source_id, target_id]))
                edges_set.add(edge)

    nodes = list(nodes_map.values())
    edges = [{"source": s, "target": t} for s, t in edges_set]

    print(f"  📊 图谱统计:")
    print(f"     节点: {len(nodes)} 个页面")
    print(f"     边:   {len(edges)} 条链接")

    # 按类型统计
    type_counts = {}
    for n in nodes:
        t = n["type"]
        type_counts[t] = type_counts.get(t, 0) + 1
    for t, c in sorted(type_counts.items()):
        print(f"       {t}: {c} 个")

    return nodes, edges


def resolve_target(slug: str, file_index: dict) -> str | None:
    """
    Resolve a wikilink target to a canonical node ID.
    Tries exact match, then fallback.
    """
    # Exact match
    if slug in file_index:
        return file_index[slug]

    # Try with .md extension stripped
    if slug.endswith(".md"):
        slug_no_ext = slug[:-3]
        if slug_no_ext in file_index:
            return file_index[slug_no_ext]

    # Try searching all dirs
    for subdir in ["来源", "概念", "实体", "综合"]:
        candidate = f"{subdir}/{slug}"
        if candidate in file_index:
            return candidate
        if slug.endswith(".md") and f"{subdir}/{slug[:-3]}" in file_index:
            return f"{subdir}/{slug[:-3]}"

    return None


# ── Exporters ─────────────────────────────────────────────────────────────────

def export_gexf(nodes: list[dict], edges: list[dict]) -> str:
    """导出为 Gephi GEXF 格式."""
    root = ET.Element("gexf", {
        "xmlns": "http://www.gexf.net/1.2draft",
        "version": "1.2",
    })

    graph = ET.SubElement(root, "graph", {
        "defaultedgetype": "undirected",
        "idtype": "string",
    })

    # -- Attributes --
    attributes = ET.SubElement(graph, "attributes", {"class": "node", "mode": "static"})
    for name, type_ in [("label", "string"), ("type", "string"), ("slug", "string"), ("file_path", "string")]:
        attr = ET.SubElement(attributes, "attribute", {"id": name, "title": name, "type": type_})

    # -- Nodes --
    nodes_elem = ET.SubElement(graph, "nodes")
    for n in nodes:
        node_elem = ET.SubElement(nodes_elem, "node", {"id": n["id"]})
        ET.SubElement(node_elem, "attvalue", {"for": "label", "value": n["label"]})
        ET.SubElement(node_elem, "attvalue", {"for": "type", "value": n["type"]})
        ET.SubElement(node_elem, "attvalue", {"for": "slug", "value": n["slug"]})
        ET.SubElement(node_elem, "attvalue", {"for": "file_path", "value": n["file_path"]})

    # -- Edges --
    edges_elem = ET.SubElement(graph, "edges")
    for i, e in enumerate(edges):
        ET.SubElement(edges_elem, "edge", {
            "id": str(i),
            "source": e["source"],
            "target": e["target"],
        })

    # Pretty print
    rough = ET.tostring(root, encoding="utf-8")
    dom = minidom.parseString(rough)
    return dom.toprettyxml(indent="  ")


def export_d3_json(nodes: list[dict], edges: list[dict]) -> str:
    """导出为 D3.js Force Graph JSON 格式."""
    d3_nodes = []
    for n in nodes:
        d3_nodes.append({
            "id": n["id"],
            "label": n["label"],
            "type": n["type"],
            "group": GROUP_MAP.get(n["type"], 5),
            "color": COLOR_MAP.get(n["type"], "#95A5A6"),
            "slug": n["slug"],
            "file": n["file_path"],
        })

    d3_links = []
    for e in edges:
        d3_links.append({
            "source": e["source"],
            "target": e["target"],
            "value": 1,
        })

    return json.dumps({
        "nodes": d3_nodes,
        "links": d3_links,
    }, ensure_ascii=False, indent=2)


def export_csv(nodes: list[dict], edges: list[dict]) -> tuple[str, str]:
    """导出为 CSV 节点/边表."""
    # Nodes CSV
    node_lines = ["id,label,type,slug,file_path"]
    for n in nodes:
        # Escape commas in label
        label = n["label"].replace(",", "，")
        node_lines.append(f"{n['id']},{label},{n['type']},{n['slug']},{n['file_path']}")

    # Edges CSV
    edge_lines = ["source,target"]
    for e in edges:
        edge_lines.append(f"{e['source']},{e['target']}")

    return "\n".join(node_lines), "\n".join(edge_lines)


def export_html_visualization(nodes: list[dict], edges: list[dict]) -> str:
    """
    导出为独立 HTML 文件，内嵌 D3.js 力导向图。
    可在浏览器中直接打开查看。
    """
    d3_data = json.dumps({
        "nodes": [{
            "id": n["id"],
            "label": n["label"],
            "type": n["type"],
            "group": GROUP_MAP.get(n["type"], 5),
            "color": COLOR_MAP.get(n["type"], "#95A5A6"),
        } for n in nodes],
        "links": [{
            "source": e["source"],
            "target": e["target"],
            "value": 1,
        } for e in edges],
    }, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Karpathy KB — 知识图谱</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    font-family: -apple-system, "Noto Sans SC", sans-serif;
    background: #1a1a2e;
    overflow: hidden;
    color: white;
  }}
  #sidebar {{
    position: fixed;
    left: 0;
    top: 0;
    width: 240px;
    height: 100vh;
    background: rgba(0,0,0,0.6);
    padding: 20px;
    overflow-y: auto;
    z-index: 10;
    backdrop-filter: blur(8px);
    border-right: 1px solid rgba(255,255,255,0.1);
  }}
  #sidebar h1 {{
    font-size: 18px;
    margin-bottom: 5px;
    color: #4FC3F7;
  }}
  #sidebar .meta {{
    font-size: 12px;
    color: #888;
    margin-bottom: 15px;
  }}
  #sidebar .legend {{
    margin-bottom: 15px;
  }}
  #sidebar .legend-item {{
    display: flex;
    align-items: center;
    margin: 4px 0;
    font-size: 13px;
  }}
  #sidebar .legend-dot {{
    width: 12px;
    height: 12px;
    border-radius: 50%;
    margin-right: 8px;
    flex-shrink: 0;
  }}
  #sidebar .stats {{
    font-size: 12px;
    color: #888;
    border-top: 1px solid rgba(255,255,255,0.1);
    padding-top: 12px;
  }}
  #tooltip {{
    position: absolute;
    background: rgba(0,0,0,0.85);
    color: white;
    padding: 8px 14px;
    border-radius: 6px;
    font-size: 13px;
    pointer-events: none;
    z-index: 100;
    display: none;
    backdrop-filter: blur(4px);
    border: 1px solid rgba(255,255,255,0.2);
    max-width: 300px;
  }}
  #zoom-controls {{
    position: fixed;
    bottom: 20px;
    right: 20px;
    z-index: 10;
  }}
  #zoom-controls button {{
    background: rgba(255,255,255,0.1);
    border: 1px solid rgba(255,255,255,0.2);
    color: white;
    width: 36px;
    height: 36px;
    font-size: 18px;
    cursor: pointer;
    border-radius: 4px;
    margin: 2px;
  }}
  #zoom-controls button:hover {{ background: rgba(255,255,255,0.2); }}
  svg {{ width: 100vw; height: 100vh; }}
</style>
</head>
<body>
<div id="sidebar">
  <h1>📊 Karpathy KB</h1>
  <div class="meta">知识图谱 · {TIMESTAMP}</div>
  <div class="legend">
    <div class="legend-item"><span class="legend-dot" style="background:#4A90D9"></span>来源</div>
    <div class="legend-item"><span class="legend-dot" style="background:#E67E22"></span>概念</div>
    <div class="legend-item"><span class="legend-dot" style="background:#27AE60"></span>实体</div>
    <div class="legend-item"><span class="legend-dot" style="background:#9B59B6"></span>综合</div>
    <div class="legend-item"><span class="legend-dot" style="background:#95A5A6"></span>其他</div>
  </div>
  <div class="stats">
    节点: {len(nodes)}<br>
    边: {len(edges)}<br>
    拖拽节点互动 · 滚轮缩放
  </div>
</div>
<div id="tooltip"></div>
<div id="zoom-controls">
  <button onclick="zoomIn()">+</button>
  <button onclick="zoomOut()">−</button>
  <button onclick="resetZoom()">⟲</button>
</div>
<script src="https://d3js.org/d3.v7.min.js"></script>
<script>
const data = {d3_data};

const width = window.innerWidth;
const height = window.innerHeight;

const svg = d3.select("body").append("svg")
    .attr("width", width)
    .attr("height", height);

const g = svg.append("g");

// Zoom
const zoom = d3.zoom()
    .scaleExtent([0.1, 4])
    .on("zoom", (event) => g.attr("transform", event.transform));
svg.call(zoom);

window.zoomIn = () => svg.transition().call(zoom.scaleBy, 1.3);
window.zoomOut = () => svg.transition().call(zoom.scaleBy, 0.7);
window.resetZoom = () => svg.transition().call(zoom.transform, d3.zoomIdentity);

const tooltip = d3.select("#tooltip");

// Simulation
const simulation = d3.forceSimulation(data.nodes)
    .force("link", d3.forceLink(data.links).id(d => d.id).distance(100))
    .force("charge", d3.forceManyBody().strength(-200))
    .force("center", d3.forceCenter(width / 2, height / 2))
    .force("collision", d3.forceCollide(30));

// Links
const link = g.append("g")
  .selectAll("line")
  .data(data.links)
  .join("line")
  .attr("stroke", "rgba(255,255,255,0.15)")
  .attr("stroke-width", 1);

// Nodes
const node = g.append("g")
  .selectAll("circle")
  .data(data.nodes)
  .join("circle")
  .attr("r", d => d.type === "概念" ? 10 : d.type === "实体" ? 8 : 6)
  .attr("fill", d => d.color)
  .attr("stroke", "rgba(255,255,255,0.3)")
  .attr("stroke-width", 1.5)
  .call(d3.drag()
    .on("start", (event, d) => {{
      if (!event.active) simulation.alphaTarget(0.3).restart();
      d.fx = d.x;
      d.fy = d.y;
    }})
    .on("drag", (event, d) => {{
      d.fx = event.x;
      d.fy = event.y;
    }})
    .on("end", (event, d) => {{
      if (!event.active) simulation.alphaTarget(0);
      d.fx = null;
      d.fy = null;
    }})
  )
  .on("mouseover", (event, d) => {{
    tooltip
      .style("display", "block")
      .html(`<strong>${{d.label}}</strong><br>类型: ${{d.type}}<br>ID: ${{d.id}}`);
  }})
  .on("mousemove", (event) => {{
    tooltip
      .style("left", (event.pageX + 15) + "px")
      .style("top", (event.pageY - 10) + "px");
  }})
  .on("mouseout", () => tooltip.style("display", "none"));

// Labels
const label = g.append("g")
  .selectAll("text")
  .data(data.nodes)
  .join("text")
  .text(d => d.label)
  .attr("font-size", d => d.type === "概念" ? 12 : 10)
  .attr("dx", d => (d.type === "概念" ? 14 : 10))
  .attr("dy", 4)
  .attr("fill", "rgba(255,255,255,0.7)")
  .attr("font-family", "sans-serif");

// Tick
simulation.on("tick", () => {{
  link
    .attr("x1", d => d.source.x)
    .attr("y1", d => d.source.y)
    .attr("x2", d => d.target.x)
    .attr("y2", d => d.target.y);
  node
    .attr("cx", d => d.x)
    .attr("cy", d => d.y);
  label
    .attr("x", d => d.x)
    .attr("y", d => d.y);
}});
</script>
</body>
</html>"""
    return html


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 56)
    print("  Karpathy KB — 知识图谱导出工具")
    print("=" * 56)
    print()
    print(f"  扫描目录: {WIKI}")
    print()

    nodes, edges = build_graph()
    print()

    if not nodes:
        print("  ❌ 未找到任何节点，图谱为空。")
        sys.exit(1)

    # ── 1. GEXF ──
    gexf_path = OUTPUT_DIR / "kb-graph.gexf"
    gexf_xml = export_gexf(nodes, edges)
    gexf_path.write_text(gexf_xml, encoding="utf-8")
    print(f"  [1/4] ✅ GEXF: {gexf_path.relative_to(VAULT)}  ({gexf_path.stat().st_size / 1024:.0f} KB)")

    # ── 2. D3.js JSON ──
    d3_path = OUTPUT_DIR / "kb-graph.json"
    d3_json = export_d3_json(nodes, edges)
    d3_path.write_text(d3_json, encoding="utf-8")
    print(f"  [2/4] ✅ D3.js: {d3_path.relative_to(VAULT)}  ({d3_path.stat().st_size / 1024:.0f} KB)")

    # ── 3. CSV ──
    nodes_csv, edges_csv = export_csv(nodes, edges)
    nodes_csv_path = OUTPUT_DIR / "kb-nodes.csv"
    edges_csv_path = OUTPUT_DIR / "kb-edges.csv"
    nodes_csv_path.write_text(nodes_csv, encoding="utf-8")
    edges_csv_path.write_text(edges_csv, encoding="utf-8")
    print(f"  [3/4] ✅ CSV节点: {nodes_csv_path.relative_to(VAULT)}")
    print(f"       ✅ CSV边:   {edges_csv_path.relative_to(VAULT)}")

    # ── 4. HTML 可视化页面（内嵌 D3.js）──
    html_path = OUTPUT_DIR / "kb-graph.html"
    html_content = export_html_visualization(nodes, edges)
    html_path.write_text(html_content, encoding="utf-8")
    print(f"  [4/4] ✅ HTML可视化: {html_path.relative_to(VAULT)}  ({html_path.stat().st_size / 1024:.0f} KB)")
    print()

    print(f"  📂 输出目录: {OUTPUT_DIR}")
    print()
    print("  📖 使用方式：")
    print(f"     • Gephi:   打开 {OUTPUT_DIR.name}/kb-graph.gexf")
    print(f"     • 浏览器:  打开 {OUTPUT_DIR.name}/kb-graph.html")
    print(f"     • D3.js:   使用 {OUTPUT_DIR.name}/kb-graph.json 自行渲染")
    print(f"     • CSV:     导入 Excel/NetworkX 分析")


if __name__ == "__main__":
    main()
