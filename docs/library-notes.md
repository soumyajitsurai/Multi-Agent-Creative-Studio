# Library calls

These are the calls the app uses. Copy them. The running app does not read this file.

## LangGraph and the text model

```python
import os
from typing import TypedDict

from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph


class State(TypedDict):
    text: str


def write(state: State) -> dict:
    model = ChatOpenAI(model=os.environ["TEXT_MODEL"])
    reply = model.invoke(state["text"])
    return {"text": reply.content}


graph = StateGraph(State)
graph.add_node("write", write)
graph.add_edge(START, "write")
graph.add_edge("write", END)
chain = graph.compile()
```

`TEXT_MODEL` and `OPENAI_API_KEY` come from the environment. The key is never written in code.

## A2A server

Each specialist is one of these, mounted on the FastAPI app at `/a2a/<name>`.

```python
from a2a.server.agent_execution import AgentExecutor
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill


class CopywriterExecutor(AgentExecutor):
    async def execute(self, context, event_queue) -> None:
        # read the caller's text, run the LangGraph graph, send one JSON reply
        ...

    async def cancel(self, context, event_queue) -> None:
        return None


card = AgentCard(
    name="Copywriter",
    description="Writes exactly three captions",
    version="0.1.0",
    default_input_modes=["text"],
    default_output_modes=["text"],
    capabilities=AgentCapabilities(),
    skills=[],
    supported_interfaces=[
        AgentInterface(
            protocol_binding="JSONRPC",
            url="http://localhost:8000/a2a/copywriter",
            protocol_version="1.0",
        )
    ],
)

handler = DefaultRequestHandler(
    agent_executor=CopywriterExecutor(),
    task_store=InMemoryTaskStore(),
    agent_card=card,
)
```

Add `create_agent_card_routes(card)` and `create_jsonrpc_routes(handler, "/")` onto a small app, then mount that app:

```python
app.mount("/a2a/copywriter", copywriter_app)
```

Do the same for `strategist`, `designer`, `critic`, and `pm`.

A call without `Authorization: Bearer <AGENT_TOKEN>` gets 401. `/health` and the agent card stay open.

## A2A client

The Director uses this to call one specialist.

```python
from a2a.client import A2ACardResolver, create_client
from a2a.client.client import ClientConfig
from a2a.helpers import new_text_message
from a2a.types import Role, SendMessageRequest

resolver = A2ACardResolver(httpx_client, base_url="http://localhost:8000/a2a/critic")
card = await resolver.get_agent_card()
client = await create_client(agent=card, client_config=ClientConfig(streaming=False))
message = new_text_message(json_text, role=Role.ROLE_USER)
request = SendMessageRequest(message=message)
```

Send `AGENT_TOKEN` on the httpx client as `Authorization: Bearer <AGENT_TOKEN>`. The message body is the JSON object from the contract. The reply is one JSON object.

## MCP

One tool, on the same FastAPI app, at `/mcp`.

```python
from fastmcp import FastMCP

mcp = FastMCP("notion")


@mcp.tool
def create_campaign_page(
    title: str,
    brief: str,
    captions: list[str],
    image_urls: list[str],
    timeline: list[dict],
    run_id: str,
) -> dict:
    # create the Notion page, or return {"error": "..."}
    return {"page_url": page_url}


mcp_app = mcp.http_app(stateless_http=True)
app.mount("/mcp", mcp_app)
```

Only the Project Manager calls this tool. It sends the same bearer token.

## Blob

The Designer uploads image bytes and keeps the URL.

```python
from vercel import blob

uploaded = await blob.put_blob(
    f"campaigns/{run_id}/{round}-1.png",
    image_bytes,
    access="public",
    content_type="image/png",
    allow_overwrite=True,
)
url = uploaded.url
```

The reply to the Director contains `url` and the prompt. It does not contain the bytes.

## Cost estimate

Writing and the picture add `cost` on the specialist reply. The Director already sums that field. Search stays at 0. Rates are dollars per 1M tokens.

```python
from common.cost import image_cost, text_cost

writing = text_cost(reply)
picture = image_cost(image_response)
```

## Campaign record

When `DATABASE_URL` is set, the run routes read and write one Postgres row. The value is the pooled Neon connection string. The laptop uses `.data/runs` when the setting is empty.

```python
import os

import psycopg

conn = await psycopg.AsyncConnection.connect(
    os.environ["DATABASE_URL"],
    autocommit=True,
    connect_timeout=30,
    prepare_threshold=None,
)
await conn.execute(
    """
    INSERT INTO runs (run_id, updated_at, body)
    VALUES (%s, now(), %s::jsonb)
    ON CONFLICT (run_id) DO UPDATE
    SET updated_at = now(), body = EXCLUDED.body
    """,
    (run_id, payload),
)
```

`prepare_threshold=None` is required on the pooler. The picture bytes stay out of the row. The row holds the public image link.

The same save writes the estimate:

```python
await conn.execute(
    """
    INSERT INTO campaign_cost (run_id, cost, updated_at)
    VALUES (%s, %s, now())
    ON CONFLICT (run_id) DO UPDATE
    SET cost = EXCLUDED.cost, updated_at = now()
    """,
    (run_id, cost),
)
```
