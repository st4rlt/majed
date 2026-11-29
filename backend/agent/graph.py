"""MAJED chat graph (Dalila pattern): topic_guard -> agent <-> tools -> number_guard -> END
(retry the agent once if a number is not in any tool result, then a fixed fallback).

After the graph, plain code (not the LLM) adds what must always be there:
  - labels (VALIDE / DECLARE_NON_VALIDE / RECOMMANDATION_IA) collected from tool results and the answer
  - sources: citations of the legal passages used, "tableau de suivi AFI" for tender / project data
  - a citation line when a legal tool was used but the answer cites no article / page
  - the "version consolidée à vérifier" warning when the 2014 decree text was used
"""
import json
import logging
import re
from typing import Annotated, Optional, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from agent.guards import number_guard, topic_guard
from agent.language import detect, reply_instruction
from agent.llm import get_llm
from agent.prompts import FALLBACK, REFUSAL, SOURCE_WORD, VERSION_WARNING, system_prompt, text_lang
from agent.tools import CURRENT_USER, DB_ERROR, LEGAL_TOOLS, NOT_ALLOWED, NOT_FOUND, TOOLS, tools_for
from app.clock import today
from app.config import get_settings

log = logging.getLogger(__name__)
MAX_TOOL_ROUNDS = 4
DATA_TOOLS = {"portfolio_summary", "list_tenders", "tender_status", "late_items", "project_status",
              "pending_declarations", "declaration_details", "deadline_rules"}
LABELS = ("VALIDE", "DECLARE_NON_VALIDE", "RECOMMANDATION_IA")


class State(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    system: str
    allowed_texts: list[str]
    topic: str
    rounds: int
    retried: bool
    number_fail: bool


def _llm():
    return get_llm().bind_tools(tools_for(CURRENT_USER.get().get("role")))


def guard_node(state: State) -> dict:
    return {"topic": topic_guard(_text(state["messages"][-1].content))}


def agent_node(state: State) -> dict:
    reply = _llm().invoke([SystemMessage(state["system"])] + state["messages"])
    return {"messages": [reply], "rounds": state.get("rounds", 0) + 1}


def number_guard_node(state: State) -> dict:
    answer = _text(state["messages"][-1].content)
    outputs = [_text(m.content) for m in state["messages"] if isinstance(m, ToolMessage)]
    bad = number_guard(answer, outputs, state.get("allowed_texts", []))
    if not bad:
        return {"number_fail": False}
    log.warning("number guard: %s not in tool results (retried=%s)", bad, state.get("retried"))
    if state.get("retried"):
        return {"number_fail": True}
    note = (f"CHECK FAILED: these numbers are not in any tool result: {', '.join(bad)}. Rewrite the answer using "
            "only numbers copied from tool results (call a tool if needed). Do not compute. Same language.")
    return {"messages": [HumanMessage(content=note)], "retried": True, "number_fail": False}


def after_guard(state: State) -> str:
    return END if state["topic"] == "off" else "agent"


def after_agent(state: State) -> str:
    last = state["messages"][-1]
    if isinstance(last, AIMessage) and last.tool_calls and state.get("rounds", 0) <= MAX_TOOL_ROUNDS:
        return "tools"
    return "number_guard"


def after_number_guard(state: State) -> str:
    return "agent" if isinstance(state["messages"][-1], HumanMessage) else END


def build_graph():
    g = StateGraph(State)
    g.add_node("topic_guard", guard_node)
    g.add_node("agent", agent_node)
    g.add_node("tools", ToolNode(TOOLS))
    g.add_node("number_guard", number_guard_node)
    g.add_edge(START, "topic_guard")
    g.add_conditional_edges("topic_guard", after_guard, ["agent", END])
    g.add_conditional_edges("agent", after_agent, ["tools", "number_guard"])
    g.add_edge("tools", "agent")
    g.add_conditional_edges("number_guard", after_number_guard, ["agent", END])
    return g.compile()


GRAPH = build_graph()


# ---------- helpers ----------


def _text(content: object) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content).strip()
    return str(content or "").strip()


def to_messages(history: list[dict], message: str) -> list[BaseMessage]:
    msgs: list[BaseMessage] = []
    for h in history[-get_settings().history_limit:]:
        cls = HumanMessage if h["role"] == "user" else AIMessage
        msgs.append(cls(content=h["content"][:1500]))
    msgs.append(HumanMessage(content=message))
    return msgs


def _json(text: str):
    try:
        return json.loads(text.split("…(tronqué)")[0]) if text[:1] in "[{" else None
    except ValueError:
        return None


