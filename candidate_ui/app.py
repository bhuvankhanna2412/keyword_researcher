from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import requests
from dash import ALL, Dash, Input, Output, State, ctx, dcc, html, no_update
from dash.exceptions import PreventUpdate
from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / "keyword_researcher" / ".env")
load_dotenv(ROOT_DIR / ".env")


APP_TITLE = "Keyword Researcher Console"
DEFAULT_BASE_URL = os.getenv("API_BASE_URL", "").strip()
DEFAULT_AUTH_TOKEN = os.getenv("API_BEARER_TOKEN", "").strip()
DEFAULT_SESSION_PATH = os.getenv("API_SESSION_PATH", "/sessions").strip() or "/sessions"
DEFAULT_MESSAGE_PATH = (
    os.getenv("API_MESSAGE_PATH", "/sessions/{session_id}/messages").strip()
    or "/sessions/{session_id}/messages"
)
DEFAULT_TIMEOUT_SECONDS = int(os.getenv("API_TIMEOUT_SECONDS", "90"))
MAX_HISTORY_TURNS = 6
PROMPT_SUGGESTIONS = [
    "Find keywords for running shoes",
    "Which markets should we target for B2B SaaS?",
    "Give me next-step recommendations for a skincare search campaign",
]

SECTION_ALIASES = {
    "keyword": "Keywords",
    "keywords": "Keywords",
    "market": "Markets",
    "markets": "Markets",
    "segment": "Markets",
    "segments": "Markets",
    "audience": "Markets",
    "audiences": "Markets",
    "recommendation": "Recommendations",
    "recommendations": "Recommendations",
    "next steps": "Recommendations",
    "actions": "Recommendations",
}

SECTION_ORDER = ["Overview", "Keywords", "Markets", "Recommendations"]


def normalize_heading(raw_heading: str) -> str:
    heading = raw_heading.strip().lower().strip(":")
    heading = re.sub(r"\s+", " ", heading)
    return SECTION_ALIASES.get(heading, raw_heading.strip().title())


def extract_json_value(payload: Any, keys: tuple[str, ...]) -> str | None:
    if isinstance(payload, dict):
        for key in keys:
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        for value in payload.values():
            nested = extract_json_value(value, keys)
            if nested:
                return nested
    elif isinstance(payload, list):
        for item in payload:
            nested = extract_json_value(item, keys)
            if nested:
                return nested
    return None


def extract_response_text(payload: Any) -> str:
    if isinstance(payload, str) and payload.strip():
        return payload.strip()
    text = extract_json_value(
        payload,
        (
            "response",
            "content",
            "text",
            "message",
            "output_text",
            "reply",
            "result",
        ),
    )
    if text:
        return text
    return "The endpoint returned a response, but no readable text field was found."


def extract_session_id(payload: Any) -> str | None:
    explicit_session_id = extract_json_value(payload, ("session_id", "sessionId", "id"))
    if explicit_session_id:
        return explicit_session_id

    resource_name = extract_json_value(payload, ("name",))
    if resource_name and "/sessions/" in resource_name:
        return resource_name.rsplit("/", maxsplit=1)[-1]
    return None


def parse_response_payload(response: requests.Response) -> Any:
    if not response.content:
        return {}
    try:
        return response.json()
    except ValueError:
        return response.text


def clean_line(line: str) -> str:
    return re.sub(r"^\s*[-*]\s*", "", line).strip()


def parse_sections(response_text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"Overview": []}
    current_section = "Overview"

    for raw_line in response_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        heading_match = re.match(
            r"^(?:[#>*\s-]*)?(keywords?|markets?|segments?|audiences?|recommendations?|next steps?|actions?)\s*:?\s*$",
            line,
            re.IGNORECASE,
        )
        if heading_match:
            current_section = normalize_heading(heading_match.group(1))
            sections.setdefault(current_section, [])
            continue

        bullet_match = re.match(r"^\s*(?:[-*]|\d+\.)\s+(.*)$", line)
        if bullet_match:
            sections.setdefault(current_section, []).append(bullet_match.group(1).strip())
            continue

        sections.setdefault(current_section, []).append(clean_line(line))

    return {name: values for name, values in sections.items() if values}


def format_url(base_url: str, path_template: str, session_id: str | None = None) -> str:
    trimmed_base = base_url.rstrip("/")
    path = path_template
    if "{session_id}" in path and session_id:
        path = path.format(session_id=session_id)
    elif "{session_id}" in path:
        path = path.replace("/{session_id}", "").replace("{session_id}", "")
    if path.startswith("http://") or path.startswith("https://"):
        return path
    return f"{trimmed_base}/{path.lstrip('/')}"


