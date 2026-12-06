from disha_projects.MYSQL_auto_v2.agents.executer import executer_node
from disha_projects.MYSQL_auto_v2.agents.input_guardrail import check_delete_input_node
from disha_projects.MYSQL_auto_v2.agents.optimizer import optimizer_node
from disha_projects.MYSQL_auto_v2.agents.output_guard import check_delete_output_node
from disha_projects.MYSQL_auto_v2.agents.router1 import route_prompt_node
from disha_projects.MYSQL_auto_v2.agents.sql_writer import sql_writer_node
from disha_projects.MYSQL_auto_v2.config import AgentState
from langgraph.graph import END, START, StateGraph


def build_graph():
  workflow = StateGraph(AgentState)

  workflow.add_node("input_guard", check_delete_input_node)
  workflow.add_node("router", route_prompt_node)
  workflow.add_node("optimizer", optimizer_node)
  workflow.add_node("sql_writer", sql_writer_node)
  workflow.add_node("output_guard", check_delete_output_node)
  workflow.add_node("executer", executer_node)

  workflow.add_edge(START, "input_guard")
  workflow.add_edge("input_guard", "router")

  workflow.add_conditional_edges(
      "router",
      lambda state: state["next_step"],
      {
          "end": END,
          "optimizer": "optimizer",
          "sql_writer": "sql_writer",
      },
  )

  workflow.add_edge("optimizer", "sql_writer")
  workflow.add_edge("sql_writer", "output_guard")

  workflow.add_conditional_edges(
      "output_guard",
      lambda state: state["next_step"],
      {
          "end": END,
          "executer": "executer",
      },
  )

  workflow.add_edge("executer", END)
  return workflow.compile()


def run_nl2sql_pipeline(
    prompt: str,
    db_user: str,
    db_password: str,
    db_name: str,
    db_host: str = "localhost",
    db_port: int = 3306,
) -> AgentState:
  """Public entrypoint for Streamlit or FastAPI clients."""
  app = build_graph()
  initial_state: AgentState = {
      "db_host": db_host,
      "db_port": db_port,
      "db_user": db_user,
      "db_password": db_password,
      "db_name": db_name,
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
  return app.invoke(initial_state)