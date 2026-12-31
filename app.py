import os
import time
from datetime import datetime, timezone

import requests
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter
from openai import AzureOpenAI

APP_NAME = "azure-ai-incident-demo"
CONNECTION_STRING = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "")
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "")
AZURE_OPENAI_KEY = os.getenv("AZURE_OPENAI_KEY", "")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")  # format: owner/repository

app = FastAPI(title="Azure AI Incident Detection Demo")

# Send OpenTelemetry traces to Application Insights when a connection string is set.
provider = TracerProvider(resource=Resource.create({"service.name": APP_NAME}))
if CONNECTION_STRING:
    exporter = AzureMonitorTraceExporter(connection_string=CONNECTION_STRING)
    provider.add_span_processor(BatchSpanProcessor(exporter))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(APP_NAME)

# Simple demo anomaly rule. In production, use a tuned baseline/alert rule.
ERROR_WINDOW_SECONDS = 60
ERROR_THRESHOLD = 3
recent_errors = []


def summarize_root_cause(error_message: str) -> str:
    """Use Azure OpenAI when configured; otherwise return a transparent fallback."""
    if AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_KEY and AZURE_OPENAI_DEPLOYMENT:
        client = AzureOpenAI(
            azure_endpoint=AZURE_OPENAI_ENDPOINT,
            api_key=AZURE_OPENAI_KEY,
            api_version="2024-10-21",
        )
        response = client.chat.completions.create(
            model=AZURE_OPENAI_DEPLOYMENT,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an application incident assistant. Based only on the "
                        "provided error, give a cautious likely cause and 2 checks. "
                        "Do not claim certainty."
                    ),
                },
                {"role": "user", "content": f"Application error: {error_message}"},
            ],
            temperature=0.2,
        )
        return response.choices[0].message.content or "No summary returned."

    return (
        "AI summary unavailable because Azure OpenAI settings are missing. "
        f"Observed error: {error_message}. Check application logs and dependencies."
    )


def open_github_incident(title: str, body: str):
    """Create a GitHub Issue as the demo incident record."""
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return {"created": False, "reason": "Set GITHUB_TOKEN and GITHUB_REPO to enable incidents."}

    url = f"https://api.github.com/repos/{GITHUB_REPO}/issues"
    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        json={"title": title, "body": body, "labels": ["automated-incident"]},
        timeout=20,
    )
    response.raise_for_status()
    data = response.json()
    return {"created": True, "url": data.get("html_url")}


@app.get("/")
def home():
    return {
        "project": APP_NAME,
        "status": "running",
        "try": ["/health", "/simulate-error"],
    }


@app.get("/health")
def health():
    with tracer.start_as_current_span("health-check"):
        return {"status": "healthy", "time": datetime.now(timezone.utc).isoformat()}


@app.get("/simulate-error")
def simulate_error():
    """Call this endpoint repeatedly to trigger the demo anomaly threshold."""
    now = time.time()
    recent_errors.append(now)
    recent_errors[:] = [stamp for stamp in recent_errors if now - stamp <= ERROR_WINDOW_SECONDS]

    with tracer.start_as_current_span("simulated-application-error") as span:
        span.set_attribute("demo.error", True)
        span.set_attribute("demo.errors_in_window", len(recent_errors))

    result = {
        "detected": False,
        "errors_in_last_minute": len(recent_errors),
        "threshold": ERROR_THRESHOLD,
        "message": "Demo error recorded. Call this endpoint until threshold is reached.",
    }

    if len(recent_errors) >= ERROR_THRESHOLD:
        error_text = f"{len(recent_errors)} simulated application errors in {ERROR_WINDOW_SECONDS} seconds."
        summary = summarize_root_cause(error_text)
        incident = open_github_incident(
            title="[Automated] Application error anomaly detected",
            body=(
                "## Detection\n"
                f"- Time (UTC): {datetime.now(timezone.utc).isoformat()}\n"
                f"- Signal: {error_text}\n\n"
                "## AI root-cause summary\n"
                f"{summary}\n\n"
                "This issue was created by the Azure AI Incident Detection demo."
            ),
        )
        result.update({"detected": True, "root_cause_summary": summary, "incident": incident})
        recent_errors.clear()

    return result
