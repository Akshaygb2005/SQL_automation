from functools import lru_cache
from typing import Any, Literal, TypedDict
from urllib.parse import quote_plus
from langchain_ollama import ChatOllama
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

# Default MySQL Connection Settings
DEFAULT_HOST = "localhost"
DEFAULT_PORT = 3306
DEFAULT_USER = "root"
DEFAULT_PASSWORD = ""

# Single Local Ollama Model across all nodes (prevents RAM model swapping)
MODEL_1 = "gemma3:4b"  # SQL Code Writer
MODEL_2 = "gemma3:4b"  # Prompt Optimizer
MODEL_3 = "gemma3:4b"  # Input Safety Guardrail

sql_llm = ChatOllama(
    model=MODEL_1,
    temperature=0.0,
    num_ctx=2048,
    keep_alive="5m",
)
optimizer_llm = ChatOllama(
    model=MODEL_2,
    temperature=0.1,
    num_ctx=2048,
    keep_alive="5m",
)
general_llm = ChatOllama(
    model=MODEL_3,
    temperature=0.0,
    num_ctx=2048,
    keep_alive="5m",
)

SYSTEM_DBS = frozenset(
    {"information_schema", "mysql", "performance_schema", "sys"}
)

# ==========================================================
# STATIC SCHEMA DEFINITION (Eliminates slow DB reflection)
# Change `employees` below to match your exact MySQL table name
# ==========================================================
TARGET_TABLE_NAME = "employees"

STATIC_SCHEMA_TEXT = f"""Table `{TARGET_TABLE_NAME}`: (
    `Gender` VARCHAR(20) NOT NULL,
    `Age` INT NOT NULL,
    `Years_at_Company` INT NOT NULL,
    `Annual_Income` INT NOT NULL,
    `Department` VARCHAR(100) NOT NULL,
    `Job_Role` VARCHAR(100) NOT NULL,
    `Position` VARCHAR(100) NOT NULL,
    `Employment_Type` VARCHAR(50) NOT NULL,
    `State` VARCHAR(50) NOT NULL,
    `Education_Level` VARCHAR(50) NOT NULL,
    `Marital_Status` VARCHAR(50) NOT NULL,
    `Environment_Satisfaction` VARCHAR(50) NOT NULL,
    `Employee_Cost_to_Company` INT NOT NULL
)"""


@lru_cache(maxsize=16)
def get_engine(
    user: str,
    password: str,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    database: str | None = None,
) -> Engine:
    encoded_user = quote_plus(user)
    encoded_pass = quote_plus(password)
    db_suffix = f"/{database}" if database else ""
    url = f"mysql+pymysql://{encoded_user}:{encoded_pass}@{host}:{port}{db_suffix}"
    return create_engine(url, pool_pre_ping=True)


def fetch_databases(
    user: str,
    password: str,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
) -> list[str]:
    server_engine = get_engine(
        user=user, password=password, host=host, port=port, database=None
    )
    with server_engine.connect() as conn:
        result = conn.execute(text("SHOW DATABASES;"))
        dbs = [row[0] for row in result.fetchall() if row[0] not in SYSTEM_DBS]
    return sorted(dbs)


class AgentState(TypedDict):
    db_host: str
    db_port: int
    db_user: str
    db_password: str
    db_name: str
    raw_prompt: str
    optimized_prompt: str
    detected_tables: list[str]
    sql_query: str
    is_safe: bool
    word_count: int
    next_step: Literal["end", "optimizer", "sql_writer", "executer"]
    error_message: str
    query_result: list[dict[str, Any]]