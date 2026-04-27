#!/usr/bin/env python3
"""
query.py — Multi-session Q&A Engine for Karpathy LLM Wiki

功能：
  基于 Karpathy 长上下文理念的多轮对话查询引擎。
  将整个 wiki/ 作为上下文加载，支持持久化对话历史，实现"基于之前问答继续深入"。

依赖：
  pip install anthropic          # Anthropic Claude API（主要后端）
  pip install openai             # OpenAI 兼容 API（备选，如 DeepSeek/Kimi/通义千问）

用法：
  python 脚本/query.py new "你的问题"                   # 新建对话并提问
  python 脚本/query.py continue <session_id> "追问"     # 继续已有对话
  python 脚本/query.py list                            # 列出所有对话
  python 脚本/query.py show <session_id>               # 查看对话历史
  python 脚本/query.py delete <session_id>              # 删除对话
  python 脚本/query.py export <session_id>              # 导出对话为 Markdown

会话存储：
  wiki/输出/对话/<session_id>.json

配置方式（优先级：命令行 > 环境变量 > 默认值）：
  export LLM_PROVIDER=anthropic       # 可选: anthropic, openai, mock
  export ANTHROPIC_API_KEY=sk-...     # Anthropic API Key
  export OPENAI_API_KEY=sk-...        # OpenAI API Key
  export OPENAI_BASE_URL=https://...  # OpenAI 兼容 API 地址
  export LLM_MODEL=claude-sonnet-4-20250514  # 模型名
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

# ── Fix Windows console ──
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# ── Configuration ─────────────────────────────────────────────────────────────

VAULT = Path(__file__).resolve().parent.parent
WIKI = VAULT / "wiki"
SESSIONS_DIR = WIKI / "输出" / "对话"
SYSTEM_FILES = {"log.md", "index.md", "overview.md", "QUESTIONS.md"}
SYSTEM_DIRS = {"模板", "输出"}

# ── Helpers ───────────────────────────────────────────────────────────────────

def is_content_file(path: Path) -> bool:
    """Check if a path is a content .md file (not system/template/output)."""
    try:
        rel = path.relative_to(WIKI)
    except ValueError:
        return False
    parts = rel.parts
    if len(parts) >= 1 and parts[0] in SYSTEM_DIRS:
        return False
    return path.suffix == ".md" and path.name not in SYSTEM_FILES


def strip_frontmatter(content: str) -> str:
    """Strip YAML frontmatter, return body text."""
    m = re.match(r"^---\s*\n.*?\n---\s*\n?", content, re.DOTALL)
    if m:
        return content[m.end():]
    return content


def extract_wikilinks(text: str) -> list[str]:
    """Extract [[wikilink]] targets from text (excluding ![[embeds]])."""
    return [m.group(1).split("|")[0].strip()
            for m in re.finditer(r"(?<!!)\[\[([^\]]+)\]\]", text)]


def load_wiki_context() -> str:
    """
    加载整个 wiki/ 作为长上下文。
    每个文件以标记块形式呈现，类似于作业 4.2 中的 _load_wiki()。
    """
    blocks = []
    for path in sorted(WIKI.rglob("*.md")):
        if not is_content_file(path):
            continue
        rel = path.relative_to(WIKI).as_posix()
        raw = path.read_text(encoding="utf-8", errors="replace")
        body = strip_frontmatter(raw)
        blocks.append(f"<document path=\"{rel}\">\n{body.strip()}\n</document>")
    return "\n\n".join(blocks)


# ── Session Management ────────────────────────────────────────────────────────

def get_all_sessions() -> list[dict]:
    """Return all sessions sorted by updated_at (newest first)."""
    if not SESSIONS_DIR.exists():
        return []
    sessions = []
    for f in sorted(SESSIONS_DIR.glob("*.json"), reverse=True):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            sessions.append(data)
        except (json.JSONDecodeError, OSError):
            continue
    sessions.sort(key=lambda s: s.get("updated_at", ""), reverse=True)
    return sessions


def get_session(session_id: str) -> dict | None:
    """Load a specific session by ID."""
    path = SESSIONS_DIR / f"{session_id}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def save_session(session: dict):
    """Save a session to disk."""
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    path = SESSIONS_DIR / f"{session['session_id']}.json"
    path.write_text(json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8")


def delete_session(session_id: str) -> bool:
    """Delete a session file."""
    path = SESSIONS_DIR / f"{session_id}.json"
    if path.exists():
        path.unlink()
        return True
    return False


def generate_session_id() -> str:
    """Generate a unique session ID based on timestamp."""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    short_id = os.urandom(3).hex()  # 6-char random suffix
    return f"{ts}_{short_id}"


def create_session(first_question: str) -> dict:
    """Create a new session."""
    session_id = generate_session_id()
    now = datetime.now().isoformat(timespec="seconds")
    session = {
        "session_id": session_id,
        "title": first_question[:60] + ("..." if len(first_question) > 60 else ""),
        "created_at": now,
        "updated_at": now,
        "message_count": 0,
        "messages": [],
    }
    return session


def format_session_list(sessions: list[dict]) -> str:
    """Format session list for display."""
    if not sessions:
        return "  暂无对话记录。"
    lines = []
    for s in sessions:
        sid = s["session_id"]
        title = s.get("title", "(无标题)")
        count = s.get("message_count", 0)
        updated = s.get("updated_at", "")[:16]
        lines.append(f"  {sid}  │ {updated}  │ {count}条消息  │ {title}")
    return "\n".join(lines)


# ── LLM Backend ───────────────────────────────────────────────────────────────

def build_messages(wiki_context: str, session: dict, question: str) -> list[dict]:
    """
    构建发送给 LLM 的消息列表：
    - System prompt (含完整 wiki 上下文)
    - 历史对话（如果有）
    - 当前问题

    遵循作业 4.2 的设计模式。
    """
    system_prompt = """你是一个基于个人知识库的AI助手KarpathyKB。

