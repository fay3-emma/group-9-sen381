# Lassa Fever State Dashboard (SEN 381)

Interactive Plotly Dash dashboard built from `lassa_state_cleaned_2020_2026.csv`
(weekly confirmed cases and deaths by state, Nigeria; years present: 2020, 2025, 2026).

## Run locally
    python -m venv .venv
    .venv\Scripts\activate        (Mac/Linux: source .venv/bin/activate)
    pip install -r requirements.txt
    python app.py                 # open http://127.0.0.1:8050

## Deploy on Render
Build command: `pip install -r requirements.txt`  |  Start command: `gunicorn app:server`
