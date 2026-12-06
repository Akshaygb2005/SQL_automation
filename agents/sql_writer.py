from disha_projects.MYSQL_auto_v2.config import AgentState, get_engine, sql_llm
from pydantic import BaseModel, Field
from sqlalchemy import inspect


class GeneratedSQL(BaseModel):
  sql_query: str = Field(
      description=(
          "Valid, read-only MySQL SELECT query using exact schema names. No"
          " markdown fences."
      )
  )
  tables_used: list[str] = Field(
      description="Table names referenced in the query."
  )


sql_writer_chain = sql_llm.with_structured_output(GeneratedSQL)


def get_database_schema(state: AgentState) -> str:
  """Reflects tables, columns, and foreign keys for the user-selected database."""
  engine = get_engine(
      user=state["db_user"],
      password=state["db_password"],
      host=state["db_host"],
      port=state["db_port"],
      database=state["db_name"],
  )
  inspector = inspect(engine)
  lines = []
  for table in inspector.get_table_names():
    cols = ", ".join(
        f"`{c['name']}` {c['type']}" for c in inspector.get_columns(table)
    )
    fks = inspector.get_foreign_keys(table)
    fk_str = ""
    if fks:
      fk_parts = [
          f"FK({','.join(fk['constrained_columns'])} ->"
          f" {fk['referred_table']}.{','.join(fk['referred_columns'])})"
          for fk in fks
      ]
      fk_str = " | " + ", ".join(fk_parts)
    lines.append(f"Table `{table}`: ({cols}){fk_str}")
  return "\n".join(lines)


def sql_writer_node(state: AgentState) -> AgentState:
  schema_text = get_database_schema(state)
  if not schema_text:
    return {
        **state,
        "sql_query": "",
        "error_message": f"Database `{state['db_name']}` has no tables.",
    }

  result: GeneratedSQL = sql_writer_chain.invoke([
      (
          "system",
          (
              f"You are an expert MySQL 8.0 query writer for `{state['db_name']}`. "
              "Use ONLY provided tables and columns with backticks (`col`). "
              "Output ONLY a read-only SELECT statement."
          ),
      ),
      (
          "human",
          f"Schema:\n{schema_text}\n\nRequest:\n{state['optimized_prompt']}",
      ),
  ])

  return {
      **state,
      "sql_query": result.sql_query.strip(),
      "detected_tables": result.tables_used,
  }