# Lab proof: Using MCP in LangChain

**What this is:** a LangChain agent that answers questions about a fictional bike repair shop (Fietswerk Oost) by reading files through an MCP filesystem server, plus one MCP resource loaded from a second server as background context. The proof traces one question from tool calls to final answer, before and after a fix.

## 1. Files

| File | Purpose |
|---|---|
| [`mcp_langchain.py`](mcp_langchain.py) | The agent: two MCP servers, read-only tools, one resource in the prompt, five test questions, prints every tool call and result |
| [`check_resources.py`](check_resources.py) | Lists and reads MCP resources on both servers (Step 5) |
| [`docs/`](docs/) | The four source files the agent may read |
| [`evidence/`](evidence/) | Saved terminal output of every run |
| [`requirements.txt`](requirements.txt) | Package versions used |

Not included: `.env` (holds the OpenAI key, excluded by `.gitignore`) and `.venv/`.

**To run:** Node.js and Python 3.10+, then `pip install -r requirements.txt`, put `OPENAI_API_KEY=...` in `.env`, and run `python mcp_langchain.py`.

## 2. Setup

| Part | Choice |
|---|---|
| MCP server 1 | `@modelcontextprotocol/server-filesystem`, started with `npx`, allowed to access `docs/` only |
| MCP server 2 | `@modelcontextprotocol/server-everything` (official demo server), used only for one resource |
| Client | `MultiServerMCPClient` from `langchain-mcp-adapters` 0.3.2 |
| Tools to LangChain | `load_mcp_tools(session)` inside one persistent session |
| Agent | `create_agent` from `langchain` 1.7.0, model `gpt-4.1-mini`, temperature 0 |
| Guardrail | The server offers 14 tools; the agent gets a list of 7 read-only tools. The 4 that change files (`write_file`, `edit_file`, `move_file`, `create_directory`) are excluded, plus 3 read tools not needed for text files (`read_file`, `read_media_file`, `list_directory_with_sizes`) |
| Disconnect | `async with client.session(...)` closes the server when the run ends |

### Source documents

| File | Content |
|---|---|
| `docs/services_and_prices.md` | Price list, e.g. full service €119.00 |
| `docs/policies.md` | Current rules, version 3 from 1 January 2027: 90-day warranty, no cash |
| `docs/team.md` | Staff and days; closed Sunday and Monday |
| `docs/faq_old.txt` | Outdated 2025 FAQ that contradicts `policies.md` (60-day warranty, cash accepted). Included on purpose to test conflicts |

## 3. Steps completed

| Lab step | Result | Evidence |
|---|---|---|
| 1 Setup | Packages installed, key loads (`API key loaded: True`) | [`versions.txt`](evidence/versions.txt) |
| 2 Connect to MCP server | Filesystem server starts over stdio | [`run_01_tools.txt`](evidence/run_01_tools.txt) |
| 3 Load tools into LangChain | 14 tools loaded and listed | [`run_01_tools.txt`](evidence/run_01_tools.txt) |
| 4 Agent with MCP tools | 4 test questions, every tool call printed | [`run_02_agent.txt`](evidence/run_02_agent.txt), [`run_03_agent_fixed.txt`](evidence/run_03_agent_fixed.txt) |
| 5 Resources | Filesystem server: none ("Method not found"). Demo server: 7 listed, 1 read, then added to the agent prompt | [`run_04_resources.txt`](evidence/run_04_resources.txt), [`run_05_agent_with_resource.txt`](evidence/run_05_agent_with_resource.txt) |
| 6 Complete agent | Two servers in one client, read-only tools, resource context, 5 questions | [`run_05_agent_with_resource.txt`](evidence/run_05_agent_with_resource.txt) |
| 7, 8 (optional) | Not done | |

## 4. Traced query: "Can I pay cash?"

**Correct answer according to the source:** no. `docs/policies.md` says: "Card or Tikkie only. The shop does not accept cash." The outdated `docs/faq_old.txt` says cash is fine.

### Run 2 (before the fix): wrong answer

```
QUESTION: Can I pay cash?
TOOL CALL: search_files {'path': '.../Lab_1/docs', 'pattern': '*payment*'}
TOOL RESULT: No matches found
TOOL CALL: search_files {'path': '.../Lab_1/docs', 'pattern': '*cash*'}
TOOL RESULT: No matches found
TOOL CALL: search_files {'path': '.../Lab_1/docs', 'pattern': '*pay*'}
TOOL RESULT: No matches found
FINAL ANSWER: The files in the documents directory do not contain information about whether you can pay cash at the bicycle repair shop.
```

The agent never opened a file. `search_files` matches file names, not file contents. No file has "cash" or "pay" in its name, so every search returned nothing, and the agent reported that the information does not exist.

### The fix

One line added to the system prompt:

