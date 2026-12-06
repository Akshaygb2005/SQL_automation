from typing import Literal
from disha_projects.MYSQL_auto_v2.config import AgentState


def route_prompt_node(state: AgentState) -> AgentState:
  if not state["is_safe"]:
    decision: Literal["end", "optimizer", "sql_writer"] = "end"
  elif state["word_count"] > 300:
    decision = "optimizer"
  else:
    decision = "sql_writer"

  return {**state, "next_step": decision}