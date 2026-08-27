# Pulse – AI Business Operations Agent

> **Developed by Samyak Moraskar** – AI/ML Engineer & Full Stack Developer (Gen AI)

## Overview

Pulse is an AI-powered business operations agent that monitors synthetic business data, detects anomalies, investigates root causes using an LLM, simulates counterfactual actions, and learns from outcomes. It follows the **Detect → Investigate → Simulate → Decide → Act → Verify → Learn** workflow.

## Features

- 📊 **Real-time Dashboard** – Revenue at Risk, Active Incidents, Recovered Revenue, Agent Success Rate
- 🔍 **AI Investigation** – LLM-powered root cause analysis with deterministic fallback
- 🧠 **AI Intelligence Summary & Decision Explanation** – Deep dive into why actions are chosen, expected vs actual recovery, confidence bars, and historical match stats
- 🔀 **Counterfactual Action Simulator** – Compare actions (retry, discount, do nothing) with estimated outcomes
- 🎯 **Outcome Learning Loop** – Tracks predicted vs actual results, generates statistical insights
- 🌓 **Dark / Light Theme** – Full sleek dark mode and polished light mode with instant toggle & persistence
- 🎮 **Demo Mode** – 3 pre-built scenarios: Payment Failure Spike, Checkout Abandonment, Overdue Invoices
- 🔐 **Human-in-the-loop** – High-risk actions require approval; all financial actions are simulated

## Tech Stack

- **Backend**: Python Django 4.2 + Django REST Framework
- **Database**: SQLite (dev)
- **Frontend**: HTML/CSS/Vanilla JavaScript
- **AI**: OpenAI GPT-4 (with deterministic fallback when no API key)

## Setup

### 1. Clone & Install

```bash
cd pulse
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY (optional – fallback mode works without it)
```

### 3. Initialize Database

```bash
python manage.py migrate
python manage.py seed_data
```

### 4. Run the Server

```bash
python manage.py runserver
```

Open http://127.0.0.1:8000 in your browser.

## Demo Mode

Navigate to the **Demo** tab and click any scenario to experience the full workflow:

1. **Payment Failure Spike** – 40% payment failure rate, agent investigates, retries payments
2. **Checkout Abandonment** – High cart abandonment, agent recommends discount campaign
3. **Overdue Invoices** – $85K in overdue B2B invoices, agent sends escalation reminders

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/dashboard/` | Dashboard summary metrics |
| GET | `/api/incidents/` | List all incidents |
| GET | `/api/incidents/{id}/` | Incident detail |
| POST | `/api/incidents/{id}/investigate/` | Trigger AI investigation |
| GET | `/api/incidents/{id}/simulate/` | Run counterfactual simulation |
| POST | `/api/incidents/{id}/approve-action/` | Approve/reject an action |
| POST | `/api/incidents/{id}/execute-action/` | Execute approved action |
| POST | `/api/incidents/{id}/verify/` | Verify outcome |
| GET | `/api/learning/` | Learning insights & statistics |
| POST | `/api/demo/run-scenario/` | Trigger a demo scenario |

## Environment Variables

See `.env.example` for all available configuration options.

## Running Tests

```bash
python manage.py test core
```

## Architecture

```
Detect (AnomalyDetector)
  ↓
Investigate (LLMService → AgentOrchestrator)
  ↓
Simulate (Simulator → CounterfactualEngine)
  ↓
Decide (DecisionEngine → risk assessment)
  ↓
Act (ActionExecutor → bounded safe actions)
  ↓
Verify (VerificationEngine → outcome measurement)
  ↓
Learn (LearningEngine → statistical insights)
```
