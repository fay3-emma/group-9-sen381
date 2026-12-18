import os
import pandas as pd
import plotly.express as px
from dash import Dash, html, dcc, Input, Output

HERE = os.path.dirname(os.path.abspath(__file__))
df = pd.read_csv(os.path.join(HERE, "lassa_state_cleaned_2020_2026.csv"))
df = df[["year", "week", "state", "confirmed_cases", "deaths"]]

YEARS = sorted(df["year"].unique().tolist())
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
    html.Div("Weekly confirmed cases and deaths by state. Source: NCDC situation reports (cleaned).",
             style={"color": "#555", "marginBottom": "12px"}),
    html.Div("Data note: only 2020 (weeks 1-5), 2025 (weeks 21-40) and 2026 (weeks 4-41) are available, so years "
             "are not directly comparable. Deaths can exceed cases because they may include suspected cases.",
             style={"background": "#fff4e5", "padding": "10px", "borderRadius": "6px", "marginBottom": "12px"}),
    html.Div([
        html.Div([html.B("Year"), dcc.Dropdown(YEARS, YEARS, multi=True, id="years")],
                 style={"flex": "1", "minWidth": "220px"}),
        html.Div([html.B("State"), dcc.Dropdown(STATES, STATES, multi=True, id="states")],
                 style={"flex": "3", "minWidth": "300px"}),
    ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap", "marginBottom": "12px"}),
    html.Div(id="kpis", style={"display": "flex", "gap": "12px", "flexWrap": "wrap", "marginBottom": "16px"}),
    card("Q1. Which states carry the most confirmed cases?", "f1", "g1"),
    card("Q2. How do weekly cases change across the weeks of each year?", "f2", "g2"),
    card("Q3. In which states are deaths highest relative to confirmed cases?", "f3", "g3"),
], style={"maxWidth": "1100px", "margin": "auto", "padding": "16px", "background": "#f4f6f8",
          "fontFamily": "Arial, sans-serif"})


def pick(years, states):
    return df[df["year"].isin(years or []) & df["state"].isin(states or [])]


@app.callback(Output("kpis", "children"),
              Input("years", "value"), Input("states", "value"))
def update_kpis(years, states):
    sel = pick(years, states)
    if sel.empty:
        return [kpi("No data for this selection", "-")]
    by_state = sel.groupby("state")["confirmed_cases"].sum()
    cases, deaths = int(sel["confirmed_cases"].sum()), int(sel["deaths"].sum())
    return [kpi("Confirmed cases", f"{cases:,}"),
            kpi("Deaths", f"{deaths:,}", ACCENT),
            kpi("States with cases", str(int((by_state > 0).sum()))),
            kpi("Highest-burden state", by_state.idxmax())]


@app.callback(Output("g1", "figure"), Output("f1", "children"),
              Input("years", "value"), Input("states", "value"))
def update_q1(years, states):
    sel = pick(years, states)
    if sel.empty:
        return px.bar(title="No data for this selection"), "No data for this selection."
    t = sel.groupby("state", as_index=False)["confirmed_cases"].sum().sort_values("confirmed_cases")
    top = t.iloc[-1]
    share = top["confirmed_cases"] / t["confirmed_cases"].sum() * 100
    top3 = t.tail(3)["confirmed_cases"].sum() / t["confirmed_cases"].sum() * 100
    fig = px.bar(t, x="confirmed_cases", y="state", orientation="h",
                 title="Total confirmed cases by state", color_discrete_sequence=[MAIN])
    return (style(fig, "State", "Confirmed cases"),
            f"{top['state']} has the most confirmed cases ({int(top['confirmed_cases']):,}, {share:.0f}% of the total); "
            f"the top three states account for {top3:.0f}%.")


@app.callback(Output("g2", "figure"), Output("f2", "children"),
              Input("years", "value"), Input("states", "value"))
def update_q2(years, states):
    sel = pick(years, states)
    if sel.empty:
        return px.line(title="No data for this selection"), "No data for this selection."
    t = sel.groupby(["year", "week"], as_index=False)["confirmed_cases"].sum()
    t["year"] = t["year"].astype(str)
    peak = t.loc[t["confirmed_cases"].idxmax()]
    fig = px.line(t, x="week", y="confirmed_cases", color="year", markers=True,
                  title="Weekly confirmed cases (all selected states)")
    return (style(fig, "Confirmed cases", "Epidemiological week"),
            f"The highest weekly total is {int(peak['confirmed_cases'])} cases, in week {int(peak['week'])} of {peak['year']}.")


@app.callback(Output("g3", "figure"), Output("f3", "children"),
              Input("years", "value"), Input("states", "value"))
def update_q3(years, states):
    sel = pick(years, states)
    if sel.empty:
        return px.bar(title="No data for this selection"), "No data for this selection."
    t = sel.groupby("state", as_index=False)[["confirmed_cases", "deaths"]].sum()
    t = t[t["deaths"] > 0].sort_values("deaths", ascending=False)
    if t.empty:
        return px.bar(title="No deaths in this selection"), "No deaths recorded for this selection."
    long = t.melt(id_vars="state", var_name="measure", value_name="count")
    long["measure"] = long["measure"].map({"confirmed_cases": "Confirmed cases", "deaths": "Deaths"})
    top = t.iloc[0]
    fig = px.bar(long, x="state", y="count", color="measure", barmode="group",
                 title="Confirmed cases and deaths by state",
                 color_discrete_map={"Confirmed cases": MAIN, "Deaths": ACCENT})
    return (style(fig, "Count", "State"),
            f"{top['state']} recorded the most deaths ({int(top['deaths'])}) against {int(top['confirmed_cases'])} "
            f"confirmed cases. Deaths above cases suggest suspected deaths are included.")


if __name__ == "__main__":
    app.run(debug=False, port=8050)
