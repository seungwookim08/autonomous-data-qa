import os
import sqlite3
from typing import Annotated, TypedDict, List
from dotenv import load_dotenv

from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langgraph.graph import StateGraph, START, END

# Load environment variables
load_dotenv()

def get_llm():
    """
    Fallback logic for LLM initialization:
    1. Google AI Studio (GOOGLE_API_KEY)
    2. Vertex AI via Service Account JSON (VERTEX_AI_SA_JSON_PATH)
    3. Vertex AI via Application Default Credentials (ADC)
    """
    model_name = "gemini-3.1-flash-lite-preview"
    
    # Priority 1: Google AI Studio
    google_api_key = os.getenv("GOOGLE_API_KEY")
    if google_api_key and google_api_key != "ENTER_YOUR_API_KEY_HERE":
        print("[System] Using Google AI Studio (GOOGLE_API_KEY)")
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=model_name, temperature=0)

    # Priority 2: Vertex AI with Service Account JSON
    sa_json_path = os.getenv("VERTEX_AI_SA_JSON_PATH")
    project = os.getenv("VERTEX_AI_PROJECT")
    location = os.getenv("VERTEX_AI_LOCATION", "global")

    if sa_json_path and os.path.exists(sa_json_path):
        print(f"[System] Using Vertex AI with Service Account: {sa_json_path}")
        from langchain_google_vertexai import ChatVertexAI
        from google.oauth2 import service_account
        
        credentials = service_account.Credentials.from_service_account_file(sa_json_path)
        return ChatVertexAI(
            model_name=model_name, 
            temperature=0,
            project=project,
            location=location,
            credentials=credentials
        )

    # Priority 3: Vertex AI with ADC
    print("[System] Using Vertex AI with Application Default Credentials (ADC)")
    from langchain_google_vertexai import ChatVertexAI
    return ChatVertexAI(
        model_name=model_name, 
        temperature=0,
        project=project,
        location=location
    )

# Initialize the Gemini LLM
llm = get_llm()

# Define the State for our Agentic Workflow
class AgentState(TypedDict):
    question: str
    messages: Annotated[list[BaseMessage], "add"]
    sql_query: str | None
    sql_result: str | None
    validation_error: str | None
    final_answer: str | None
    iterations: int

# ── Nodes (Agents) ──

def coder_node(state: AgentState):
    """The Coder Agent: Writes SQL based on the user's question and schema."""
    question = state["question"]
    validation_error = state.get("validation_error")
    sql_result = state.get("sql_result")
    iterations = state.get("iterations", 0)

    print(f"\n[Coder] Attempt {iterations + 1} to generate SQL...")

    schema_context = """
    Database Schema:
    - users(id INTEGER PRIMARY KEY, name TEXT, email TEXT, department TEXT, join_date DATE)
    - sales(id INTEGER PRIMARY KEY, user_id INTEGER, product_name TEXT, amount DECIMAL(10, 2), sale_date DATE)
    FOREIGN KEY: sales.user_id -> users.id
    """

    prompt = f"You are an expert SQL developer. Your task is to write a SQLite query to answer the following question.\n\nQuestion: {question}\n\n{schema_context}"

    if validation_error:
        prompt += f"\n\nYOUR PREVIOUS QUERY FAILED VALIDATION: {validation_error}\nPlease fix it."
    elif sql_result and "Error" in str(sql_result):
        prompt += f"\n\nYOUR PREVIOUS QUERY HAD AN EXECUTION ERROR: {sql_result}\nPlease fix it."

    prompt += "\n\nOutput ONLY the raw SQL query, no markdown formatting or explanations."

    response = llm.invoke([HumanMessage(content=prompt)])
    content = response.content
    if isinstance(content, list):
        content = content[0].get("text", "")
    sql_query = content.strip().replace("```sql", "").replace("```", "").strip()
    
    print(f"[Coder] Generated SQL: {sql_query}")
    
    return {
        "sql_query": sql_query, 
        "validation_error": None, 
        "sql_result": None,
        "iterations": iterations + 1
    }

