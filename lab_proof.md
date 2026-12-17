# Lab Proof – Using MCP in LangChain

**Author:** Moritz Glas · **Date:** 2026-12-17 · **Model:** `gpt-4o-mini` (temperature 0)
**Stack:** `langchain 1.7.0`, `langchain-mcp-adapters 0.3.2`, `mcp 1.30.0`, Node.js 20 (for the filesystem server)

## 1. What I built

A LangChain agent that answers questions about a **fictional fund** ("Alpenblick Global Equity Fund") using **two MCP servers**:

| MCP server | Type | Provides | Used for |
|---|---|---|---|
| `@modelcontextprotocol/server-filesystem` (official, via `npx`) | Tools | 14 tools → filtered to **5 read-only tools** | Agent lists and reads files in [`docs/`](./docs) |
| [`fund_info_server.py`](./fund_info_server.py) (own, `FastMCP`) | Resources | `fund://glossary`, `fund://disclaimer` | Injected into the system prompt as background context |

Flow: `question → LLM decides → MCP tool call → file content → answer with [source] tags → disclaimer guardrail (code)`

## 2. Files

| File | Purpose |
|---|---|
| [`mcp_langchain.py`](./mcp_langchain.py) | Main script, Steps 1–6 (each step is a documented function) |
| [`fund_info_server.py`](./fund_info_server.py) | Own MCP server that offers resources |
| [`docs/`](./docs) | Source documents: `fund_factsheet.md`, `fee_schedule.md`, `team.md` |
| [`runs/`](./runs) | Saved traces of all runs (evidence) |
| [`requirements.txt`](./requirements.txt) | Dependencies |

Run: `python mcp_langchain.py` (all steps) or `python mcp_langchain.py --step 6` (setup + complete agent). Needs `OPENAI_API_KEY` in `.env` (not committed).

## 3. Steps covered

| Step | Result |
|---|---|
| 1 Setup | `.env` loaded, key check ✅ |
| 2 Connect | Filesystem server: 14 tools; `list_resources` → `Method not found` (server has no resources) |
| 3 Load tools | `client.get_tools()` → 14 `StructuredTool`s, allowlist keeps 5 read-only tools (no `write_file`, `edit_file`, `move_file`) |
| 4 Agent | `create_agent(ChatOpenAI, tools, system_prompt)` with grounding rules + full trace printer |
| 5 Resources | Own server, `client.get_resources()` → Blobs → added to system prompt |
| 6 Complete agent | Both servers, tools + resources, disclaimer guardrail, 3 test scenarios |
| 8 (optional) | Covered by the document-analysis use case (list, search, read, answer) |

## 4. Main evidence: one query traced end to end

Full trace: [`runs/run4_resources_with_guardrail.txt`](./runs/run4_resources_with_guardrail.txt)

**Query:** *"What does an investor pay per year in the Alpenblick Global Equity Fund, and how much of that goes to the fund manager?"*

**Resources injected into the prompt:** `fund://glossary` (TER vs. management fee), `fund://disclaimer`

**Tool calls (MCP):**
```
🔧 list_directory(docs)          -> fee_schedule.md, fund_factsheet.md, team.md
🔧 read_multiple_files([fee_schedule.md, fund_factsheet.md])
   | Management fee        | 0.70% per year (included in TER)|      <- fee_schedule.md
   - Ongoing charges (TER): 0.85% per year                           <- fund_factsheet.md
```

**Final output:**
> An investor in the Alpenblick Global Equity Fund pays an ongoing charge (TER) of 0.85% per year. Out of this, the management fee is 0.70% per year, which is included in the TER [fee_schedule.md][fund_factsheet.md].
>
> Disclaimer: All data refers to a fictional fund and is for educational purposes only. This is not investment advice. *(added by the code guardrail)*

**Verification:**

| Claim | Evidence in tool output |
|---|---|
| TER 0.85% per year | `fund_factsheet.md`: "Ongoing charges (TER): 0.85% per year" ✅ |
| Management fee 0.70%, included in TER | `fee_schedule.md`: "Management fee 0.70% per year (included in TER)" ✅ |
| Disclaimer | Not written by the LLM → appended by `apply_disclaimer_guardrail()` ⚠️ |

## 5. Failures and limitations

**Failure 1 – Wrong "Not found" (fixed)** · [`runs/run1_failure_search_files.txt`](./runs/run1_failure_search_files.txt)
The agent searched with `search_files("*Alpenblick*")`, got "No matches found", read **zero files** and answered *"Not found in the documents."* Cause: `search_files` only matches **file names**, not contents. Fix: system prompt v2 explains this and forbids "Not found" unless files were actually read → [`runs/run2_success_after_prompt_fix.txt`](./runs/run2_success_after_prompt_fix.txt).

**Failure 2 – Plausible but unsupported answer (open)** · [`runs/run5_complete_agent_3_scenarios.txt`](./runs/run5_complete_agent_3_scenarios.txt), scenario 2
Answer: *"Novo Nordisk is the healthcare company listed … [fund_factsheet.md]"*. The factsheet only says "Novo Nordisk – 4.2%" and never mentions the sector. The fact comes from the LLM's general knowledge, but the source tag makes it **look** grounded. → A citation tag is not proof; only the trace shows it.

**Limitation 3 – LLM ignores the disclaimer rule**
The disclaimer resource says it must be in every answer. The LLM forgot it in **4 of 4** answers (run 4 + run 5). Fixed in code with a guardrail instead of trusting the prompt.

**Limitation 4 – Resources are invisible evidence**
Resources go silently into the prompt and never appear as a tool call. The glossary was never cited, so its influence on the answer cannot be proven. My trace now prints the injected resource content, but it still cannot show *whether* the LLM used it.

**Limitation 5 – Outdated API in the instructions**
`MultiServerMCPClient.get_langchain_tools()` does not exist in `langchain-mcp-adapters 0.3.2` (now `get_tools()`), and `async with MultiServerMCPClient(...)` raises `NotImplementedError`. Each call also starts a new server process (no persistent connection), which adds latency.

## 6. Where could the system produce a plausible but unsupported answer?

1. **Facts mixed with world knowledge** (Failure 2): correct-sounding sector/context added by the LLM and tagged with a document source.
2. **Similar numbers in different files**: TER 0.85% vs. management fee 0.70% – a vague question ("What are the fees?") could get a real, cited, but wrong number.
3. **Resource-based context**: anything the LLM takes from the injected glossary has no tool call in the trace and cannot be verified.

## 7. Optional – MCP vs. direct API integration (Step 7, short)

| | MCP (this lab) | Direct integration (own `@tool` functions) |
|---|---|---|
| Setup | Config of a ready-made server (3 lines) + adapter | Write and maintain every file function myself |
| Reuse | Same server works in Claude Desktop, other frameworks | Only in this LangChain code |
| Control | Server decides which tools exist → had to filter 9 unsafe ones | Only the tools I write exist |
| Overhead | Extra process per call, Node.js dependency | Direct Python call, no extra process |

For one small document folder, direct tools would be simpler; MCP pays off as soon as several integrations or several clients are needed.
