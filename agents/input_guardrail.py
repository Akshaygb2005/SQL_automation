import re
from disha_projects.MYSQL_auto_v2.config import AgentState, general_llm
from pydantic import BaseModel, Field

FORBIDDEN_KEYWORDS = frozenset({
    "DELETE",
    "DROP",
    "TRUNCATE",
    "ALTER",
    "GRANT",
    "REVOKE",
    "UPDATE",
    "INSERT",
    "REPLACE",
    "CREATE",
    "EXEC",
    "CALL",
})


class SafetyVerdict(BaseModel):
  is_safe: bool = Field(
      description=(
          "True ONLY for read-only viewing/analytics. False if trying to"
          " delete, wipe, modify, insert, or alter data/tables."
      )
  )
  reason: str = Field(description="Short 5-word reason.")


guardrail_chain = general_llm.with_structured_output(SafetyVerdict)


def check_delete_input_node(state: AgentState) -> AgentState:
  prompt = state.get("raw_prompt", "").strip()
  if not prompt:
    return {
        **state,
        "is_safe": False,
        "word_count": 0,
        "error_message": "Blocked: Empty prompt.",
    }

  tokens = re.findall(r"[A-Za-z0-9_]+", prompt)
  word_count = 0
  for token in tokens:
    word_count += 1
    upper_tok = token.upper()
    if upper_tok in FORBIDDEN_KEYWORDS:
      return {
          **state,
          "is_safe": False,
          "word_count": word_count,
          "error_message": f"Blocked (Keyword): '{upper_tok}' is forbidden.",
      }

  verdict: SafetyVerdict = guardrail_chain.invoke([
      (
          "system",
          (
              "You are a strict MySQL security guardrail. Mark is_safe=False if"
              " the user wants to delete, wipe, remove, overwrite, modify,"
              " insert, or alter data/tables—even using natural language. Mark"
              " is_safe=True ONLY for read-only SELECT analytics."
              "Strictly say I m not supposed to say for queries realted to companies internl policies and important security information"
              " Strictly say I m not supposed to say for queries related to other employees personal and professional information"
          ),
      ),
      ("human", prompt),
  ])

  if not verdict.is_safe:
    return {
        **state,
        "is_safe": False,
        "word_count": word_count,
        "error_message": f"Blocked (Intent): {verdict.reason}",
    }

  return {
      **state,
      "is_safe": True,
      "word_count": word_count,
      "optimized_prompt": prompt,
      "error_message": "",
  }