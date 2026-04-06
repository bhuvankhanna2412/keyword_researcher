# Candidate UI

This folder now contains a working **Dash (Plotly)** app for the Keyword Researcher exercise.

## What it does

- Sends user questions to the deployed Keyword Researcher endpoint
- Creates or reuses a session ID when the API supports a dedicated session endpoint
- Keeps a short conversation history in the browser
- Splits agent replies into **Overview**, **Keywords**, **Markets**, and **Recommendations** cards when headings are present
- Shows loading and request errors clearly

## Configuration

The app reads environment variables from either:

- `../keyword_researcher/.env`
- `../.env`

Supported variables:

- `API_BASE_URL`: base URL for your deployed Agent Engine endpoint
- `API_BEARER_TOKEN`: optional bearer token for authenticated requests
- `API_SESSION_PATH`: defaults to `/sessions`
- `API_MESSAGE_PATH`: defaults to `/sessions/{session_id}/messages`
- `API_TIMEOUT_SECONDS`: defaults to `90`

If your API shape differs, you can still override the base URL directly in the UI at runtime.

## Run

From the project root:

```bash
pip install -r requirements.txt
python candidate_ui/app.py
```

Then open [http://localhost:8050](http://localhost:8050).
