#!/usr/bin/env python3
"""Batch rename wiki/ files to Chinese + update all wikilinks."""
import os, re, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

VAULT = r'D:\OBsidian_Homework\homework'
WIKI = os.path.join(VAULT, 'wiki')


# ── Mapping: (subdir, old_slug) → (subdir, new_slug) ──
mapping = {}

# 来源/ (3)
for k, v in {
    'ai-tools-cognitive-impact-survey': 'AI工具认知影响调研报告',
    'sizheng-report-format-requirements': '思政课报告格式要求',
    'traditional-etiquette-modern-transformation': '传统礼仪现代性转化',
}.items():
    mapping[('来源', k)] = ('来源', v)

# 概念/ (15)
for k, v in {
    'ai-tools': 'AI工具',
    'cheng-sincerity': '诚',
    'cognitive-paradigm': '认知范式',
    'creative-transformation': '创造性转化',
    'critical-thinking': '批判性思维',
    'cultural-confidence': '文化自信',
    'deep-reading': '深度阅读',
    'he-harmony': '和',
    'independent-thinking': '独立思考',
    'jing-reverence': '敬',
    'kneeling-ritual': '跪拜礼',
    'li': '礼',
    'rational-laziness': '理性懒惰',
    'sober-indulgence': '清醒的沉溺',
    'thinking-outsourcing': '思维外包',
}.items():
    mapping[('概念', k)] = ('概念', v)

# 实体/ (6)
for k, v in {
    'confucius': '孔子',
    'huang-yating': '黄亚婷',
    'liu-zhiyuan': '刘知远',
    'xi-jinping': '习近平',
    'zheng-lei': '郑蕾',
    'zhu-xi': '朱熹',
}.items():
    mapping[('实体', k)] = ('实体', v)

# 模板/ (6)
for k, v in {
    'concept-template': '概念模板',
    'entity-template': '实体模板',
    'paper-template': '论文模板',
    'personal-writing-template': '个人写作模板',
    'source-template': '来源模板',
    'synthesis-template': '综合模板',
}.items():
    mapping[('模板', k)] = ('模板', v)

print(f'Mapping built: {len(mapping)} files')
print()

# ── Build slug lookup (old_slug → new_slug) ──
slug_map = {old: new for (_, old), (_, new) in mapping.items()}
sorted_slugs = sorted(slug_map.items(), key=lambda x: -len(x[0]))


# ── Collect all .md files in vault (skip .obsidian) ──
all_md = []
for root, dirs, files in os.walk(VAULT):
    parts = root.split(os.sep)
    if '.obsidian' in parts:
        continue
    for f in files:
        if f.endswith('.md'):
            all_md.append(os.path.join(root, f))

print(f'Scanning {len(all_md)} .md files...')
print()

total_links = 0
total_plain = 0

for fp in all_md:
    with open(fp, 'r', encoding='utf-8') as f:
        content = f.read()
    orig = content

    # 1) Replace wikilinks: [[old]] or [[old|alias]]
    for old_slug, new_slug in sorted_slugs:
        # Match [[old]] or [[old|...]] — but NOT ![[ (embeds)
        content = re.sub(
            r'(?<!!)\[\[\s*' + re.escape(old_slug) + r'(\||\]\])',
            lambda m: '[[' + new_slug + m.group(1),
            content
        )

    # 2) Replace plain-text path refs like wiki/来源/old.md
    for (subdir, old), (_, new) in sorted(mapping.items(), key=lambda x: -len(x[0][1])):
        # Forward-slash form (also used in Obsidian)
        content = content.replace(
            f'wiki/{subdir}/{old}.md',
            f'wiki/{subdir}/{new}.md'
        )
        # Backslash form (Windows paths in logs)
        content = content.replace(
            f'wiki\\{subdir}\\{old}.md',
            f'wiki\\{subdir}\\{new}.md'
        )
        # Also handle raw/ paths if any (unlikely but safe)
        content = content.replace(
            f'raw/{subdir}/{old}.md',
            f'raw/{subdir}/{new}.md'
        )

    if content != orig:
        with open(fp, 'w', encoding='utf-8') as f:
            f.write(content)
        rel = os.path.relpath(fp, VAULT)
        # Count changes approximately
        lc = sum(orig.count('[[' + s + ']') + orig.count('[[' + s + '|') for s, _ in sorted_slugs)
        pc = sum(1 for (_, s), _ in mapping.items() if s in orig)
        print(f'  [OK] {rel}')
        total_links += lc
        total_plain += pc

print()
print(f'Wikilinks updated across files: {total_links}')
print(f'Plain paths updated: {total_plain}')
print()

# ── Rename actual files ──
for (subdir, old), (_, new) in sorted(mapping.items(), key=lambda x: -len(x[0][1])):
    old_fp = os.path.join(WIKI, subdir, old + '.md')
    new_fp = os.path.join(WIKI, subdir, new + '.md')
    if os.path.exists(old_fp):
        os.rename(old_fp, new_fp)
        print(f'  [rename] {subdir}/{old}.md → {subdir}/{new}.md')
    else:
        print(f'  [SKIP] not found: {subdir}/{old}.md')

print()
print('Done!')
