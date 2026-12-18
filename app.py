import os
import pandas as pd
import plotly.express as px
from dash import Dash, html, dcc, Input, Output

HERE = os.path.dirname(os.path.abspath(__file__))
df = pd.read_csv(os.path.join(HERE, "lassa_state_cleaned_2020_2026.csv"))
df = df[["year", "week", "state", "confirmed_cases", "deaths"]]

YEARS = sorted(df["year"].unique().tolist())
# Counts in each report are running totals, so the latest week per state and year is used (never a sum over weeks).
LATEST = df.sort_values("week").groupby(["year", "state"], as_index=False).tail(1)
STATES = sorted(df["state"].unique().tolist())
MAIN, ACCENT = "#1f4e79", "#c0392b"

app = Dash(__name__, title="Lassa Fever Dashboard")
server = app.server  # gunicorn app:server


def style(fig, ytitle=None, xtitle=None):
    fig.update_layout(template="plotly_white", margin=dict(l=40, r=20, t=50, b=40),
                      legend_title_text="", font=dict(size=13))
    if ytitle:
        fig.update_yaxes(title=ytitle)
    if xtitle:
        fig.update_xaxes(title=xtitle)
    return fig


def kpi(label, value, color=MAIN):
    return html.Div([html.Div(value, style={"fontSize": "32px", "fontWeight": "700", "color": color}),
                     html.Div(label, style={"fontSize": "13px", "color": "#555"})],
                    style={"flex": "1", "minWidth": "160px", "background": "white", "padding": "14px",
                           "borderRadius": "8px", "boxShadow": "0 1px 3px rgba(0,0,0,.15)", "textAlign": "center"})


def card(question, finding_id, graph_id):
    return html.Div([
        html.H3(question, style={"margin": "0 0 8px", "color": MAIN}),
        html.Div(id=finding_id, style={"background": "#eaf1f8", "padding": "10px", "borderRadius": "6px",
                                       "marginBottom": "8px", "fontSize": "15px"}),
        dcc.Graph(id=graph_id)],
        style={"background": "white", "padding": "16px", "borderRadius": "8px", "marginBottom": "16px",
               "boxShadow": "0 1px 3px rgba(0,0,0,.15)"})


