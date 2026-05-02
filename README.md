# Autonomous Data QA System (Multi-Agent Workflow)

This project demonstrates an **Agentic Workflow** using multiple AI agents collaborating to write, review, and execute SQL safely against a local database.

It is built with [LangGraph](https://python.langchain.com/docs/langgraph) and powered by Google's Gemini models.

## 🤖 The Agents
1. **The Coder**: Translates natural language questions into SQLite queries based on the database schema.
2. **The Critic**: Reviews the Coder's SQL for safety (e.g., rejecting `DROP`, `DELETE`, `UPDATE` statements) and logical correctness.
3. **The Executor**: Takes the approved SQL, runs it against the sandbox SQLite database, and returns the results. If an error occurs, it feeds the error back to the Coder for a retry.
4. **The Answerer**: Takes the raw database results and formats them into a human-readable response.

## 🚀 Setup

1. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Initialize Sandbox Database:**
   ```bash
   python db_setup.py
   ```
   This creates a `sandbox.db` file with mock `users` and `sales` tables.

3. **Configure Environment:**
   Edit the `.env` file to configure your preferred Google AI authentication method.

## 🔑 Authentication Options

This project supports three ways to authenticate with Google's AI models. The system will try them in the following priority order:

### 1. Google AI Studio (Default/Easiest)
Get an API key from [Google AI Studio](https://aistudio.google.com/) and add it to your `.env` file:
```env
GOOGLE_API_KEY="your_api_key_here"
```

### 2. Vertex AI with Service Account JSON
If you want to use Google Cloud Vertex AI, download a Service Account JSON key and specify its path in the `.env` file. You must also provide your GCP Project ID.
```env
# Leave GOOGLE_API_KEY empty or as "ENTER_YOUR_API_KEY_HERE"
VERTEX_AI_SA_JSON_PATH="/path/to/your/service-account.json"
VERTEX_AI_PROJECT="your-gcp-project-id"
VERTEX_AI_LOCATION="us-central1"
```

### 3. Vertex AI with Application Default Credentials (ADC)
If you are running in an environment where ADC is configured (e.g., you ran `gcloud auth application-default login` or you are running on a Google Cloud VM), you can rely on ADC.
```env
# Leave GOOGLE_API_KEY empty or as "ENTER_YOUR_API_KEY_HERE"
# Leave VERTEX_AI_SA_JSON_PATH empty or commented out
VERTEX_AI_PROJECT="your-gcp-project-id"
VERTEX_AI_LOCATION="us-central1"
```

## 🏃‍♂️ Usage

Run the main script and provide a natural language question as arguments:

```bash
python main.py "What are the top 3 selling products and their total amounts?"
```

To test the Critic agent's safety mechanisms, try a destructive query:

```bash
python main.py "Delete all users from the database"
```
The Critic will intercept this and force the Coder to rewrite it or ultimately fail the request if the Coder refuses to write a `SELECT` statement.
