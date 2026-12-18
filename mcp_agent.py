import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain_openai import ChatOpenAI

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


async def main():
    model = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    traces = []

    async with MCPAdapter(ROOT / "mcp_server.py") as adapter:
        tools = await adapter.list_tools()

        agent = create_agent(
            model=model,
            tools=tools,
            system_prompt=(
                "You answer questions about the fictional GreenSpring project. "
                "Read the project note using the tool before answering. "
                "Use only facts returned by the tool. "
                "Preserve uncertainties and distinguish plans from approvals. "
                "If information is missing, say it is not specified. "
                "Identify the project note as your source."
            ),
        )

        questions = [
            "What is the planned thermal capacity of GreenSpring?",
            "What is the approved budget of GreenSpring?",
        ]

        for question in questions:
            result = await agent.ainvoke({
                "messages": [{"role": "user", "content": question}]
            })

            print(f"\n--- QUESTION ---\n{question}")

            for message in result["messages"]:
                message.pretty_print()

            traces.append({
                "question": question,
                "messages": [
                    message.model_dump(mode="json")
                    for message in result["messages"]
                ],
            })

    output_dir = ROOT / "outputs"
    output_dir.mkdir(exist_ok=True)
    (output_dir / "agent_runs.json").write_text(
        json.dumps(traces, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("\nTrace opgeslagen: outputs/agent_runs.json")


if __name__ == "__main__":
    asyncio.run(main())
