# Agentic Travel Planning Assistant (LangChain + MCP + Gemini)

Implementation of the **Building an Agentic Travel Planning Assistant** lab, including all 5 mandatory MCP tool servers, Google Gemini integration via Google AI Studio, and the Section 9 exercises.

## Project structure

- `config.py` — Shared environment loading, model choices, and MCP server specs (`auto`, `http`, `stdio`).
- `mcp_servers/` — Five independent MCP tool servers:
  - `travel_search_mcp.py` (`travel-search-mcp`, port `3331`): `search_destination`, `list_supported_destinations`
  - `finance_mcp.py` (`finance-mcp`, port `3332`): `estimate_budget`
  - `weather_mcp.py` (`weather-mcp`, port `3333`): `get_weather_forecast` (live Open-Meteo with seasonal fallback)
  - `currency_mcp.py` (`currency-mcp`, port `3334`): `convert_currency` (live ECB Frankfurter with reference fallback)
  - `calculator_mcp.py` (`calculator-mcp`, port `3335`): `calculate`, `sum_expenses` (AST-safe arithmetic)
- `run_servers.py` — Convenience launcher for all 5 HTTP MCP servers.
- `travel_agent.py` — LangChain Coordinator Agent (`create_agent` + `MCPAdapter` + `ChatGoogleGenerativeAI`), structured Critic Agent, and automatic budget re-planning loop.
- `app.py` — Streamlit chat UI displaying tool-call steps, critic verdicts, budget controls, and audit logs.
- `tests/` — Unit, MCP protocol, and `AppTest` UI tests.
- `requirements.txt` — Tested Python dependencies.

## 1. Set up the environment

Use Python **3.11 or newer**. The lab handout lists Python 3.10+, but the current tested Streamlit and LangChain dependency versions require Python 3.11+.

From PowerShell in this project folder, create the environment once, then install the dependencies:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If `.venv` already exists, skip its creation and run the two install commands. If the `py` launcher is unavailable, use `python -m venv .venv` (ensure `python` is Python 3.11+).

## 2. Add your Google AI Studio API key

1. Get a key from [Google AI Studio](https://aistudio.google.com/).
2. In the project root, create `.env` from the example only if you do not already have one, then open it:

   ```powershell
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   notepad .env
   ```

3. In `.env`, replace the placeholder on this line with your key:

   ```env
   GOOGLE_API_KEY=your-google-ai-studio-api-key
   ```

The app reads `.env` from the project root. `.env` is ignored by Git; keep the key private and do not commit or share it. Restart the app after changing the key. An already-set `GOOGLE_API_KEY` environment variable also works.

Gemini requests are limited to two total attempts (the initial attempt plus one retry). If Gemini continues returning HTTP 503, the app displays a temporary-unavailability message; it does not switch models automatically.

## 3. Run the app

In PowerShell from the project root:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`). The default `auto` MCP mode launches the five servers over `stdio`; no separate server terminal is needed.

To run the MCP servers persistently over HTTP instead, use two terminals:

```powershell
# Terminal 1: start the MCP servers on ports 3331-3335
.\.venv\Scripts\python.exe run_servers.py
```

```powershell
# Terminal 2: start the Streamlit app; Auto detects all five HTTP servers
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Stop the HTTP servers with Ctrl+C in Terminal 1.

## 4. Run automated tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