## 核心原则
1. 你拥有以下知识库的全部内容（由用户提供的 Markdown 文件组成）
2. **仅基于这些材料回答问题**，如果知识库中没有相关信息，请明确说明
3. 回答时引用具体文件来源，格式为「来源：[[来源名称]]」
4. 多个来源信息矛盾时，标注分歧点
5. 如果用户追问细节，优先从知识库中已有内容深入挖掘"""

    system_content = system_prompt + "\n\n## 知识库内容\n\n" + wiki_context

    messages = [{"role": "system", "content": system_content}]

    # 追加历史对话（最多保留 10 轮，控制上下文长度）
    history = session.get("messages", [])[-20:]  # 最多 10 轮（一问一答=2条）
    for msg in history:
        messages.append({
            "role": msg["role"],
            "content": msg["content"],
        })

    messages.append({"role": "user", "content": question})
    return messages


def call_llm_anthropic(messages: list[dict], model: str) -> str:
    """Call Anthropic Claude API."""
    try:
        import anthropic
    except ImportError:
        print("  ⚠ 请安装 anthropic: pip install anthropic")
        print("  或将 LLM_PROVIDER 设为 mock 进行测试")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

    # 从 messages 中分离 system 消息
    system_content = ""
    filtered_msgs = []
    for m in messages:
        if m["role"] == "system":
            system_content = m["content"]
        else:
            filtered_msgs.append({"role": m["role"], "content": m["content"]})

    response = client.messages.create(
        model=model,
        max_tokens=4096,
        system=system_content,
        messages=filtered_msgs,
    )

    return response.content[0].text


def call_llm_openai(messages: list[dict], model: str) -> str:
    """Call OpenAI-compatible API (also works with DeepSeek/Kimi/通义千问)."""
    try:
        from openai import OpenAI
    except ImportError:
        print("  ⚠ 请安装 openai: pip install openai")
        print("  或将 LLM_PROVIDER 设为 mock 进行测试")
        sys.exit(1)

    client = OpenAI(
        api_key=os.environ.get("OPENAI_API_KEY"),
        base_url=os.environ.get("OPENAI_BASE_URL"),
    )

    # OpenAI 不支持 system 作为独立消息，需转为 user/assistant 中的 system 角色
    openai_messages = []
    for m in messages:
        if m["role"] == "system":
            openai_messages.append({"role": "user", "content": f"[系统指令]\n{m['content']}"})
            openai_messages.append({"role": "assistant", "content": "好的，我已理解系统指令。"})
        else:
            openai_messages.append(m)

    response = client.chat.completions.create(
        model=model,
        messages=openai_messages,
        max_tokens=4096,
    )

    return response.choices[0].message.content


def call_llm_mock(messages: list[dict], model: str) -> str:
    """Mock LLM call for testing — shows prompt and returns placeholder."""
    print()
    print("  ═══════════════════════════════════════════")
    print("  运行于 MOCK 模式（无 API 调用）")
    print("  设置 LLM_PROVIDER=anthropic 或 openai 以启用实际调用")
    print("  ═══════════════════════════════════════════")
    print()

    # 计算 token 估算
    total_chars = sum(len(m.get("content", "")) for m in messages)
    estimated_tokens = total_chars // 2

    print(f"  [估算] 上下文总字符: {total_chars:,} | 约 {estimated_tokens:,} tokens")
    print()

    # 显示最后一条 user 消息
    user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
    print(f"  [用户问题]\n  {user_msg[:500]}")
    print()
    print(f"  [Mock 回答]\n  这是 mock 模式生成的占位回答。请配置 LLM_PROVIDER 以获取真实回答。")
    return "这是 mock 模式生成的占位回答。请配置 LLM_PROVIDER 以获取真实回答。"


LLM_BACKENDS = {
    "anthropic": call_llm_anthropic,
    "openai": call_llm_openai,
    "mock": call_llm_mock,
}


# ── CLI Commands ──────────────────────────────────────────────────────────────

def cmd_new(question: str, provider: str, model: str):
    """新建对话并提问"""
    print("  📖 加载知识库...")
    wiki_context = load_wiki_context()
    print(f"  ✅ 已加载 {wiki_context.count('<document')} 个页面")

    session = create_session(question)

    messages = build_messages(wiki_context, session, question)

    print(f"  🤖 调用 {provider}/{model}...")
    start = time.time()
    answer = LLM_BACKENDS[provider](messages, model)
    elapsed = time.time() - start

    # 保存到会话
    now = datetime.now().isoformat(timespec="seconds")
    session["messages"].append({"role": "user", "content": question, "timestamp": now})
    session["messages"].append({"role": "assistant", "content": answer, "timestamp": now})
    session["message_count"] += 1
    session["updated_at"] = now
    save_session(session)

    print(f"\n  ═══════════════════ 回答 ═══════════════════")
    print(f"  {answer}")
    print(f"  ═════════════════════════════════════════════")
    print(f"\n  ⏱ {(elapsed):.1f}s  |  📁 会话ID: {session['session_id']}")
    print(f"  📋 输入以下命令继续对话：")
    print(f"     python 脚本/query.py continue {session['session_id']} \"你的追问\"")


def cmd_continue(session_id: str, question: str, provider: str, model: str):
    """继续已有对话"""
    session = get_session(session_id)
    if not session:
        print(f"  ❌ 会话 {session_id} 不存在")
        print(f"  使用 python 脚本/query.py list 查看所有会话")
        sys.exit(1)

    print(f"  📖 加载知识库...")
    wiki_context = load_wiki_context()
    print(f"  ✅ 已加载 {wiki_context.count('<document')} 个页面")
    print(f"  📋 恢复会话: {session.get('title', '')} ({session.get('message_count', 0)} 条历史)")

    messages = build_messages(wiki_context, session, question)

    print(f"  🤖 调用 {provider}/{model}...")
    start = time.time()
    answer = LLM_BACKENDS[provider](messages, model)
    elapsed = time.time() - start

    # 追加到会话
    now = datetime.now().isoformat(timespec="seconds")
    session["messages"].append({"role": "user", "content": question, "timestamp": now})
    session["messages"].append({"role": "assistant", "content": answer, "timestamp": now})
    session["message_count"] += 1
    session["updated_at"] = now
    save_session(session)

    print(f"\n  ═══════════════════ 回答 ═══════════════════")
    print(f"  {answer}")
    print(f"  ═════════════════════════════════════════════")
    print(f"\n  ⏱ {(elapsed):.1f}s  |  📁 会话 {session_id} (共{session['message_count']}轮)")
    print(f"  📋 继续追问：")
    print(f"     python 脚本/query.py continue {session_id} \"你的追问\"")


def cmd_list():
    """列出所有对话"""
    sessions = get_all_sessions()
    print("  📋 对话历史列表")
    print("  " + "─" * 70)
    print(format_session_list(sessions))


def cmd_show(session_id: str):
    """查看对话详情"""
    session = get_session(session_id)
    if not session:
        print(f"  ❌ 会话 {session_id} 不存在")
        sys.exit(1)

    print(f"  📋 会话: {session.get('title', '')}")
    print(f"  🆔 {session['session_id']}")
    print(f"  📅 {session.get('created_at', '')[:16]}  →  {session.get('updated_at', '')[:16]}")
    print(f"  💬 {session.get('message_count', 0)} 轮对话")
    print()
    for msg in session.get("messages", []):
        role = "🧑" if msg["role"] == "user" else "🤖"
        ts = msg.get("timestamp", "")[11:19] if "timestamp" in msg else ""
        content_preview = msg["content"][:200]
        print(f"  {role} [{ts}]")
        print(f"  {content_preview}")
        if len(msg["content"]) > 200:
            print(f"  ...（共 {len(msg['content'])} 字符）")
        print()


def cmd_delete(session_id: str):
    """删除对话"""
    sessions = get_all_sessions()
    # 支持前缀匹配
    matches = [s for s in sessions if s["session_id"].startswith(session_id)]
    if len(matches) == 0:
        print(f"  ❌ 未找到匹配的会话: {session_id}")
        sys.exit(1)
    elif len(matches) > 1:
        print(f"  ⚠ 找到 {len(matches)} 个匹配，请使用完整 ID：")
        for s in matches:
            print(f"     {s['session_id']}  {s.get('title', '')}")
        sys.exit(1)

    target = matches[0]
    sid = target["session_id"]
    if delete_session(sid):
        print(f"  ✅ 已删除会话: {sid}  {target.get('title', '')}")
    else:
        print(f"  ❌ 删除失败: {sid}")


def cmd_export(session_id: str):
    """导出会话为 Markdown 文件"""
    session = get_session(session_id)
    if not session:
        # 前缀匹配
        sessions = get_all_sessions()
        matches = [s for s in sessions if s["session_id"].startswith(session_id)]
        if len(matches) == 1:
            session = matches[0]
        else:
            print(f"  ❌ 会话 {session_id} 不存在")
            sys.exit(1)

    lines = []
    lines.append("---")
    lines.append("type: chat-session")
    lines.append("graph-excluded: true")
    lines.append(f"session_id: {session['session_id']}")
    lines.append(f"title: \"{session.get('title', '')}\"")
    lines.append(f"created: {session.get('created_at', '')[:10]}")
    lines.append(f"messages: {session.get('message_count', 0)}")
    lines.append("---")
    lines.append("")
    lines.append(f"# 对话记录：{session.get('title', '')}")
    lines.append("")
    lines.append(f"> 🆔 `{session['session_id']}` | 📅 {session.get('created_at', '')[:16]}")
    lines.append("")

    for i, msg in enumerate(session.get("messages", []), 1):
        role_icon = "🧑 **你**" if msg["role"] == "user" else "🤖 **KarpathyKB**"
        ts = msg.get("timestamp", "")
        lines.append(f"### 第{(i+1)//2}轮 {'提问' if msg['role'] == 'user' else '回答'}")
        lines.append("")
        lines.append(f"{role_icon}（{ts}）")
        lines.append("")
        lines.append(msg["content"])
        lines.append("")
        lines.append("---")
        lines.append("")

    # 写文件
    export_dir = SESSIONS_DIR  # 导出到同一目录方便管理
    export_dir.mkdir(parents=True, exist_ok=True)
    export_path = export_dir / f"{session['session_id']}.md"
    export_path.write_text("\n".join(lines), encoding="utf-8")

    print(f"  ✅ 已导出: wiki/输出/对话/{session['session_id']}.md")
    print(f"     共 {session.get('message_count', 0)} 轮对话")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="KarpathyKB — 多轮对话查询引擎",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python 脚本/query.py new "AI工具对大学生有什么影响？"
  python 脚本/query.py continue <session_id> "具体说说批判性思维"
  python 脚本/query.py list
  python 脚本/query.py show <session_id>
  python 脚本/query.py export <session_id>

环境变量:
  LLM_PROVIDER=anthropic|openai|mock  (默认: mock)
  ANTHROPIC_API_KEY=sk-...            (Claude)
  OPENAI_API_KEY=sk-...               (OpenAI/DeepSeek/Kimi)
  LLM_MODEL=...                        (模型名)
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # new
    p_new = subparsers.add_parser("new", help="新建对话并提问")
    p_new.add_argument("question", nargs="?", help="你的问题")

    # continue
    p_cont = subparsers.add_parser("continue", help="继续已有对话")
    p_cont.add_argument("session_id", help="会话ID（支持前缀匹配）")
    p_cont.add_argument("question", nargs="?", help="追问内容")

    # list
    subparsers.add_parser("list", help="列出所有对话")

    # show
    p_show = subparsers.add_parser("show", help="查看对话详情")
    p_show.add_argument("session_id", help="会话ID（支持前缀匹配）")

    # delete
    p_del = subparsers.add_parser("delete", help="删除对话")
    p_del.add_argument("session_id", help="会话ID（支持前缀匹配）")

    # export
    p_exp = subparsers.add_parser("export", help="导出对话为Markdown")
    p_exp.add_argument("session_id", help="会话ID（支持前缀匹配）")

    args = parser.parse_args()

    # 没有参数或只有 help
    if args.command is None:
        parser.print_help()
        return

    # 配置 LLM
    provider = os.environ.get("LLM_PROVIDER", "mock").lower()
    if provider not in LLM_BACKENDS:
        print(f"  ❌ 不支持的 LLM_PROVIDER: {provider}")
        print(f"     可用选项: {', '.join(LLM_BACKENDS.keys())}")
        sys.exit(1)

    # 模型选择
    model_map = {
        "anthropic": os.environ.get("LLM_MODEL", "claude-sonnet-4-20250514"),
        "openai": os.environ.get("LLM_MODEL", "gpt-4o"),
        "mock": "mock-v1",
    }
    model = model_map.get(provider, "mock-v1")

    # 执行命令
    if args.command == "new":
        if not args.question:
            question = input("  💬 请输入你的问题: ")
        else:
            question = args.question
        cmd_new(question, provider, model)

    elif args.command == "continue":
        if not args.question:
            question = input("  💬 请输入你的追问: ")
        else:
            question = args.question
        cmd_continue(args.session_id, question, provider, model)

    elif args.command == "list":
        cmd_list()

    elif args.command == "show":
        cmd_show(args.session_id)

    elif args.command == "delete":
        cmd_delete(args.session_id)

    elif args.command == "export":
        cmd_export(args.session_id)


if __name__ == "__main__":
    main()
