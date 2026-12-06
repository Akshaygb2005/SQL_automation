import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import streamlit as st
from disha_projects.MYSQL_auto_v2.agents.sql_writer import get_database_schema
from disha_projects.MYSQL_auto_v2.config import (
    DEFAULT_HOST,
    DEFAULT_PASSWORD,
    DEFAULT_PORT,
    DEFAULT_USER,
    fetch_databases,
)
from disha_projects.MYSQL_auto_v2.AgentState.graph import run_nl2sql_pipeline

# ==========================================
# PAGE CONFIG & CUSTOM STYLING
# ==========================================
st.set_page_config(
    page_title="MySQL Multi-Agent Studio",
    page_icon="🗄️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.8rem;
        padding-bottom: 5rem;
    }
    .status-pill {
        display: inline-block;
        padding: 0.25rem 0.7rem;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 600;
        background-color: rgba(46, 125, 50, 0.18);
        color: #66bb6a;
        border: 1px solid rgba(102, 187, 106, 0.35);
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==========================================
# SESSION STATE INITIALIZATION
# ==========================================
defaults = {
    "db_host": DEFAULT_HOST,
    "db_port": DEFAULT_PORT,
    "db_user": DEFAULT_USER,
    "db_password": DEFAULT_PASSWORD,
    "databases": [],
    "selected_db": None,
    "conn_error": "",
    "messages": [],  # Stores past conversation turns for this session
}
for key, val in defaults.items():
  if key not in st.session_state:
    st.session_state[key] = val


def _connect_and_fetch_dbs():
  """Connects to MySQL using current sidebar credentials and loads user DBs."""
  try:
    dbs = fetch_databases(
        user=st.session_state.db_user,
        password=st.session_state.db_password,
        host=st.session_state.db_host,
        port=int(st.session_state.db_port),
    )
    st.session_state.databases = dbs
    st.session_state.conn_error = ""
    if dbs and st.session_state.selected_db not in dbs:
      st.session_state.selected_db = dbs[0]
  except Exception as exc:
    st.session_state.databases = []
    st.session_state.selected_db = None
    st.session_state.conn_error = str(exc)


# ==========================================
# SIDEBAR: MYSQL CONNECTION & DB SELECTOR
# ==========================================
with st.sidebar:
  st.header("⚙️ MySQL Connection")

  with st.form("mysql_credentials_form"):
    host_in = st.text_input("Server / Host", value=st.session_state.db_host)
    port_in = st.number_input("Port", value=int(st.session_state.db_port), step=1)
    user_in = st.text_input("SQL Username", value=st.session_state.db_user)
    pass_in = st.text_input(
        "SQL Password", value=st.session_state.db_password, type="password"
    )
    connect_btn = st.form_submit_button(
        "🔌 Connect / Refresh DBs", use_container_width=True, type="primary"
    )

  if connect_btn:
    st.session_state.db_host = host_in.strip()
    st.session_state.db_port = int(port_in)
    st.session_state.db_user = user_in.strip()
    st.session_state.db_password = pass_in
    _connect_and_fetch_dbs()

  # Connection feedback
  if st.session_state.conn_error:
    st.error(f"Connection Failed:\n{st.session_state.conn_error}")
  elif st.session_state.databases:
    st.success(f"Connected ({len(st.session_state.databases)} DBs found)")

  st.divider()
  st.subheader("🗄️ Target Database")

  db_list = st.session_state.databases
  selected_db = st.selectbox(
      "Choose Database",
      options=db_list if db_list else ["Connect above to load DBs"],
      index=db_list.index(st.session_state.selected_db)
      if db_list and st.session_state.selected_db in db_list
      else 0,
      disabled=not bool(db_list),
  )

  if db_list:
    st.session_state.selected_db = selected_db
    with st.expander("📋 Inspect Table Schema", expanded=False):
      schema_text = get_database_schema({
          "db_host": st.session_state.db_host,
          "db_port": st.session_state.db_port,
          "db_user": st.session_state.db_user,
          "db_password": st.session_state.db_password,
          "db_name": selected_db,
      })  # type: ignore
      st.code(schema_text or "No tables in this database.", language="sql")

  st.divider()
  if st.button("🗑️ Clear Session Conversation", use_container_width=True):
    st.session_state.messages = []
    st.rerun()

# ==========================================
# MAIN WORKSPACE: HEADER & CONVERSATION FEED
# ==========================================
header_col, status_col = st.columns([3, 1.4])
with header_col:
  st.title("🗄️ MySQL Multi-Agent Studio")
  st.caption(
      "Read-only Text-to-SQL powered by Input Guard → Router → Optimizer → SQL Writer → Output Guard → Executer"
  )

with status_col:
  st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)
  if st.session_state.selected_db:
    st.markdown(
        f"<div class='status-pill'>● Active DB: {st.session_state.selected_db} "
        f"({st.session_state.db_host})</div>",
        unsafe_allow_html=True,
    )
  else:
    st.warning("Not connected — configure MySQL in the sidebar")

