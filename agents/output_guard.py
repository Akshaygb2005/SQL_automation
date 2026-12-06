import re
from disha_projects.MYSQL_auto_v2.agents.input_guardrail import FORBIDDEN_KEYWORDS
from disha_projects.MYSQL_auto_v2.config import AgentState


def check_delete_output_node(state: AgentState) -> AgentState:
  if state.get("error_message"):
    return {**state, "is_safe": False, "next_step": "end"}

  sql = state.get("sql_query", "").strip()
  clean_sql = sql.rstrip(";").strip()

  if ";" in clean_sql:
    return {
        **state,
        "is_safe": False,
        "next_step": "end",
        "error_message": "Blocked (SQL): Multiple SQL statements detected.",
    }

  tokens = re.findall(r"[A-Za-z0-9_]+", clean_sql)
  if not tokens or tokens[0].upper() not in {"SELECT", "WITH"}:
    return {
        **state,
        "is_safe": False,
        "next_step": "end",
        "error_message": "Blocked (SQL): Query must start with SELECT or WITH.",
    }

  for tok in tokens:
    if tok.upper() in FORBIDDEN_KEYWORDS:
      return {
          **state,
          "is_safe": False,
          "next_step": "end",
          "error_message": (
              f"Blocked (SQL): Forbidden keyword '{tok.upper()}' in output."
          ),
      }

  return {
      **state,
      "is_safe": True,
      "next_step": "executer",
      "error_message": "",
  }