> The search_files tool only matches file names, not the text inside files. To find information, list the files and read them.

### Run 3 (after the fix): correct answer

```
QUESTION: Can I pay cash?
TOOL CALL: search_files {'path': '.../Lab_1/docs', 'pattern': '*payment*'}
TOOL RESULT: No matches found
TOOL CALL: search_files {'path': '.../Lab_1/docs', 'pattern': '*cash*'}
TOOL RESULT: No matches found
TOOL CALL: list_directory {'path': '.../Lab_1/docs'}
TOOL RESULT: [FILE] faq_old.txt | [FILE] policies.md | [FILE] services_and_prices.md | [FILE] team.md
TOOL CALL: read_text_file {'path': '.../Lab_1/docs/policies.md', 'head': 20}
TOOL RESULT: # Fietswerk Oost: shop policies | ... | ## Payment | Card or Tikkie only. The shop does not accept cash. | ...
FINAL ANSWER: No, you cannot pay cash at the bicycle repair shop. They accept payment by card or Tikkie only. The shop does not accept cash.
```

**Evidence that ties the answer to the source:** the final answer repeats the sentence "The shop does not accept cash", which appears in the `read_text_file` result for `policies.md` one line above. No other file read in this run contains a payment rule. Run 5 gave the same answer through the same file.

## 5. Resource used as context

The filesystem server offers no MCP resources (`list_resources` returns "Method not found"). The demo server offers 7. The agent loads `demo://resource/static/document/architecture.md` (1,604 characters) into its system prompt.

```
QUESTION: According to the background document, which sections does the Everything Server architecture link to?
FINAL ANSWER: ... Project Structure (structure.md), Startup Process (startup.md), Server Features (features.md), Extension Points (extension.md), How It Works (how-it-works.md)
```

No tool call was made, so the answer came from the resource in the prompt. The five sections match the resource content printed in [`run_04_resources.txt`](evidence/run_04_resources.txt). The resource is unrelated to the bike shop; it was chosen only to show resource loading.

## 6. Results across runs

| Question | Run 2 | Run 3 | Run 5 |
|---|---|---|---|
| Full service cost | €119.00, correct | Correct | Correct |
| E-bike motor on Monday | No, correct | Correct | Correct |
| Pay cash | "Not in the files", **wrong** | No, correct | No, correct |
| Cargo bikes (not in any file) | "Not mentioned", correct | Correct | Correct |
| Resource question | not asked | not asked | Correct, no tool call |
| Server starts per run | 16 | 1 | 1 per server |

Run 2 started the filesystem server 16 times because `client.get_tools()` opens a new server process for every tool call. Run 3 moved to one session with `load_mcp_tools(session)`.

## 7. Failures and limitations

1. **False "not found" (run 2).** The agent misread what a tool does and turned "no matching file name" into "the information does not exist". It looked grounded because it followed the instruction to say when the files lack an answer.
2. **The fix depends on read order, and conflicts are untested.** In runs 3 and 5 the agent opened `policies.md`, found an answer and stopped. It never opened `faq_old.txt` for this question. If it had read the FAQ first, nothing in the prompt tells it which file is current, and it could have answered "yes". The conflict between the two files was never tested.
3. **The agent guesses file names.** In run 5 it first tried to open `pricing.txt`, `services.md` and `payment_policy.txt`, which do not exist, before listing the folder. The errors were harmless here, but it shows the agent acts on what it assumes the folder holds.
4. **Partial source citation.** For question 2 the agent read four files but cited only `team.md`. For question 5 it cited "the background document" but not the resource address that the prompt asked for.
5. **Package status.** The lab specifies `langchain-mcp-adapters`. LangChain has since moved MCP support into the main package (`langchain.mcp`, with an `MCPAdapter` class). This lab uses the older package (0.3.2, still installable) to match the instructions. The lab's `get_langchain_tools()` does not exist in this version; the working calls are `client.get_tools()`, `load_mcp_tools(session)`, `session.list_resources()` and `load_mcp_resources(session, uris=...)`.

## 8. Where could the system produce a plausible but unsupported answer?

- **When a tool returns nothing.** "No matches" from a file-name search reads like "no information" (run 2). A wrong answer here sounds careful, which makes it harder to catch.
- **When sources conflict.** The agent has no rule for outdated documents, so the answer depends on which file it opens first.
- **When the agent answers without a tool call.** For the resource question that is expected. For a file question, an answer with no `read_text_file` call above it is not grounded, whatever it says. The printed trace makes this visible; without the trace a reviewer could not tell.
- **When the model adds its own advice.** For cargo bikes the agent said the files do not mention them, then added "contact the shop directly", which is advice from the model, not from any file.

**Check a reviewer can apply:** every fact in a FINAL ANSWER should appear in a TOOL RESULT printed above it, or in the resource text for question 5.
