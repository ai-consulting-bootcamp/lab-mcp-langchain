"""
#LAB | Using MCP in LangChain
Step 8: Practical Example - Document Analysis Agent with an HTML trace report.

Reuses the client, tools, resource and agent helpers from mcp_langchain.py
(Steps 1-5), then runs document-analysis questions and writes report.html:
every question, tool call, raw result, and answer, plus a check of each
number/date in the answer against the evidence.

Run:
    python step8_document_analysis.py
"""

# %%
# =============================================================================
# SETUP: reuse Steps 1-5 from mcp_langchain.py
# =============================================================================

import asyncio
import html
import re
from datetime import datetime

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import BaseTool

from mcp_langchain import (
    MODEL,
    PROJECT_DIR,
    RESOURCE_URI,
    ask,
    build_agent,
    build_client,
    check_environment,
    load_tools,
    prompt_with_resource,
    read_resource,
    redact,
)

# %%
# =============================================================================
# STEP 8: Document analysis questions and the specialised prompt
# =============================================================================

REPORT_FILE = PROJECT_DIR / "report.html"

ANALYSIS_RULES = """
Document analysis mode:
- The background context above is NOT a file. Do not try to open it.
- Always call list_directory first, then read files using the exact names it returns.
- To summarise, read every relevant file and cite the file after each point.
- search_files only matches file NAMES. To find which files mention something,
  read the files and check their text.
- Every number and date in your answer must appear in a file you read or in
  the background context."""

ANALYSIS_QUESTIONS = [
    # Summary: must read and combine all files.
    "Give me a short brief on the Northwind engagement: goal, key decisions, and next milestone.",
    # Content search: search_files cannot do this, so the agent must read.
    "Which documents mention the 6% waste target?",
    # Unsupported: no file has the cost of the discount.
    "How much revenue did the 35% evening discount cost Northwind?",
]

# %%
# =============================================================================
# STEP 8: Build the trace (tool calls, evidence) and check facts
# =============================================================================

# Text the filesystem server returns when a call fails (it does not raise).
ERROR_MARKERS = ("ENOENT", "Parent directory does not exist", "Error", "Access denied")

# Facts we can check mechanically: dates, times, percentages, numbers, codes.
FACT_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}|\d{1,2}:\d{2}|\d+(?:\.\d+)?%|[A-Z]{2,}-\d+|\b\d+\b")


def tool_text(content) -> str:
    """Tool results arrive as a list of content blocks; join their text."""
    if isinstance(content, str):
        return content
    return "\n".join(block.get("text", "") for block in content if isinstance(block, dict))


def extract_trace(question: str, messages: list) -> dict:
    """Turn agent messages into a simple trace: steps, evidence, answer."""
    steps, evidence = [], []
    calls = {}
    for message in messages:
        if isinstance(message, AIMessage) and message.tool_calls:
            for call in message.tool_calls:
                calls[call["id"]] = call
        elif isinstance(message, ToolMessage):
            call = calls.get(message.tool_call_id, {"name": message.name, "args": {}})
            text = tool_text(message.content)
            failed = message.status == "error" or text.startswith(ERROR_MARKERS)
            args = {k: redact(v) if isinstance(v, str) else v for k, v in call["args"].items()}
            steps.append({"name": call["name"], "args": args, "text": redact(text), "failed": failed})
            if not failed:
                evidence.append(text)
    answer = redact(messages[-1].content) if messages else ""
    return {"question": question, "steps": steps, "evidence": evidence, "answer": answer}


def check_facts(answer: str, evidence: list[str], brief: str) -> list[tuple[str, bool]]:
    """For each fact in the answer, is it present in tool evidence or the resource?"""
    sources = "\n".join(evidence + [brief])
    facts = dict.fromkeys(FACT_PATTERN.findall(answer))  # unique, in order
    return [(fact, fact in sources) for fact in facts]


def highlight(text: str, facts: list[str]) -> str:
    """HTML-escape text and wrap the answer's facts in <mark>."""
    escaped = html.escape(text)
    for fact in sorted(facts, key=len, reverse=True):
        escaped = re.sub(rf"(?<![\w-]){re.escape(html.escape(fact))}(?![\w-])",
                         lambda m: f"<mark>{m.group(0)}</mark>", escaped)
    return escaped


def render_card(number: int, trace: dict, brief: str) -> str:
    """One question as an HTML card: timeline, fact check, answer."""
    checks = check_facts(trace["answer"], trace["evidence"], brief)
    facts = [fact for fact, _ in checks]
    failed = sum(step["failed"] for step in trace["steps"])

    rows = []
    for i, step in enumerate(trace["steps"], start=1):
        args = html.escape(", ".join(f"{k}={v!r}" for k, v in step["args"].items()))
        status = "fail" if step["failed"] else "ok"
        rows.append(f"""
        <li class="step {status}">
          <div class="call"><span class="n">{i}</span><code>{html.escape(step['name'])}({args})</code>
            <span class="badge {status}">{'failed' if step['failed'] else 'ok'}</span></div>
          <details {'open' if not step['failed'] and step['name'] == 'read_text_file' else ''}>
            <summary>raw result</summary><pre>{highlight(step['text'], facts)}</pre></details>
        </li>""")

    if checks:
        fact_html = "".join(
            f'<span class="fact {"ok" if found else "fail"}">{html.escape(fact)} '
            f'{"✓ in evidence" if found else "✗ not found"}</span>' for fact, found in checks)
    else:
        fact_html = '<span class="muted">No numbers or dates in the answer to check.</span>'

    return f"""
    <section class="card">
      <h2><span class="qn">Q{number}</span> {html.escape(trace['question'])}</h2>
      <p class="meta">{len(trace['steps'])} tool calls · {failed} failed</p>
      <h3>Tool timeline</h3>
      <ol class="timeline">{''.join(rows) or '<li class="muted">No tool calls (answered from context).</li>'}</ol>
      <h3>Final answer</h3>
      <div class="answer">{highlight(trace['answer'], facts).replace(chr(10), '<br>')}</div>
      <h3>Grounding check</h3>
      <div class="facts">{fact_html}</div>
    </section>"""