def build_headers(auth_token: str | None) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    token = (auth_token or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def create_session(
    base_url: str,
    auth_token: str,
    timeout_seconds: int,
) -> str | None:
    session_url = format_url(base_url, DEFAULT_SESSION_PATH)
    response = requests.post(
        session_url,
        json={},
        headers=build_headers(auth_token),
        timeout=timeout_seconds,
    )
    if response.status_code in (404, 405):
        return None

    response.raise_for_status()
    payload = parse_response_payload(response)
    return extract_session_id(payload)


def send_message(
    base_url: str,
    auth_token: str,
    session_id: str | None,
    message: str,
    timeout_seconds: int,
) -> tuple[str, str | None]:
    active_session_id = session_id or create_session(base_url, auth_token, timeout_seconds)
    message_url = format_url(base_url, DEFAULT_MESSAGE_PATH, active_session_id)
    payload = {"message": message}
    if active_session_id:
        payload["session_id"] = active_session_id

    response = requests.post(
        message_url,
        json=payload,
        headers=build_headers(auth_token),
        timeout=timeout_seconds,
    )
    response.raise_for_status()

    parsed = parse_response_payload(response)
    updated_session_id = extract_session_id(parsed) or active_session_id
    return extract_response_text(parsed), updated_session_id


def render_section(title: str, values: list[str]) -> html.Div:
    if title == "Overview":
        children = [html.P(value, className="section-copy") for value in values]
    else:
        children = [html.Li(value, className="section-item") for value in values]
        children = [html.Ul(children, className="section-list")]

    return html.Div(
        className="section-card",
        children=[
            html.Div(title, className="section-title"),
            html.Div(children, className="section-body"),
        ],
    )


def render_response_content(response_text: str) -> html.Div:
    sections = parse_sections(response_text)
    ordered_titles = [title for title in SECTION_ORDER if title in sections]
    ordered_titles.extend(title for title in sections if title not in ordered_titles)

    cards = [render_section(title, sections[title]) for title in ordered_titles]
    cards.append(
        html.Details(
            className="raw-response",
            children=[
                html.Summary("Raw response"),
                html.Pre(response_text, className="raw-response-copy"),
            ],
        )
    )
    return html.Div(cards, className="response-grid")


def render_conversation(history: list[dict[str, Any]]) -> list[html.Div]:
    if not history:
        return [
            html.Div(
                className="empty-state",
                children=[
                    html.Div("Ask for keywords, markets, or recommendations.", className="empty-title"),
                    html.Div(
                        "The app will keep a short session history and break the agent reply into sections when headings are present.",
                        className="empty-copy",
                    ),
                ],
            )
        ]

    conversation: list[html.Div] = []
    for turn in history:
        conversation.append(
            html.Div(
                className="message user-message",
                children=[
                    html.Div("You", className="message-label"),
                    html.Div(turn["user"], className="message-copy"),
                ],
            )
        )
        conversation.append(
            html.Div(
                className="message agent-message",
                children=[
                    html.Div("Keyword Researcher", className="message-label"),
                    render_response_content(turn["response"]),
                ],
            )
        )
    return conversation


app = Dash(__name__)
app.title = APP_TITLE
app.index_string = f"""<!DOCTYPE html>
<html>
    <head>
        {{%metas%}}
        <title>{{%title%}}</title>
        {{%favicon%}}
        {{%css%}}
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&family=IBM+Plex+Mono:wght@400;500&display=swap');

            :root {{
                --bg: #f5efe3;
                --paper: rgba(255, 252, 246, 0.86);
                --paper-strong: #fffaf1;
                --ink: #192218;
                --muted: #5c6655;
                --line: rgba(25, 34, 24, 0.14);
                --accent: #147a55;
                --accent-soft: rgba(20, 122, 85, 0.12);
                --spot: #d6e4bf;
                --alert: #8d3c31;
            }}

            * {{
                box-sizing: border-box;
            }}

            body {{
                margin: 0;
                min-height: 100vh;
                background:
                    radial-gradient(circle at top left, rgba(214, 228, 191, 0.8), transparent 34%),
                    radial-gradient(circle at top right, rgba(20, 122, 85, 0.18), transparent 24%),
                    linear-gradient(180deg, #f7f0e5 0%, #efe7d7 100%);
                color: var(--ink);
                font-family: 'Space Grotesk', sans-serif;
            }}

            .shell {{
                max-width: 1280px;
                margin: 0 auto;
                padding: 32px 20px 40px;
            }}

            .hero {{
                display: grid;
                gap: 16px;
                padding: 28px;
                border: 1px solid var(--line);
                border-radius: 28px;
                background: linear-gradient(135deg, rgba(255, 250, 241, 0.92), rgba(255, 255, 255, 0.72));
                backdrop-filter: blur(10px);
                box-shadow: 0 18px 60px rgba(74, 66, 48, 0.12);
            }}

            .eyebrow {{
                display: inline-flex;
                width: fit-content;
                padding: 6px 12px;
                border-radius: 999px;
                background: var(--accent-soft);
                color: var(--accent);
                font-size: 13px;
                font-weight: 700;
                letter-spacing: 0.04em;
                text-transform: uppercase;
            }}

            .hero h1 {{
                margin: 0;
                font-size: clamp(2.2rem, 4vw, 4rem);
                line-height: 0.95;
                letter-spacing: -0.04em;
            }}

            .hero-copy {{
                max-width: 760px;
                color: var(--muted);
                font-size: 1.02rem;
                line-height: 1.6;
            }}

            .prompt-row {{
                display: flex;
                flex-wrap: wrap;
                gap: 10px;
            }}

            .prompt-chip {{
                border: 1px solid rgba(25, 34, 24, 0.12);
                background: rgba(255, 255, 255, 0.72);
                color: var(--ink);
                border-radius: 999px;
                padding: 10px 14px;
                font-family: inherit;
                font-size: 0.95rem;
                cursor: pointer;
            }}

            .prompt-chip:hover {{
                border-color: var(--accent);
                color: var(--accent);
            }}

            .dashboard {{
                display: grid;
                grid-template-columns: 320px minmax(0, 1fr);
                gap: 18px;
                margin-top: 20px;
            }}

            .panel {{
                border: 1px solid var(--line);
                border-radius: 24px;
                background: var(--paper);
                backdrop-filter: blur(12px);
                box-shadow: 0 16px 40px rgba(64, 52, 33, 0.08);
            }}

            .control-panel {{
                padding: 22px;
                display: grid;
                gap: 14px;
                align-content: start;
            }}

            .panel-title {{
                margin: 0;
                font-size: 1.1rem;
            }}

            .panel-copy {{
                color: var(--muted);
                font-size: 0.94rem;
                line-height: 1.5;
            }}

            .field {{
                display: grid;
                gap: 8px;
            }}

            .field label {{
                font-size: 0.82rem;
                font-weight: 700;
                letter-spacing: 0.04em;
                text-transform: uppercase;
            }}

            .field input, .field textarea {{
                width: 100%;
                padding: 14px 16px;
                border-radius: 16px;
                border: 1px solid rgba(25, 34, 24, 0.14);
                background: rgba(255, 255, 255, 0.88);
                color: var(--ink);
                font: inherit;
            }}

            .field textarea {{
                min-height: 148px;
                resize: vertical;
            }}

            .actions {{
                display: flex;
                gap: 10px;
            }}

            .button {{
                flex: 1;
                padding: 13px 16px;
                border-radius: 16px;
                border: 1px solid transparent;
                font-family: inherit;
                font-weight: 700;
                cursor: pointer;
            }}

            .button-primary {{
                background: var(--ink);
                color: white;
            }}

            .button-secondary {{
                background: transparent;
                border-color: rgba(25, 34, 24, 0.14);
                color: var(--ink);
            }}

            .meta {{
                display: grid;
                gap: 10px;
                padding: 14px;
                border-radius: 18px;
                background: rgba(214, 228, 191, 0.34);
            }}

            .meta-label {{
                color: var(--muted);
                font-size: 0.78rem;
                text-transform: uppercase;
                letter-spacing: 0.08em;
            }}

            .meta-value {{
                font-family: 'IBM Plex Mono', monospace;
                font-size: 0.88rem;
                overflow-wrap: anywhere;
            }}

            .status {{
                min-height: 24px;
                color: var(--muted);
                font-size: 0.92rem;
            }}

            .status.error {{
                color: var(--alert);
            }}

            .conversation {{
                display: grid;
                gap: 14px;
                padding: 22px;
                min-height: 640px;
            }}

            .message {{
                display: grid;
                gap: 10px;
                padding: 16px;
                border-radius: 20px;
                border: 1px solid rgba(25, 34, 24, 0.1);
            }}

            .user-message {{
                background: rgba(25, 34, 24, 0.06);
            }}

            .agent-message {{
                background: var(--paper-strong);
            }}

            .message-label {{
                font-size: 0.78rem;
                font-weight: 700;
                letter-spacing: 0.08em;
                text-transform: uppercase;
                color: var(--muted);
            }}

            .message-copy {{
                font-size: 1rem;
                line-height: 1.55;
            }}

            .response-grid {{
                display: grid;
                gap: 12px;
            }}

            .section-card {{
                border: 1px solid rgba(25, 34, 24, 0.1);
                border-radius: 18px;
                background: white;
                overflow: hidden;
            }}

            .section-title {{
                padding: 12px 14px;
                background: linear-gradient(90deg, rgba(214, 228, 191, 0.54), rgba(255, 255, 255, 0.12));
                font-size: 0.9rem;
                font-weight: 700;
                letter-spacing: 0.04em;
                text-transform: uppercase;
            }}

            .section-body {{
                padding: 14px;
            }}

            .section-copy {{
                margin: 0 0 10px;
                line-height: 1.6;
            }}

            .section-copy:last-child {{
                margin-bottom: 0;
            }}

            .section-list {{
                margin: 0;
                padding-left: 18px;
                display: grid;
                gap: 8px;
            }}

            .section-item {{
                line-height: 1.5;
            }}

            .raw-response {{
                border-radius: 16px;
                background: rgba(25, 34, 24, 0.04);
                padding: 0 14px 14px;
            }}

            .raw-response summary {{
                cursor: pointer;
                padding: 14px 0 10px;
                font-weight: 700;
            }}

            .raw-response-copy {{
                margin: 0;
                white-space: pre-wrap;
                font-family: 'IBM Plex Mono', monospace;
                font-size: 0.88rem;
                line-height: 1.5;
            }}

            .empty-state {{
                display: grid;
                gap: 10px;
                place-items: start;
                padding: 20px;
                border-radius: 20px;
                background: rgba(255, 255, 255, 0.66);
                border: 1px dashed rgba(25, 34, 24, 0.16);
            }}

            .empty-title {{
                font-weight: 700;
                font-size: 1.05rem;
            }}

            .empty-copy {{
                color: var(--muted);
                line-height: 1.55;
            }}

            @media (max-width: 980px) {{
                .dashboard {{
                    grid-template-columns: 1fr;
                }}

                .conversation {{
                    min-height: auto;
                }}
            }}
        </style>
    </head>
    <body>
        {{%app_entry%}}
        <footer>
            {{%config%}}
            {{%scripts%}}
            {{%renderer%}}
        </footer>
    </body>
</html>"""

app.layout = html.Div(
    className="shell",
    children=[
        dcc.Store(id="session-store", data=None),
        dcc.Store(id="history-store", data=[]),
        html.Section(
            className="hero",
            children=[
                html.Div("Vertex AI Agent Engine", className="eyebrow"),
                html.H1("Keyword research with a usable operator view."),
                html.Div(
                    "Ask the deployed agent for keyword ideas, market segments, or campaign recommendations. "
                    "Replies are shown as structured cards so a media buyer can scan and act quickly.",
                    className="hero-copy",
                ),
                html.Div(
                    className="prompt-row",
                    children=[
                        html.Button(
                            prompt,
                            id={"type": "prompt-chip", "index": prompt},
                            className="prompt-chip",
                            n_clicks=0,
                        )
                        for prompt in PROMPT_SUGGESTIONS
                    ],
                ),
            ],
        ),
        html.Div(
            className="dashboard",
            children=[
                html.Aside(
                    className="panel control-panel",
                    children=[
                        html.H2("Console", className="panel-title"),
                        html.Div(
                            "Point the UI at your deployed Agent Engine endpoint. The current configuration is editable here, so you do not need to hardcode the URL during testing.",
                            className="panel-copy",
                        ),
                        html.Div(
                            className="field",
                            children=[
                                html.Label("API Base URL", htmlFor="base-url-input"),
                                dcc.Input(
                                    id="base-url-input",
                                    type="text",
                                    value=DEFAULT_BASE_URL,
                                    placeholder="https://your-agent-endpoint",
                                ),
                            ],
                        ),
                        html.Div(
                            className="field",
                            children=[
                                html.Label("Bearer Token (Optional)", htmlFor="token-input"),
                                dcc.Input(
                                    id="token-input",
                                    type="password",
                                    value=DEFAULT_AUTH_TOKEN,
                                    placeholder="Vertex auth token",
                                ),
                            ],
                        ),
                        html.Div(
                            className="field",
                            children=[
                                html.Label("Your Question", htmlFor="message-input"),
                                dcc.Textarea(
                                    id="message-input",
                                    placeholder="Example: Find high-intent keywords for project management software.",
                                ),
                            ],
                        ),
                        html.Div(
                            className="actions",
                            children=[
                                html.Button("Send", id="send-button", className="button button-primary", n_clicks=0),
                                html.Button(
                                    "Reset",
                                    id="reset-button",
                                    className="button button-secondary",
                                    n_clicks=0,
                                ),
                            ],
                        ),
                        html.Div(id="status-banner", className="status"),
                        html.Div(
                            className="meta",
                            children=[
                                html.Div("Session", className="meta-label"),
                                html.Div("Not started", id="session-display", className="meta-value"),
                                html.Div("Message path", className="meta-label"),
                                html.Div(DEFAULT_MESSAGE_PATH, className="meta-value"),
                            ],
                        ),
                    ],
                ),
                html.Section(
                    className="panel",
                    children=[
                        dcc.Loading(
                            type="circle",
                            color="#147a55",
                            children=html.Div(
                                id="conversation-panel",
                                className="conversation",
                                children=render_conversation([]),
                            ),
                        )
                    ],
                ),
            ],
        ),
    ],
)


@app.callback(
    Output("message-input", "value"),
    Input({"type": "prompt-chip", "index": ALL}, "n_clicks"),
    State("message-input", "value"),
    prevent_initial_call=True,
)
def fill_prompt(_clicks: list[int], current_value: str | None) -> str:
    triggered = ctx.triggered_id
    if not triggered or not isinstance(triggered, dict):
        raise PreventUpdate
    return triggered["index"] if not current_value else f"{current_value.strip()}\n{triggered['index']}"


@app.callback(
    Output("history-store", "data"),
    Output("session-store", "data"),
    Output("conversation-panel", "children"),
    Output("session-display", "children"),
    Output("message-input", "value"),
    Output("status-banner", "children"),
    Output("status-banner", "className"),
    Input("send-button", "n_clicks"),
    Input("reset-button", "n_clicks"),
    State("base-url-input", "value"),
    State("token-input", "value"),
    State("message-input", "value"),
    State("history-store", "data"),
    State("session-store", "data"),
    prevent_initial_call=True,
)
def handle_conversation(
    _send_clicks: int,
    _reset_clicks: int,
    base_url: str | None,
    auth_token: str | None,
    message: str | None,
    history: list[dict[str, Any]] | None,
    session_id: str | None,
) -> tuple[Any, ...]:
    triggered = ctx.triggered_id
    existing_history = history or []

    if triggered == "reset-button":
        return (
            [],
            None,
            render_conversation([]),
            "Not started",
            "",
            "Conversation cleared. The next question will start a fresh session.",
            "status",
        )

    if triggered != "send-button":
        raise PreventUpdate

    if not base_url or not base_url.strip():
        return (
            no_update,
            no_update,
            no_update,
            no_update,
            no_update,
            "Set the API base URL before sending a message.",
            "status error",
        )

    if not message or not message.strip():
        return (
            no_update,
            no_update,
            no_update,
            no_update,
            no_update,
            "Enter a question before sending.",
            "status error",
        )

    try:
        response_text, updated_session_id = send_message(
            base_url=base_url.strip(),
            auth_token=auth_token or "",
            session_id=session_id,
            message=message.strip(),
            timeout_seconds=DEFAULT_TIMEOUT_SECONDS,
        )
    except requests.HTTPError as exc:
        detail = exc.response.text.strip() if exc.response is not None and exc.response.text else str(exc)
        return no_update, no_update, no_update, no_update, no_update, f"Request failed: {detail}", "status error"
    except requests.RequestException as exc:
        return no_update, no_update, no_update, no_update, no_update, f"Network error: {exc}", "status error"
    except ValueError as exc:
        return no_update, no_update, no_update, no_update, no_update, f"Response parsing error: {exc}", "status error"

    updated_history = existing_history + [{"user": message.strip(), "response": response_text}]
    updated_history = updated_history[-MAX_HISTORY_TURNS:]
    status = "Reply received."
    if updated_session_id:
        status = f"Reply received for session {updated_session_id}."

    return (
        updated_history,
        updated_session_id,
        render_conversation(updated_history),
        updated_session_id or "Not started",
        "",
        status,
        "status",
    )


if __name__ == "__main__":
    app.run(debug=True)
