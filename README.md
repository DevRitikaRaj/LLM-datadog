# 🤖 LLM Observability Application

A full-stack LLM application with comprehensive Datadog observability, security monitoring, and cost tracking.

## 🎯 Features

- **Chat Interface**: Modern, responsive chat UI with real-time metrics
- **Gemini Integration**: Google Gemini API for LLM capabilities  
- **Full Observability**: APM traces, custom metrics, structured logs
- **Security Monitoring**: PII detection, prompt injection prevention
- **Cost Tracking**: Token usage and budget management
- **Datadog Integration**: Dashboard, monitors, and alerting

## 📁 Project Structure

```
e:\HACKATHON\
├── backend/
│   ├── main.py              # FastAPI application
│   ├── config.py            # Configuration management
│   ├── llm/
│   │   └── gemini_client.py # Gemini API wrapper
│   ├── monitoring/
│   │   ├── telemetry.py     # Logging & metrics
│   │   ├── security.py      # PII/injection detection
│   │   └── cost_tracker.py  # Token tracking
│   └── api/
│       └── routes.py        # REST endpoints
├── frontend/
│   ├── index.html           # Chat interface
│   ├── styles.css           # Styling
│   └── app.js               # Frontend logic
├── datadog/
│   ├── dashboard.json       # Dashboard config
│   └── monitors.json        # Detection rules
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

## 🚀 Quick Start

### Prerequisites

1. **Python 3.9+** installed
2. **Docker Desktop** (for containerized deployment)
3. **Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey)
4. **Datadog Account** with API/APP keys

### Setup

1. **Clone and configure environment:**
   ```bash
   cd e:\HACKATHON
   copy .env.example .env
   # Edit .env with your API keys
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run locally:**
   ```bash
   cd backend
   python main.py
   ```

4. **Or run with Docker:**
   ```bash
   docker-compose up --build
   ```

5. **Access the app:**
   Open http://localhost:8000

## 🔑 Environment Variables

| Variable | Description |
|----------|-------------|
| `GEMINI_API_KEY` | Google Gemini API key |
| `DD_API_KEY` | Datadog API key |
| `DD_APP_KEY` | Datadog APP key |
| `DD_SITE` | Datadog site (datadoghq.com) |
| `DAILY_TOKEN_LIMIT` | Daily token budget limit |

## 📊 Datadog Setup

### Import Dashboard

1. Go to Datadog → Dashboards → New Dashboard
2. Click settings (gear icon) → Import dashboard JSON
3. Paste contents of `datadog/dashboard.json`

### Create Monitors

1. Go to Datadog → Monitors → New Monitor
2. Create monitors based on `datadog/monitors.json`

### Key Metrics

| Metric | Description |
|--------|-------------|
| `llm.latency` | LLM response time (ms) |
| `llm.tokens.input` | Input tokens per request |
| `llm.tokens.output` | Output tokens per request |
| `llm.requests.success` | Successful LLM calls |
| `llm.requests.error` | Failed LLM calls |
| `cost.daily.total` | Daily cost ($) |
| `security.detections` | Security events |

## 🔒 Security Features

- **PII Detection**: Identifies emails, phones, SSNs, credit cards
- **Prompt Injection Detection**: Blocks malicious prompts
- **Toxicity Scoring**: Flags potentially harmful content
- **Response Scanning**: Checks outputs for data leakage

## 🚨 Detection Rules

| Rule | Trigger Condition |
|------|-------------------|
| High Error Rate | Error rate > 5% for 5 min |
| High Latency | P95 latency > 10 seconds |
| Budget Warning | Usage > 80% of daily limit |
| Injection Attempt | Any injection detected |
| PII in Response | Any PII leaked |

## 📝 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/chat` | POST | Chat with LLM |
| `/api/usage` | GET | Usage statistics |
| `/api/metrics` | GET | Metrics summary |

## 🛠️ Development

```bash
# Run tests
pytest backend/tests/ -v

# Format code
black backend/

# Type check
mypy backend/
```

## 📄 License

MIT License - See LICENSE file
