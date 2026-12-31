# Azure AI Incident Detection Demo

A small starter project demonstrating:
- FastAPI application with OpenTelemetry traces
- Azure Application Insights export
- Simple threshold-based anomaly detection
- Optional Azure OpenAI root-cause summary
- Automatic incident creation as a GitHub Issue

## Requirements
- Python 3.10+
- Azure Application Insights resource (for telemetry)
- Azure OpenAI deployment (optional, for AI summaries)
- GitHub repository and token (for creating incident issues)

## Run locally (Windows PowerShell)
1. Open this folder in VS Code.
2. Create a virtual environment:
   `py -m venv .venv`
3. Activate it:
   `.venv\\Scripts\\Activate.ps1`
4. Install packages:
   `pip install -r requirements.txt`
5. Copy `.env.example` to `.env` and fill in your values.
6. Set environment variables in the terminal (PowerShell example):
   `Get-Content .env | Where-Object { $_ -match '^[A-Z0-9_]+=.+$' } | ForEach-Object { $name,$value=$_.Split('=',2); Set-Item -Path Env:$name -Value $value }`
7. Start the API:
   `uvicorn app:app --reload`
8. Open `http://127.0.0.1:8000/docs`.
9. Call `/simulate-error` three times within one minute to trigger the demo.

## Important
- This is a learning/demo starter, not production incident management.
- The anomaly detector is a simple threshold rule, not a trained ML model.
- GitHub Issues are used as the incident destination so you can demonstrate the workflow without a paid ITSM tool.
- Azure services and Azure OpenAI may cost money. Check your subscription and pricing before enabling them.
- Never upload `.env`, API keys, connection strings, or tokens to GitHub.
- For a production architecture, Azure Monitor alert rules and an Azure Logic App or Function should trigger the incident workflow rather than relying on this app's in-process counter.