st.divider()


def _render_assistant_message(msg: dict, msg_idx: int):
  """Renders a single past or current assistant turn cleanly."""
  st.caption(f"Database: `{msg['db_name']}`")

  m1, m2, m3 = st.columns(3)
  m1.metric("Word Count", msg["word_count"])
  m2.metric(
      "Optimizer",
      "Used (>300w)" if msg["word_count"] > 300 else "Skipped (<=300w)",
  )
  m3.metric("Security", "✅ Safe" if msg["is_safe"] else "🛑 Blocked")

  if msg.get("word_count", 0) > 300 and msg.get("is_safe"):
    with st.expander("✨ Optimized Specification"):
      st.write(msg["optimized_prompt"])

  if msg.get("error_message"):
    st.error(msg["error_message"])
    return

  st.markdown("**Generated MySQL Query**")
  st.code(msg["sql_query"], language="sql")

  rows = msg.get("query_result", [])
  st.markdown(f"**Results ({len(rows)} rows)**")
  if rows:
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True)
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Download CSV",
        data=csv_bytes,
        file_name=f"{msg['db_name']}_query_{msg_idx}.csv",
        mime="text/csv",
        key=f"dl_csv_{msg_idx}",
    )
  else:
    st.info("Query executed successfully and returned 0 rows.")


# Render all past messages in this session
if not st.session_state.messages:
  st.info(
      "👈 Enter your MySQL credentials in the sidebar, select a database, and ask a question below."
  )

for idx, message in enumerate(st.session_state.messages):
  with st.chat_message(message["role"]):
    if message["role"] == "user":
      st.markdown(message["content"])
    else:
      _render_assistant_message(message, idx)

# ==========================================
# BOTTOM CHAT INPUT BAR
# ==========================================
prompt = st.chat_input(
    "Ask a question about your database (e.g., Show the top 5 accounts by balance)...",
    disabled=not bool(st.session_state.selected_db),
)

if prompt:
  # 1. Append & render user message immediately
  st.session_state.messages.append({"role": "user", "content": prompt})
  with st.chat_message("user"):
    st.markdown(prompt)

  # 2. Run the 6-node LangGraph pipeline
  with st.chat_message("assistant"):
    with st.spinner(
        f"Querying `{st.session_state.selected_db}` through 6 agents..."
    ):
      result_state = run_nl2sql_pipeline(
          prompt=prompt,
          db_user=st.session_state.db_user,
          db_password=st.session_state.db_password,
          db_name=st.session_state.selected_db,
          db_host=st.session_state.db_host,
          db_port=int(st.session_state.db_port),
      )

    assistant_record = {
        "role": "assistant",
        "db_name": st.session_state.selected_db,
        "word_count": result_state["word_count"],
        "is_safe": result_state["is_safe"],
        "optimized_prompt": result_state["optimized_prompt"],
        "sql_query": result_state["sql_query"],
        "query_result": result_state["query_result"],
        "error_message": result_state["error_message"],
    }
    st.session_state.messages.append(assistant_record)
    _render_assistant_message(
        assistant_record, len(st.session_state.messages) - 1
    )