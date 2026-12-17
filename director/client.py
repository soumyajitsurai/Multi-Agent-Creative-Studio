import json
import os
from pathlib import Path

import httpx
import yaml
from a2a.client import A2ACardResolver, create_client
from a2a.client.client import ClientConfig
from a2a.client.errors import A2AClientTimeoutError
from a2a.helpers import get_message_text, new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest

from common.public_url import on_public_host, public_base

CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "agents.yaml"


def agent_urls() -> dict[str, str]:
    return yaml.safe_load(CONFIG_PATH.read_text())


async def call_agent(name: str, payload: dict, *, transport=None, token: str | None = None) -> dict:
    url = on_public_host(agent_urls()[name]).rstrip("/")
    if token is None:
        token = os.environ.get("AGENT_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with httpx.AsyncClient(
        transport=transport,
        base_url=public_base(),
        headers=headers,
        timeout=httpx.Timeout(300.0),
    ) as http:
        resolver = A2ACardResolver(http, base_url=url)
        card = await resolver.get_agent_card()
        client = await create_client(
            agent=card,
            client_config=ClientConfig(streaming=False, httpx_client=http),
        )
        message = new_text_message(json.dumps(payload), role=Role.ROLE_USER)
        request = SendMessageRequest(message=message)
        try:
            reply = None
            async for event in client.send_message(request):
                if event.HasField("message"):
                    reply = json.loads(get_message_text(event.message))
                elif event.HasField("task") and event.task.status.HasField("message"):
                    reply = json.loads(get_message_text(event.task.status.message))
        except A2AClientTimeoutError as exc:
            raise TimeoutError(name) from exc
        if not isinstance(reply, dict):
            raise TypeError("agent reply is not a JSON object")
        return reply
