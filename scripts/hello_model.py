import os
from typing import TypedDict

from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph

PROMPT = "Write one upbeat sentence about a coffee shop."


class State(TypedDict):
    text: str


def write(state: State) -> dict:
    model = ChatOpenAI(model=os.environ["TEXT_MODEL"])
    reply = model.invoke(PROMPT)
    return {"text": reply.content}


def build_graph():
    graph = StateGraph(State)
    graph.add_node("write", write)
    graph.add_edge(START, "write")
    graph.add_edge("write", END)
    return graph.compile()


chain = build_graph()
