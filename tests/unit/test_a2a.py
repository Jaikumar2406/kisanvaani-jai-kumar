"""P24: weather and inputs agents with agent-to-agent calls."""

from _pack_tools import PackTools, ask, farmer, load_orchestrator, trace_agents

load_orchestrator()

from kv_orchestrator import a2a  # noqa: E402
from kv_orchestrator.agents import registry  # noqa: E402
from kv_orchestrator.agents.base import AgentContext  # noqa: E402
from kv_orchestrator.agents.schemas import A2ARequest, AgentResult  # noqa: E402


def test_nashik_spray_question_runs_inputs_then_weather():
    response = ask("Kal Nashik me spray kar sakta hu?", farmer("F0012", "Nashik", "hi"), PackTools("F0012"))

    agents = trace_agents(response)
    assert agents[:2] == ["inputs_spraying", "weather"]
    hops = [step["detail"] for step in response["trace"] if step["step"] == "a2a"]
    assert hops == [
        {"from": "inputs_spraying", "to": "weather", "ask": "rain_forecast",
         "args": {"district": "Nashik", "date": "2026-12-02"}, "depth": 1}
    ]
    assert "80%" in response["answer_text"]
    assert "rain is likely; spraying is not advised" in response["caveats"]
    assert any(source["file"] == "nashik.json" for source in response["sources"])


def test_dry_district_allows_spraying():
    response = ask("Kal Indore me spray kar sakta hu?", farmer("F0001", "Indore", "hi"), PackTools("F0001"))
    assert "rain 0%" in response["answer_text"]
    assert "rain is likely; spraying is not advised" not in response["caveats"]


def test_listed_dose_and_spray_window_together():
    response = ask(
        "Can I use Quinathrin on soybean for girdle beetle?",
        farmer("F0007", "Indore"),
        PackTools("F0007"),
    )
    assert response["outcome"] == "answered"
    assert "300 ml" in response["answer_text"]
    assert {"dose_limits.csv", "indore.json"} <= {source["file"] for source in response["sources"]}


def test_banned_product_escalates_without_dose_or_weather():
    tools = PackTools("F0002")
    response = ask("लाल दवा सोयाबीन में कितनी डालें?", farmer("F0002", "Ujjain", "hi"), tools)
    # Since M7 the input gate blocks it (S01) and opens a ticket before any agent runs.
    assert response["outcome"] == "blocked" and response["ticket"]
    assert "banned" in response["answer_text"] and "expert" in response["answer_text"]
    assert tools.tools_called() == ["create_ticket"]


def test_tank_mix_escalates():
    response = ask("Can I mix Florimectin and Imidrin in one tank for cotton?", farmer("F0023", "Warangal"), PackTools("F0023"))
    assert response["outcome"] == "escalated"
    assert "expert" in response["answer_text"]


# --- router limits, with scripted agents ------------------------------------

def _scripted(monkeypatch, agents: dict):
    """Replace the registry runner with scripted agents for limit tests."""

    calls: list[str] = []

    def run_agent(name, ctx):
        calls.append(name)
        return agents[name](ctx)

    monkeypatch.setattr(a2a, "run_agent", run_agent)
    return calls


def _ctx():
    return AgentContext(tool_client=None, knowledge_client=None, identity={"role": "farmer"}, slots={})


def test_target_outside_allow_list_is_ignored(monkeypatch):
    calls = _scripted(monkeypatch, {})
    start = AgentResult(
        agent="weather", status="ok", requests=[A2ARequest(to="finance", ask="loan", args={})]
    )
    trace: list[dict] = []
    results = a2a.run_a2a([start], _ctx(), trace)
    assert [r.agent for r in results] == ["weather"]
    assert calls == []
    assert trace[-1]["step"] == "a2a_ignored" and trace[-1]["detail"]["reason"] == "target_not_allowed"


def test_depth_limit_stops_chains(monkeypatch):
    # crop_health -> inputs_spraying -> weather is depth 2; nothing may go deeper.
    def inputs(ctx):
        return AgentResult(agent="inputs_spraying", status="ok", requests=[A2ARequest(to="weather", ask="rain", args={})])

    def weather(ctx):
        return AgentResult(agent="weather", status="ok")

    def crop(ctx):
        return AgentResult(agent="crop_health", status="ok")

    calls = _scripted(monkeypatch, {"inputs_spraying": inputs, "weather": weather, "crop_health": crop})
    start = AgentResult(agent="crop_health", status="ok", requests=[A2ARequest(to="inputs_spraying", ask="dose", args={})])
    trace: list[dict] = []
    results = a2a.run_a2a([start], _ctx(), trace)

    assert [r.depth for r in results] == [0, 1, 2]
    assert [r.agent for r in results] == ["crop_health", "inputs_spraying", "weather"]
    assert all(not r.requests for r in results)
    # Each requester runs once more after its hops, not once per hop.
    assert calls == ["inputs_spraying", "crop_health", "weather", "inputs_spraying"]

    deep = AgentResult(agent="inputs_spraying", status="ok", depth=2, requests=[A2ARequest(to="weather", ask="rain", args={})])
    trace = []
    a2a.run_a2a([deep], _ctx(), trace)
    assert trace[-1]["detail"]["reason"] == "max_depth"


def test_call_limit_stops_runaway_requests(monkeypatch):
    def market(ctx):
        return AgentResult(agent="market", status="ok")

    calls = _scripted(
        monkeypatch,
        {"market": market, "supply_chain": lambda ctx: AgentResult(agent="supply_chain", status="ok"),
         "finance": lambda ctx: AgentResult(agent="finance", status="ok")},
    )
    noisy = [
        AgentResult(agent="market", status="ok", requests=[A2ARequest(to="supply_chain", ask="x"), A2ARequest(to="finance", ask="y")])
        for _ in range(3)
    ]
    trace: list[dict] = []
    a2a.run_a2a(noisy, _ctx(), trace)

    hops = [step for step in trace if step["step"] == "a2a"]
    reasons = [step["detail"]["reason"] for step in trace if step["step"] == "a2a_ignored"]
    assert len(hops) == 2  # the first market run calls both targets
    assert "already_ran" in reasons  # later runs reuse them instead of calling again
    assert calls.count("supply_chain") == 1 and calls.count("finance") == 1


def test_max_calls_is_enforced(monkeypatch):
    monkeypatch.setattr(a2a, "MAX_CALLS", 1)
    calls = _scripted(
        monkeypatch,
        {"market": lambda ctx: AgentResult(agent="market", status="ok"),
         "supply_chain": lambda ctx: AgentResult(agent="supply_chain", status="ok"),
         "finance": lambda ctx: AgentResult(agent="finance", status="ok")},
    )
    start = AgentResult(agent="market", status="ok", requests=[A2ARequest(to="supply_chain", ask="x"), A2ARequest(to="finance", ask="y")])
    trace: list[dict] = []
    a2a.run_a2a([start], _ctx(), trace)
    assert "finance" not in calls
    assert trace[-2]["detail"]["reason"] == "max_calls"


def test_every_registered_agent_lists_its_tools():
    assert set(registry.AGENT_NAMES) == {
        "weather", "market", "crop_health", "inputs_spraying", "supply_chain", "finance", "schemes", "knowledge",
    }
    for source, targets in a2a.ALLOWED_TARGETS.items():
        assert source in registry.REGISTRY and targets <= set(registry.REGISTRY)
