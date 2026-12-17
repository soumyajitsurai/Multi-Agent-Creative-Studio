import json

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from a2a.helpers import new_text_message
from a2a.server.agent_execution import AgentExecutor
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types.a2a_pb2 import AgentCard

from common.public_url import public_base

AGENTS = (
    ("strategist", "Strategist"),
    ("copywriter", "Copywriter"),
    ("designer", "Designer"),
    ("critic", "Critic"),
    ("pm", "Project Manager"),
)


class _JsonRequest:
    def __init__(self, body: dict):
        self._body = body

    async def json(self):
        return self._body


class StudioExecutor(AgentExecutor):
    def __init__(self, slug: str, post):
        self.slug = slug
        self.post = post

    async def execute(self, context, event_queue) -> None:
        raw = context.get_user_input()
        try:
            body = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            body = {}
        if not isinstance(body, dict):
            body = {}
        if self.post is None:
            reply = {"agent": self.slug, "ok": True}
        else:
            response = await self.post(_JsonRequest(body))
            reply = json.loads(response.body)
        await event_queue.enqueue_event(new_text_message(json.dumps(reply)))

    async def cancel(self, context, event_queue) -> None:
        return None


def _card(slug: str, name: str) -> AgentCard:
    card = AgentCard(
        name=name,
        description=name,
        version="0.1.0",
        default_input_modes=["text"],
        default_output_modes=["text"],
    )
    card.supported_interfaces.add(
        url=f"{public_base()}/a2a/{slug}/rpc",
        protocol_binding="JSONRPC",
        protocol_version="1.0",
    )
    card.capabilities.SetInParent()
    skill = card.skills.add()
    skill.id = slug
    skill.name = name
    skill.description = name
    skill.tags.append(slug)
    return card


def smoke_app(slug: str, name: str) -> Starlette:
    card = _card(slug, name)

    async def smoke(_request):
        return JSONResponse({"agent": slug, "ok": True})

    post = smoke
    if slug == "copywriter":
        from agents.copywriter.graph import copywriter_post

        post = copywriter_post
    elif slug == "critic":
        from agents.critic.graph import critic_post

        post = critic_post
    elif slug == "pm":
        from agents.pm.graph import pm_post

        post = pm_post
    elif slug == "designer":
        from agents.designer.graph import designer_post

        post = designer_post
    elif slug == "strategist":
        from agents.strategist.graph import strategist_post

        post = strategist_post

    handler = DefaultRequestHandler(
        agent_executor=StudioExecutor(slug, post),
        task_store=InMemoryTaskStore(),
        agent_card=card,
    )
    routes = [
        *create_agent_card_routes(card),
        Route("/", endpoint=post, methods=["POST"]),
        *create_jsonrpc_routes(handler, "/rpc"),
    ]
    return Starlette(routes=routes)