# %%
# =============================================================================
# STEP 8: Write the HTML report
# =============================================================================

def write_html_report(traces: list[dict], brief: str) -> None:
    """Write all traces and the loaded resource to one self-contained HTML file."""
    cards = "".join(render_card(i, t, brief) for i, t in enumerate(traces, start=1))
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>MCP trace report - document analysis agent</title>
<style>
  body {{ font: 15px/1.5 -apple-system, system-ui, sans-serif; margin: 0; background: #f6f7f9; color: #1d2330; }}
  main {{ max-width: 900px; margin: 0 auto; padding: 32px 20px 64px; }}
  h1 {{ font-size: 24px; margin: 0 0 4px; }} h2 {{ font-size: 17px; margin: 0; }}
  h3 {{ font-size: 12px; text-transform: uppercase; letter-spacing: .06em; color: #677086; margin: 20px 0 8px; }}
  .meta, .muted {{ color: #677086; font-size: 13px; }}
  .card {{ background: #fff; border: 1px solid #e2e5eb; border-radius: 10px; padding: 20px 22px; margin-top: 20px; }}
  .resource {{ border-left: 4px solid #6b5bd6; }}
  .qn {{ background: #1d2330; color: #fff; border-radius: 5px; padding: 1px 7px; font-size: 13px; margin-right: 6px; }}
  .timeline {{ list-style: none; padding: 0; margin: 0; }}
  .step {{ border-left: 3px solid #2e9d63; padding: 6px 0 6px 12px; margin-bottom: 6px; }}
  .step.fail {{ border-color: #d24b4b; opacity: .75; }}
  .call {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .n {{ color: #677086; font-size: 12px; width: 16px; }}
  code {{ font: 13px ui-monospace, Menlo, monospace; }}
  .badge {{ font-size: 11px; border-radius: 4px; padding: 0 6px; }}
  .badge.ok {{ background: #e3f4ea; color: #1e6f45; }} .badge.fail {{ background: #fbe5e5; color: #9b2c2c; }}
  details summary {{ cursor: pointer; color: #677086; font-size: 12px; margin: 4px 0 0 24px; }}
  pre {{ background: #f6f7f9; border-radius: 6px; padding: 10px 12px; margin: 6px 0 0 24px; white-space: pre-wrap; font: 12.5px/1.5 ui-monospace, Menlo, monospace; }}
  .answer {{ background: #f3f1fd; border-radius: 8px; padding: 12px 14px; }}
  mark {{ background: #ffe58a; border-radius: 3px; padding: 0 2px; }}
  .facts {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  .fact {{ font-size: 13px; border-radius: 999px; padding: 2px 10px; }}
  .fact.ok {{ background: #e3f4ea; color: #1e6f45; }} .fact.fail {{ background: #fbe5e5; color: #9b2c2c; font-weight: 600; }}
</style></head>
<body><main>
  <h1>MCP trace report: document analysis agent</h1>
  <p class="meta">Generated {datetime.now():%Y-%m-%d %H:%M} · model {html.escape(MODEL)} ·
     servers: filesystem (tools, docs/ only) + context (resource)</p>
  <section class="card resource">
    <h2>Loaded before the agent ran: MCP resource <code>{RESOURCE_URI}</code></h2>
    <p class="meta">Resources go into the prompt, so they never appear as tool calls. This box is their trace.</p>
    <pre>{html.escape(brief)}</pre>
  </section>
  {cards}
  <p class="meta">Highlighted = facts from the answer found in the text. Grounding check = each number, date,
     time, percentage, or code in the answer searched for in successful tool results and the resource.</p>
</main></body></html>"""
    REPORT_FILE.write_text(page, encoding="utf-8")
    print(f"\nHTML trace report written to: {redact(REPORT_FILE)}")


# %%
# =============================================================================
# STEP 8: Run the questions
# =============================================================================

async def run_document_analysis(tools: list[BaseTool], brief: str) -> None:
    """Step 8: run the analysis questions and write the HTML report."""
    agent = build_agent(tools, prompt_with_resource(brief) + ANALYSIS_RULES)
    traces = []
    for number, question in enumerate(ANALYSIS_QUESTIONS, start=1):
        messages = await ask(agent, question, f"STEP 8: Document analysis {number}")
        traces.append(extract_trace(question, messages))
    write_html_report(traces, brief)


# %%
# =============================================================================
# MAIN: set up client, tools and resource, then run Step 8
# =============================================================================

async def main() -> None:
    check_environment()
    client = build_client()
    tools = await load_tools(client)
    brief = await read_resource(client)
    await run_document_analysis(tools, brief)


if __name__ == "__main__":
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(main())  # normal script: python step8_document_analysis.py
    else:
        print("Interactive mode: run `await main()` in a new cell.")
