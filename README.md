# Keyword Researcher

This repo contains a small multi-agent keyword research tool plus a Dash UI for interacting with it. The agent is built with Google's ADK and is designed to return keyword ideas, market segments, and practical recommendations in a format that is easy to scan.

If you are just trying to get it running, the short version is:

1. Set up Google Cloud auth and the project config
2. Deploy the agent with `python deploy.py`
3. Run the Dash UI with `python candidate_ui/app.py`

## What's in here

```text
keyword_researcher/
├── keyword_researcher/          # ADK package with the root agent and specialist agents
│   ├── agent.py
│   ├── prompt.py
│   ├── .env.example
│   └── .env
├── candidate_ui/                # Dash app
│   ├── app.py
│   └── README.md
├── deploy.py                    # Vertex AI Agent Engine deploy script
├── requirements.txt
├── AGENT_API.md
└── README.md
```

## How the agent is structured

- `keyword_researcher_agent` is the main entry point.
- `keyword_analyst_agent` finds keyword ideas.
- `market_agent` suggests market segments, audiences, or regions.
- `recommendation_agent` turns the research into next steps.

The root agent chooses which specialist to use, then combines the results into one response.

## Deployment setup used for this repo

This is the flow used to prepare deployment for this project:

1. Install the Google Cloud CLI if `gcloud` is not already installed.
2. Log into Google Cloud:

```bash
gcloud auth login
gcloud auth application-default login
gcloud config set project project-fe3d7f63-cf9d-4e66-ae5
```

3. Enable the APIs the deploy depends on:

```bash
gcloud services enable cloudresourcemanager.googleapis.com aiplatform.googleapis.com --project project-fe3d7f63-cf9d-4e66-ae5
```

4. Create `keyword_researcher/.env` from `keyword_researcher/.env.example`.
5. Fill in the project settings.
6. Create a virtual environment and install dependencies.
7. Run the deploy script.

## Environment file

Create:

```bash
cp keyword_researcher/.env.example keyword_researcher/.env
```

Then set values like:

```bash
GOOGLE_GENAI_USE_VERTEXAI=1
GOOGLE_CLOUD_PROJECT=project-fe3d7f63-cf9d-4e66-ae5
GOOGLE_CLOUD_LOCATION=us-central1
MODEL=gemini-2.5-flash
STAGING_BUCKET=gs://keyword-staging
```

In this setup, the project used was:

```bash
GOOGLE_CLOUD_PROJECT=project-fe3d7f63-cf9d-4e66-ae5
GOOGLE_CLOUD_LOCATION=us-central1
STAGING_BUCKET=gs://keyword-staging
```
## How to run the agent locally

If you want to test the agent logic before deploying:

### In the browser

```bash
cd /Users/bhuvankhanna/Documents/keyword_researcher
source .venv/bin/activate
adk web
```

### In the terminal

```bash
cd /Users/bhuvankhanna/Documents/keyword_researcher
source .venv/bin/activate
adk run keyword_researcher
```

## How to deploy

From the repo root:

```bash
cd /Users/bhuvankhanna/Documents/keyword_researcher
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python deploy.py
```

If deployment succeeds, `deploy.py` prints the Agent Engine resource name. Keep that output because you will need it when wiring the UI.

If deployment fails early with a permissions or API error, the first things to check are:

- Google Cloud auth is complete
- Application Default Credentials are configured
- `cloudresourcemanager.googleapis.com` is enabled
- `aiplatform.googleapis.com` is enabled
- the staging bucket exists



Useful test prompts:

- `Find keywords for running shoes`
- `Which markets should we target for B2B SaaS?`
- `What should I do next for a skincare campaign?`

## How to run the Dash UI

Once you have a real endpoint to call, start the UI like this:

```bash
cd /Users/bhuvankhanna/Documents/keyword_researcher
source .venv/bin/activate
python candidate_ui/app.py
```

Then open [http://localhost:8050](http://localhost:8050).

The UI reads these environment variables from `keyword_researcher/.env` or a repo-root `.env`:

```bash
API_BASE_URL=https://your-agent-endpoint
API_BEARER_TOKEN=your-token-if-needed
API_SESSION_PATH=/sessions
API_MESSAGE_PATH=/sessions/{session_id}/messages
API_TIMEOUT_SECONDS=90
```

If `API_BASE_URL` is not set yet, the UI will still load, but sending messages will fail until it points at a real agent endpoint.

## Helpful files

- `deploy.py`: deploy logic for Vertex AI Agent Engine
- `keyword_researcher/agent.py`: root and specialist agents
- `candidate_ui/app.py`: Dash interface
- `AGENT_API.md`: API contract notes
- `candidate_ui/README.md`: UI-specific notes
