# MySQL Multi-Agent Text-to-SQL Backend — API Documentation

## 1. Architecture Overview

The backend implements a 6-node safety-first LangGraph state machine for read-only natural language querying across dynamic MySQL databases.

```text
START
  │
  ▼
[1. input_guard] ──(Deterministic Keywords + general_llm Semantic Check)
  │
  ▼
[1B. router] ─────┬──(is_safe == False)──────────► END
                  ├──(word_count > 300)──────────► [2. optimizer] ──┐
                  └──(word_count <= 300)────────────────────────────┼──► [3. sql_writer]
                                                                          │
                                                                          ▼
END ◄──(is_safe == False)── [4. output_guard] ◄───────────────────────────┘
  ▲                               │
  │                        (is_safe == True)
  │                               ▼
  └──────────────────────── [5. executer]



  # Install dependencies
pip install streamlit langchain-ollama langgraph sqlalchemy pymysql pandas pydantic

# Ensure Ollama models are pulled
ollama pull qwen3:4b
ollama pull gemma3:4b

# Launch the Streamlit Web UI
streamlit run disha_projects/MySQL_auto_v1/app.py