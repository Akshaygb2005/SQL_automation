from disha_projects.MYSQL_auto_v2.config import AgentState, get_engine
from sqlalchemy import text


def executer_node(state: AgentState) -> AgentState:
  if not state["is_safe"]:
    return state

  try:
    engine = get_engine(
        user=state["db_user"],
        password=state["db_password"],
        host=state["db_host"],
        port=state["db_port"],
        database=state["db_name"],
    )
    with engine.connect() as conn:
      result = conn.execute(text(state["sql_query"]))
      rows = [dict(row._mapping) for row in result.fetchall()]
    return {
        **state,
        "query_result": rows,
        "error_message": "",
    }
  except Exception as exc:
    return {
        **state,
        "query_result": [],
        "error_message": f"Execution Error: {exc}",
    }