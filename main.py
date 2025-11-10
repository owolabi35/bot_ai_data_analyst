#Step1: Extract Schema
from sqlalchemy import create_engine, inspect
import json
import re
import sqlite3

db_url = "sqlite:///amazon.db"

def extract_schema(db_url):
    engine = create_engine(db_url)
    inspector = inspect(engine)
    schema = {}

    for table_name in inspector.get_table_names():
        columns = inspector.get_columns(table_name)
        schema[table_name] = [col['name'] for col in columns]
    return json.dumps(schema)

#Step2: Text to SQL (DeepSeek with Ollama)
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import OllamaLLM


def text_to_sql(schema, prompt):
    SYSTEM_PROMPT = """
    You are an expert SQL generator. Given a database schema and a user prompt, generate a valid SQL query that answers the prompt. 
    Only use the tables and columns provided in the schema. ALWAYS ensure the SQL syntax is correct and avoid using any unsupported features. 
    Output only the SQL as your response will be directly used to query data from the database. No preamble please. Do not use <think> tags.
    """

    prompt_template = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("user", "Schema:\n{schema}\n\nQuestion: {user_prompt}\n\nSQL Query:")
    ])

    model = OllamaLLM(model="deepseek-r1:1.5b", temperature=0) #Use any other model if you want

    chain = prompt_template | model

    raw_response = chain.invoke({"schema": schema, "user_prompt": prompt})
    cleaned_response = re.sub(r"<think>.*?</think>", "", raw_response, flags=re.DOTALL)
    return cleaned_response.strip()


def sanitize_sql(sql: str) -> str:
    """Basic sanitization and fixes for LLM-generated SQL.

    - Strips markdown/code fences and surrounding text.
    - Removes malformed ORDER BY clauses like "ORDER BY DESC" (no column).
    - Returns the sanitized SQL string.
    """
    if not sql:
        return sql

    s = sql.strip()

    # Remove markdown code fences ```...```
    s = re.sub(r"^```(sql)?\\n|\\n```$", "", s, flags=re.IGNORECASE)

    # If LLM returns a labeled response like "SQL Query:" or similar, strip lines before the first SELECT/WITH/UPDATE/DELETE
    m = re.search(r"\b(SELECT|WITH|UPDATE|DELETE|INSERT)\b", s, flags=re.IGNORECASE)
    if m:
        s = s[m.start():].strip()

    # Remove ORDER BY clauses that have no column and only ASC/DESC (e.g., "ORDER BY DESC")
    s = re.sub(r"ORDER\s+BY\s+(ASC|DESC)\b", "", s, flags=re.IGNORECASE)

    # Collapse multiple whitespace
    s = re.sub(r"\s+", " ", s).strip()

    return s


def get_data_from_database(prompt):
    schema = extract_schema(db_url)
    sql_query = text_to_sql(schema, prompt)
    sql_query_sanitized = sanitize_sql(sql_query)
    conn = sqlite3.connect("amazon.db")
    cursor = conn.cursor()
    try:
        res = cursor.execute(sql_query_sanitized)
        results = res.fetchall()
    except sqlite3.OperationalError as e:
        # Return a helpful error message including the (sanitized) SQL attempted so the frontend can show it
        conn.close()
        return f"SQL execution error: {e}. Attempted SQL: {sql_query_sanitized!r}"
    conn.close()
    return results