app.layout = html.Div([
    html.H1("Lassa Fever in Nigeria: State-Level Dashboard", style={"color": MAIN, "marginBottom": "2px"}),
    html.Div("Confirmed cases and deaths by state from NCDC situation reports (cleaned).",
             style={"color": "#555", "marginBottom": "12px"}),
    html.Div("Data note: counts are running totals, so each state is shown at its latest reported week. Only 2020 "
             "(weeks 1-5) covers all 14 states. The 2025 and 2026 extracts hold one state per report (Bauchi in 2025; "
             "Ondo, Taraba and Bauchi in 2026), so they are not national totals.",
             style={"background": "#fff4e5", "padding": "10px", "borderRadius": "6px", "marginBottom": "12px"}),
    html.Div([
        html.Div([html.B("Year"), dcc.Dropdown(YEARS, 2020, clearable=False, id="year")],
                 style={"flex": "1", "minWidth": "200px"}),
        html.Div([html.B("State"), dcc.Dropdown(STATES, STATES, multi=True, id="states")],
                 style={"flex": "3", "minWidth": "300px"}),
    ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap", "marginBottom": "12px"}),
    html.Div(id="kpis", style={"display": "flex", "gap": "12px", "flexWrap": "wrap", "marginBottom": "16px"}),
    card("Q1. Which states carry the most confirmed cases?", "f1", "g1"),
    card("Q2. How fast do reported cases grow across the weeks?", "f2", "g2"),
    card("Q3. How do deaths compare with confirmed cases in each state?", "f3", "g3"),
], style={"maxWidth": "1100px", "margin": "auto", "padding": "16px", "background": "#f4f6f8",
          "fontFamily": "Arial, sans-serif"})


def latest_for(year, states):
    return LATEST[(LATEST["year"] == year) & LATEST["state"].isin(states or [])]


@app.callback(Output("kpis", "children"), Input("year", "value"), Input("states", "value"))
def update_kpis(year, states):
    sel = latest_for(year, states)
    if sel.empty:
        return [kpi("No data for this selection", "-")]
    wk = int(sel["week"].max())
    top = sel.loc[sel["confirmed_cases"].idxmax()]
    return [kpi(f"Confirmed cases (latest, week {wk})", f"{int(sel['confirmed_cases'].sum()):,}"),
            kpi("Deaths (latest)", f"{int(sel['deaths'].sum()):,}", ACCENT),
            kpi("States with cases", str(int((sel["confirmed_cases"] > 0).sum()))),
            kpi("Highest-burden state", top["state"])]


@app.callback(Output("g1", "figure"), Output("f1", "children"), Input("year", "value"), Input("states", "value"))
def update_q1(year, states):
    t = latest_for(year, states).sort_values("confirmed_cases")
    if t.empty or t["confirmed_cases"].sum() == 0:
        return px.bar(title="No data for this selection"), "No cases in this selection."
    top = t.iloc[-1]
    total = t["confirmed_cases"].sum()
    top2 = t.tail(2)["confirmed_cases"].sum() / total * 100
    fig = px.bar(t, x="confirmed_cases", y="state", orientation="h",
                 title=f"Confirmed cases by state, latest report of {year}", color_discrete_sequence=[MAIN])
    return (style(fig, "State", "Confirmed cases"),
            f"{top['state']} leads with {int(top['confirmed_cases'])} confirmed cases ({top['confirmed_cases']/total*100:.0f}% "
            f"of {int(total)}); the top two states together hold {top2:.0f}%.")


@app.callback(Output("g2", "figure"), Output("f2", "children"), Input("year", "value"), Input("states", "value"))
def update_q2(year, states):
    sel = df[(df["year"] == year) & df["state"].isin(states or [])]
    if sel.empty:
        return px.line(title="No data for this selection"), "No data for this selection."
    t = sel.groupby("week", as_index=False)["confirmed_cases"].sum()
    first, last = t.iloc[0], t.iloc[-1]
    fig = px.line(t, x="week", y="confirmed_cases", markers=True,
                  title=f"Reported confirmed cases by week, {year} (selected states)",
                  color_discrete_sequence=[MAIN])
    fig.update_xaxes(dtick=1 if len(t) < 12 else None)
    if len(t) > 1 and first["confirmed_cases"] > 0:
        txt = (f"Reported cases moved from {int(first['confirmed_cases'])} in week {int(first['week'])} to "
               f"{int(last['confirmed_cases'])} in week {int(last['week'])} "
               f"({last['confirmed_cases']/first['confirmed_cases']:.1f} times). Weeks missing from the reports are not plotted.")
    else:
        txt = f"Only one week of data is available for this selection (week {int(first['week'])})."
    return style(fig, "Confirmed cases (running total)", "Epidemiological week"), txt


@app.callback(Output("g3", "figure"), Output("f3", "children"), Input("year", "value"), Input("states", "value"))
def update_q3(year, states):
    t = latest_for(year, states)
    t = t[(t["confirmed_cases"] > 0) | (t["deaths"] > 0)].sort_values("confirmed_cases", ascending=False)
    if t.empty:
        return px.bar(title="No cases or deaths in this selection"), "No cases or deaths in this selection."
    long = t.melt(id_vars="state", value_vars=["confirmed_cases", "deaths"], var_name="measure", value_name="count")
    long["measure"] = long["measure"].map({"confirmed_cases": "Confirmed cases", "deaths": "Deaths"})
    fig = px.bar(long, x="state", y="count", color="measure", barmode="group",
                 title=f"Confirmed cases and deaths by state, latest report of {year}",
                 color_discrete_map={"Confirmed cases": MAIN, "Deaths": ACCENT})
    big = t[t["confirmed_cases"] >= 10]
    if big.empty:
        txt = "No state in this selection has 10 or more confirmed cases, so ratios would be unreliable."
    else:
        r = (big["deaths"] / big["confirmed_cases"])
        b = big.loc[r.idxmax()]
        txt = (f"Among states with 10+ cases, {b['state']} has the highest deaths-to-cases ratio "
               f"({int(b['deaths'])} deaths, {int(b['confirmed_cases'])} cases, {r.max()*100:.0f}%).")
    if (t["deaths"] > t["confirmed_cases"]).any():
        txt += " Deaths exceed confirmed cases in some rows, which suggests suspected deaths are included."
    return style(fig, "Count", "State"), txt


if __name__ == "__main__":
    app.run(debug=False, port=8050)
