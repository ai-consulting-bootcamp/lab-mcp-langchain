# Lab proof: Using MCP in LangChain
delivered by Carolina Uchoa


## 1. Goal and files changed

**Goal:** connect a LangChain agent to MCP servers and show that each answer comes from evidence you can check: a tool result or an MCP resource.

| File | What it is |
|---|---|
| [mcp_langchain.py](mcp_langchain.py) | Client and agent, one section per lab step (Steps 1–6) |
| [step8_document_analysis.py](step8_document_analysis.py) | Step 8: document-analysis agent that writes an HTML trace report |
| [report.html](report.html) / [report_before_fix.html](report_before_fix.html) | Step 8 trace reports, after and before a prompt fix |
| [screenshots/](screenshots/) | Screenshots of both Step 8 reports |
| [resource_server.py](resource_server.py) | My own FastMCP server offering one resource: `context://engagement-brief` |
| [docs/](docs/) | Three short fictional client documents (the filesystem server can only read this folder) |
| [run_output.txt](run_output.txt) | Full output of one run, all steps |
| [requirements.txt](requirements.txt) | Python packages |

**Install:** `pip install -r requirements.txt`, and add `OPENAI_API_KEY` to a local `.env` file.

**Run:** `python mcp_langchain.py 2>/dev/null` (Python 3.14, Node v24 for `npx`, model `gpt-4.1-mini`, temperature 0).
Step 8: `python step8_document_analysis.py 2>/dev/null`, then open `report.html`.

**Setup:**

```
LangChain agent (create_agent + ChatOpenAI)
        │
MultiServerMCPClient (langchain-mcp-adapters 0.3.2)
   ├── filesystem: npx @modelcontextprotocol/server-filesystem docs/  → tools
   └── context:    python resource_server.py                        → resource
```

## 2. Evidence by step

### Step 1: Setup
`OPENAI_API_KEY: present (value hidden)`. The key is loaded from `.env`, which `.gitignore` keeps out of Git.

### Step 2: Connect to MCP server
The filesystem server is limited to `.../lab-mcp-langchain/docs`. It offers **16 tools** and **0 resources**.

### Step 3: Load MCP tools into LangChain
`client.get_tools()` returned 16 `StructuredTool`s. I kept 3 read-only tools, because the server also offers write tools such as `write_file` and `edit_file`:

```
- read_text_file (StructuredTool), args: ['path', 'tail', 'head']
- list_directory (StructuredTool), args: ['path']
- search_files (StructuredTool), args: ['path', 'pattern', 'excludePatterns']
```

Direct call with no LLM: `list_directory(docs/)` returned `[FILE] client_profile_northwind.md`, `[FILE] meeting_notes_2026-03-18.md` and `[FILE] project_plan.md`.

### Step 4: Agent with MCP tools (main query)

**Query:** *What discount did Northwind agree for unsold items, and from what time?*

**Tool evidence** (shortened; see [run_output.txt](run_output.txt)):
```
[tool call] read_text_file({'path': 'AI Consulting/lab-mcp-langchain/docs/Northwind Agreement.txt'})  ×4 → errors (guessed file)
[tool call] list_directory({'path': '.../docs'})
[tool call] read_text_file({'path': 'client_profile_northwind.md'})
[tool call] read_text_file({'path': 'meeting_notes_2026-03-18.md'})
[tool result] ... - Discount threshold agreed: unsold items get 35% off after 18:30. ...
```

**Final output:**
> Northwind agreed on a discount of 35% off for unsold items starting after 18:30. This information is from the file "meeting_notes_2026-03-18.md".

**Link to the source:** "35% off after 18:30" appears word for word in the `read_text_file` result for `docs/meeting_notes_2026-03-18.md`, and the answer names that file.

### Step 5: MCP resources
The context server lists `context://engagement-brief`. I read it with `client.get_resources(server_name="context", uris=...)` and added it to the system prompt.

**Query:** *What is this engagement's codename, and who approves a rollout?*
**Final output:** *The engagement's codename is NW-26, and the rollout decision is approved only by the engagement partner, M. Costa.*
The agent made **no MCP tool calls**. The context was supplied through the separately logged MCP resource read, and NW-26 and M. Costa appear in no file in `docs/`.

### Step 6: Complete agent (both servers)

| # | Query | Evidence | Final output |
|---|---|---|---|
| 1 | One-line status update with codename and pilot review date | Resource (NW-26, M. Costa) + `read_text_file(meeting_notes_2026-03-18.md)` ("review on 2026-04-29") | *Status update for partner M. Costa: Engagement NW-26 pilot review is scheduled for 2026-04-29.* |
| 2 | What client files do we have? | One `list_directory` call | Lists exactly the 3 files |
| 3 | What waste percentage did the Riverside pilot achieve? | Read all files; tried `meeting_notes_2026-04-29.md`, which does not exist | *The documents available do not contain the results… There is no file with the pilot results.* |

### Step 8: Practical example, document-analysis agent with HTML trace report

The agent reuses the Step 5 setup with an extra document-analysis prompt. `report.html` shows each question with a timeline of tool calls (failed ones in red), the raw results, the answer with its facts highlighted, and a **grounding check**: every date, time, percentage, number or code in the answer is searched for in the tool results and the resource.


| # | Query | Before fix | After fix |
|---|---|---|---|
| 1 | Short brief: goal, key decisions, next milestone | Gave up: looked for the brief as a file | Full brief, with the source files listed at the end rather than after each point (9 calls, 5 failed) |
| 2 | Which documents mention the 6% waste target? | Gave up: only searched file names | Read all 3 files and found `meeting_notes_2026-03-18.md` (7 calls, 0 failed) |
| 3 | How much revenue did the 35% discount cost? | Said it is not in the documents | Same, and lists the files it checked (5 calls, 1 failed) |

**Prompt fix (targeted improvement):** two prompt lines: "The background context above is NOT a file" and "Always call list_directory first". After the fix, all 12 facts in the answers were found in the evidence. Guessed file reads still happen, and Q1 did not cite a file after each point, so the fix only partly worked.

**Example card (Q2):** the agent read the files, the answer's facts are highlighted in the source, and the grounding check passes.

![Q2 card from the trace report](screenshots/report_q2_detail.png)

Full reports: [after the fix](screenshots/report.png) · [before the fix](screenshots/report_before_fix.png)

## 3. Failure / limitation

The model often guessed file names before it listed the folder (for example `Northwind Agreement.txt`, `riverside-pilot-results.txt` and `engagement-brief.txt`). This wasted 2–5 tool calls per question.

It also thought the MCP resource was a file in `docs/` and tried to open `engagement-brief.txt`. The guesses did not lead to wrong answers. The server only allowed access to one folder, and the prompt told the agent to answer only from what it had read.

Resource answers are harder to trace. They do not appear as tool results in the agent trace, so the only proof is the separate read log.

The Step 8 grounding check only matches text. It catches invented numbers and dates, but not unsupported claims written in words, and "18" counts as found inside "18:30".

The instructions use old method names. The current adapter uses `get_tools()`, not `get_langchain_tools()`, and has no method to list resources.

## 4. One reusable rule for the next lab

Every piece of context the agent uses must leave a trace I can show. Tool calls are logged automatically, but context loaded into the prompt (like an MCP resource) is not, so I log what I load and when, before the agent runs.