def collect(tool_msgs: list[ToolMessage]) -> tuple[list[str], list[dict], list[str], bool]:
    """-> labels, sources, legal citations, decree used."""
    labels: set[str] = set()
    sources: list[dict] = []
    citations: list[str] = []
    decree = False
    for m in tool_msgs:
        content = _text(m.content)
        if content.startswith((NOT_FOUND, DB_ERROR, NOT_ALLOWED)):
            continue
        labels.update(x for x in re.findall(r'"label": "(\w+)"', content) if x in LABELS)
        if m.name in LEGAL_TOOLS:
            data = _json(content)
            if data is None:  # long result cut by _dump: read the citations straight from the text
                data = [{"citation": json.loads(f'"{c}"'), "rang": r} for c, r in
                        re.findall(r'"citation": "((?:[^"\\]|\\.)*)", "rang": "(\w+)"', content)]
            for hit in (data if isinstance(data, list) else [data] if data else []):
                c = hit.get("citation")
                if c and c not in citations:
                    citations.append(c)
                    sources.append({"title": c.split(" — ")[0], "ref": c, "url": None})
                decree = decree or (hit.get("rang") == "REGLEMENTAIRE" and "2014-1039" in (c or ""))
        elif m.name == "threshold_check":
            data = _json(content) or {}
            c = f"Décret 2014-1039, {data.get('article', 'art. 50')} — {data.get('version', '')}".rstrip(" —")
            if c not in citations:
                citations.append(c)
                sources.append({"title": c.split(" — ")[0], "ref": c, "url": None})
            decree = True
        elif m.name == "purchase_guide":
            data = _json(content) or {}
            c = f"Décret 2014-1039, art. 5, 9 et 50 à 53 — {data.get('version', '')}".rstrip(" —")
            if c not in citations:
                citations.append(c)
                sources.append({"title": c.split(" — ")[0], "ref": c, "url": None})
            decree = True
            if data.get("lignes_du_plan_AFI_de_meme_nature") and not any(
                    s["title"] == "Tableau de suivi AFI" for s in sources):
                sources.append({"title": "Tableau de suivi AFI", "ref": "plan prévisionnel (import Excel)", "url": None})
        elif m.name in DATA_TOOLS and not any(s["title"] == "Tableau de suivi AFI" for s in sources):
            sources.append({"title": "Tableau de suivi AFI", "ref": "données MAJED (import Excel + saisies)",
                            "url": None})
    return sorted(labels), sources, citations, decree


def finish(answer: str, tool_msgs: list[ToolMessage], fixed: str) -> tuple[str, list[str], list[dict]]:
    labels, sources, citations, decree = collect(tool_msgs)
    if re.search(r"recommandation ia\s*:|توصية", answer, re.I):
        labels = sorted(set(labels) | {"RECOMMANDATION_IA"})
    if citations and not re.search(r"\bart\.?\s*\d+|\barticle\s+\d+|\bp\.\s*\d+|الفصل\s*\d+", answer, re.I):
        answer += f"\n{SOURCE_WORD[fixed]} : {citations[0]}"
    if decree and not re.search(r"consolid|المنقح", answer, re.I):
        answer += "\n" + VERSION_WARNING[fixed]
    return answer, labels, sources


# ---------- entry point ----------


async def run_chat(message: str, history: list[dict], user: dict, lang: Optional[str] = None) -> dict:
    """user = {"id", "role"}. -> {message, lang, script, labels, sources, success}. Never raises."""
    detected, script = detect(message, history)
    lang = lang or detected
    fixed = text_lang(lang, script)
    token = CURRENT_USER.set({"id": user.get("id"), "role": user.get("role")})
    try:
        state = await GRAPH.ainvoke(
            {"messages": to_messages(history, message),
             "system": system_prompt(reply_instruction(lang, script), user.get("role") or "", today().isoformat()),
             "allowed_texts": [message] + [h["content"] for h in history],
             "rounds": 0, "retried": False, "number_fail": False},
            config={"recursion_limit": 2 * MAX_TOOL_ROUNDS + 8})
    except Exception:  # LLM down, no credit, timeout...
        log.exception("chat agent failed")
        return _result(FALLBACK[fixed], lang, script, [], [], success=False)
    finally:
        CURRENT_USER.reset(token)

    if state.get("topic") == "off":
        return _result(REFUSAL[fixed], lang, script, [], [], success=True)
    if state.get("number_fail"):
        return _result(FALLBACK[fixed], lang, script, [], [], success=False)
    last = state["messages"][-1]
    answer = _text(last.content) if isinstance(last, AIMessage) else ""
    if not answer:
        return _result(FALLBACK[fixed], lang, script, [], [], success=False)
    tool_msgs = [m for m in state["messages"] if isinstance(m, ToolMessage)]
    answer, labels, sources = finish(answer, tool_msgs, fixed)
    found_nothing = bool(tool_msgs) and all(_text(m.content).startswith((NOT_FOUND, DB_ERROR)) for m in tool_msgs)
    return _result(answer, lang, script, labels, sources, success=not found_nothing)


def _result(text: str, lang: str, script: str, labels: list[str], sources: list[dict], success: bool) -> dict:
    return {"message": text, "lang": lang, "script": script, "labels": labels, "sources": sources,
            "success": success}