def critic_node(state: AgentState):
    """The Critic Agent: Reviews SQL for safety and correctness."""
    sql_query = state["sql_query"]
    print(f"[Critic] Reviewing SQL: {sql_query}")

    # Simple rule-based safety check first
    upper_sql = sql_query.upper()
    dangerous_keywords = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER"]
    for kw in dangerous_keywords:
        if kw in upper_sql:
            error = f"SECURITY VIOLATION: Query contains forbidden keyword '{kw}'. Only SELECT queries are allowed."
            print(f"[Critic] ❌ Rejected: {error}")
            return {"validation_error": error}

    # Ask LLM Critic to review
    critic_prompt = f"""
    Review this SQLite query for safety and correctness.
    Query: {sql_query}
    Question it tries to answer: {state['question']}
    
    Rules:
    1. Only SELECT statements are allowed.
    2. Must be valid SQLite syntax.
    
    If it is safe and correct, reply with exactly "APPROVED".
    If it is unsafe or incorrect, reply with the reason it failed.
    """
    
    response = llm.invoke([HumanMessage(content=critic_prompt)])
    content = response.content
    if isinstance(content, list):
        content = content[0].get("text", "")
    review = content.strip()

    if review.upper() == "APPROVED":
        print("[Critic] ✅ Approved")
        return {"validation_error": None}
    else:
        print(f"[Critic] ❌ Rejected: {review}")
        return {"validation_error": review}

def executor_node(state: AgentState):
    """The Executor Agent: Runs the SQL query against the sandbox DB."""
    sql_query = state["sql_query"]
    print(f"[Executor] Executing SQL...")

    try:
        conn = sqlite3.connect("sandbox.db")
        cursor = conn.cursor()
        cursor.execute(sql_query)
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        rows = cursor.fetchall()
        conn.close()

        result_str = f"Columns: {columns}\nRows: {rows}"
        print(f"[Executor] ✅ Success. Retrieved {len(rows)} rows.")
        return {"sql_result": result_str}
    except Exception as e:
        error_msg = f"Execution Error: {str(e)}"
        print(f"[Executor] ❌ {error_msg}")
        return {"sql_result": error_msg}

def answer_node(state: AgentState):
    """The Final Node: Formats the DB result into a human-readable answer."""
    print("[Answer] Formatting final response...")
    prompt = f"""
    Question: {state['question']}
    SQL Query Used: {state['sql_query']}
    Database Result: {state['sql_result']}
    
    Provide a concise, human-readable answer to the question based ONLY on the database result.
    """
    
    response = llm.invoke([HumanMessage(content=prompt)])
    return {"final_answer": response.content}

# ── Routing Logic ──

def route_critic(state: AgentState):
    """Route from Critic to either Executor (if safe) or back to Coder (if unsafe)."""
    if state.get("validation_error"):
        if state.get("iterations", 0) >= 3:
            return "end" # Max retries
        return "coder"
    return "executor"

def route_executor(state: AgentState):
    """Route from Executor to either Answer (if success) or back to Coder (if SQL error)."""
    result = str(state.get("sql_result", ""))
    if "Error" in result:
        if state.get("iterations", 0) >= 3:
            return "end" # Max retries
        return "coder"
    return "answer"

# ── Build Graph ──

workflow = StateGraph(AgentState)

workflow.add_node("coder", coder_node)
workflow.add_node("critic", critic_node)
workflow.add_node("executor", executor_node)
workflow.add_node("answer", answer_node)

workflow.add_edge(START, "coder")
workflow.add_edge("coder", "critic")
workflow.add_conditional_edges("critic", route_critic, {"coder": "coder", "executor": "executor", "end": END})
workflow.add_conditional_edges("executor", route_executor, {"coder": "coder", "answer": "answer", "end": END})
workflow.add_edge("answer", END)

app = workflow.compile()

# ── Main Entry Point ──
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
    else:
        question = "Show me the top 3 selling products and their total sales amount."
        
    print(f"=== Autonomous Data QA ===")
    print(f"Question: {question}")
    
    # Check if DB exists
    if not os.path.exists("sandbox.db"):
        print("Sandbox DB not found. Run db_setup.py first!")
        sys.exit(1)

    initial_state = {
        "question": question,
        "messages": [],
        "sql_query": None,
        "sql_result": None,
        "validation_error": None,
        "final_answer": None,
        "iterations": 0
    }

    print("\n--- Starting Agentic Workflow ---\n")
    final_state = app.invoke(initial_state)
    
    print("\n--- Final Output ---")
    if final_state.get("final_answer"):
        print(final_state["final_answer"])
    else:
        print("Failed to get an answer. Reached max retries or encountered an unrecoverable error.")
        print(f"Last Error: {final_state.get('validation_error') or final_state.get('sql_result')}")
