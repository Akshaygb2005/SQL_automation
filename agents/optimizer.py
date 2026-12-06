from disha_projects.MYSQL_auto_v2.config import AgentState, optimizer_llm
from pydantic import BaseModel, Field


class OptimizedPrompt(BaseModel):
  compressed_spec: str = Field(
      description=(
          "Concise bulleted specification under 120 words preserving all"
          " filters, dates, metrics, sorting, and limits."
      )
  )
  detected_entities: list[str] = Field(default_factory=list)


optimizer_chain = optimizer_llm.with_structured_output(OptimizedPrompt)


def optimizer_node(state: AgentState) -> AgentState:
  result: OptimizedPrompt = optimizer_chain.invoke([
      (
          "system",
          (
              "Compress long user requests (>300 words) into a concise bulleted"
              " MySQL requirement under 120 words. Preserve all filters, dates,"
              " limits, and metrics. Do NOT write SQL."
          ),
      ),
      ("human", state["raw_prompt"]),
  ])

  return {
      **state,
      "optimized_prompt": result.compressed_spec,
      "detected_tables": result.detected_entities,
  }