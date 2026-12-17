from typing import TypedDict

from langgraph.graph import END, START, StateGraph

import agents

MAX_REVISIONS = 2


class State(TypedDict, total=False):
    topic: str
    notes: str
    draft: str
    issues: list
    revisions: int
    final: str
    social: dict
    skip_social: bool
    removed: list
    titles: dict


def build_graph(model, tools):
    async def research_node(state: State):
        if state.get("notes"):  # the eval passes notes in so every arm sees the same facts
            return {}
        notes, evidence = await agents.gather(model, tools, state["topic"])
        return {"notes": notes, "titles": agents.titles_from_evidence(evidence)}

    async def write_node(state: State):
        return {"draft": await agents.write(model, state["topic"], state["notes"]),
                "revisions": 0}

    async def check_node(state: State):
        return {"issues": await agents.fact_check(model, state["notes"], state["draft"])}

    async def revise_node(state: State):
        draft = await agents.revise(model, state["notes"], state["draft"], state["issues"])
        return {"draft": draft, "revisions": state["revisions"] + 1}

    async def strip_node(state: State):
        draft, issues, removed = agents.strip_unsupported(state["draft"], state["issues"])
        return {"draft": draft, "issues": issues, "removed": removed}

    async def edit_node(state: State):
        return {"final": await agents.edit(model, state["notes"], state["draft"])}

    async def social_node(state: State):
        if state.get("skip_social"):  # the eval does not need posts, and they cost tokens
            return {}
        return {"social": await agents.repurpose(model, state["final"])}

    def route(state: State):
        # Loop back to the writer only while problems remain and the budget allows
        if state["issues"] and state["revisions"] < MAX_REVISIONS:
            return "revise"
        return "strip" if state["issues"] else "edit"

    g = StateGraph(State)
    for name, fn in [("research", research_node), ("write", write_node),
                     ("check", check_node), ("revise", revise_node), ("strip", strip_node), ("edit", edit_node),
                     ("social", social_node)]:
        g.add_node(name, fn)
    g.add_edge(START, "research")
    g.add_edge("research", "write")
    g.add_edge("write", "check")
    g.add_conditional_edges("check", route, {"revise": "revise", "strip": "strip", "edit": "edit"})
    g.add_edge("strip", "edit")
    g.add_edge("revise", "check")
    g.add_edge("edit", "social")
    g.add_edge("social", END)
    return g.compile()
