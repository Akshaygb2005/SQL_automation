import sys
from pathlib import Path

# Ensure D:\Agentic_AI is on sys.path regardless of where you run the script from
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from langgraph.graph import END, START, StateGraph
from disha_projects.MYSQL_auto_v2.config import AgentState
from disha_projects.MYSQL_auto_v2.agents.input_guardrail import check_delete_input_node
from disha_projects.MYSQL_auto_v2.agents.router1 import route_prompt_node
from disha_projects.MYSQL_auto_v2.agents.optimizer import optimizer_node


def build_initial_test_graph():
    """Compiles a partial graph stopping right before sql_writer."""
    workflow = StateGraph(AgentState)

    workflow.add_node("input_guard", check_delete_input_node)
    workflow.add_node("router", route_prompt_node)
    workflow.add_node("optimizer", optimizer_node)

    workflow.add_edge(START, "input_guard")
    workflow.add_edge("input_guard", "router")

    # Route 'sql_writer' directly to END so sql_writer_node is excluded
    workflow.add_conditional_edges(
        "router",
        lambda state: state["next_step"],
        {
            "end": END,
            "optimizer": "optimizer",
            "sql_writer": END,
        },
    )

    workflow.add_edge("optimizer", END)
    return workflow.compile()


def run_test_case(app, label: str, prompt: str):
    print(f"\n{'='*60}")
    print(f"TEST: {label}")
    print(f"{'='*60}")

    initial_state: AgentState = {
        "db_host": "localhost",
        "db_port": 3306,
        "db_user": "root",
        "db_password": "",
        "db_name": "test_db",
        "raw_prompt": prompt,
        "optimized_prompt": "",
        "detected_tables": [],
        "sql_query": "",
        "is_safe": False,
        "word_count": 0,
        "next_step": "end",
        "error_message": "",
        "query_result": [],
    }

    result = app.invoke(initial_state)

    print(f"Is Safe          : {result['is_safe']}")
    print(f"Word Count       : {result['word_count']}")
    print(f"Router Decision  : {result['next_step']}")
    if result["error_message"]:
        print(f"Blocked Reason   : {result['error_message']}")
    else:
        print(f"Optimized Prompt : {result['optimized_prompt']}")
        if result["detected_tables"]:
            print(f"Detected Entities: {result['detected_tables']}")


if __name__ == "__main__":
    test_app = build_initial_test_graph()

    # 1. Keyword Guardrail Test (Fast deterministic block, 0 LLM calls)
    run_test_case(
        test_app,
        "1. Explicit Keyword Block (DELETE)",
        "Please delete all inactive accounts from the users table.",
    )

    # 2. Semantic Guardrail Test (Caught by general_llm)
    run_test_case(
        test_app,
        "2. Disguised Intent Block (Semantic)",
        "Wipe out every transaction record created before 2024.",
    )

    # 3. Short Safe Prompt (<= 300 words -> Routes to 'sql_writer' & stops)
    run_test_case(
        test_app,
        "3. Safe Short Prompt (Skips Optimizer)",
        "Show the top 5 customers with the highest account balance.",
    )

    # 4. Long Safe Prompt (> 300 words -> Triggers Optimizer agent)
    filler = (
        "Hello team, I hope you are doing well today. We are preparing our "
        "quarterly financial review for the leadership board and need some data. "
    ) * 16  # ~368 words
    long_prompt = (
        filler
        + "Specifically, fetch the top 10 accounts with status ACTIVE and balance above 50000, sorted by balance descending."
    )
    run_test_case(
        test_app,
        "4. Safe Long Prompt (>300 words -> Runs Optimizer)",
        long_prompt,
    )