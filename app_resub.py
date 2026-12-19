# app.py
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

st.set_page_config(page_title="McCarthy Gapminder Dashboard", layout="wide")

# ---------- Colors ----------
# Red is reserved for the focus country. The continent colors avoid red hues
# and are spread across blue, gold, green, violet and light blue so they stay distinct.
FOCUS_RED = "#D7191C"
GLOBAL_GRAY = "#7F7F7F"
WORLD_INK = "#222222"
continent_colors = {
    "Asia": "#2F4B7C",       # navy blue
    "Europe": "#E6AB02",     # gold
    "Africa": "#B2DF8A",     # green
    "Americas": "#9B59B6",   # violet
    "Oceania": "#88CCEE",    # light blue
}
# Other countries are faded when a focus country is chosen, so its trail stands out.
OTHERS_OPACITY_FOCUS = 0.28
# With no focus country (world view) every bubble is the star, so they stay fairly solid.
OTHERS_OPACITY_WORLD = 0.75
FOCUS_OTHER_YEAR_OPACITY = 0.45   # the focus country's non-snapshot years
BAR_OPACITY = 0.55                # comparison bars are light
FOCUS_BAR_OPACITY = 0.9           # the focus country's bar is the only strong one

WORLD_LABEL = "World (all countries)"

# ---------- Compact styling ----------
st.markdown(
    """
    <style>
    .block-container {padding-top: 2.5rem; padding-bottom: 0.5rem;}
    div[data-testid="stVerticalBlock"] {gap: 0.4rem;}
    [data-testid="stMarkdownContainer"] h3 {padding: 12px 0 0 0 !important; margin: 0 !important;}
    .st-key-title_row {height: calc(2.1rem + 12px) !important; min-height: calc(2.1rem + 12px) !important; margin-bottom: 0.9rem;}
    .st-key-rank_row {margin-bottom: 1.1rem;}   /* space between the KPIs and the charts */

    /* Value KPIs: bold titles, and the FIRST one (life expectancy) is the headline number */
    [data-testid="stMetricValue"] {font-size: 1.3rem; font-weight: 700;}
    [data-testid="stMetricLabel"] p {font-size: 1.05rem;}
    .st-key-value_row [data-testid="stMetricLabel"],
    .st-key-value_row [data-testid="stMetricLabel"] * {font-weight: 700 !important; color: #000 !important;}
    .st-key-value_row [data-testid="stColumn"]:first-child [data-testid="stMetricValue"],
    .st-key-value_row [data-testid="column"]:first-child [data-testid="stMetricValue"] {
        font-size: 3rem; line-height: 1.1;
    }
    .st-key-value_row [data-testid="stColumn"]:first-child [data-testid="stMetricLabel"] p,
    .st-key-value_row [data-testid="column"]:first-child [data-testid="stMetricLabel"] p {
        font-size: 1.15rem;
    }

    /* Rank KPIs: smaller than the value KPIs */
    .st-key-rank_row [data-testid="stMetricValue"] {font-size: 1.05rem; font-weight: 400;}
    .st-key-rank_row [data-testid="stMetricLabel"] p {font-size: 1.05rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

# Chart sizes. The bars are small supporting charts; the bubble chart is the main one.
BAR_H = 180          # fixed: extra bars get thinner instead of the chart growing
BAR_GAP = 6          # vertical gap Streamlit puts between the two stacked bar charts (measured)
BUBBLE_H = 2 * BAR_H + BAR_GAP   # bubble chart spans both bar charts, so top and bottom edges line up
TOP_MARGIN = 62      # bubble chart: room for the title plus its subtitle
BAR_TOP_MARGIN = 38  # bar charts: title only, so the plot starts closer to it
BAR_BOTTOM_MARGIN = 20   # keeps the first bar chart's axis labels clear of the second chart's title

def chart_title(text, subtitle=None):
    """Same title treatment everywhere: left-aligned to the chart edge, same top, same font."""
    t = dict(text=text, font=dict(size=14),
             x=0, xref="container", xanchor="left",
             y=1, yref="container", yanchor="top",
             pad=dict(l=10, t=8))
    if subtitle:
        t["subtitle"] = dict(text=subtitle, font=dict(size=12, color="#555555"))
    return t

@st.cache_data
def load_data():
    df = pd.read_csv("gapminder_data.tsv", sep="\t")
    df["year"] = df["year"].astype(int)
    return df

df = load_data()

# ---------- Sidebar ----------
st.sidebar.header("Filters")

# The dashboard opens on the world as a whole; picking a country adds detail.
country_list = [WORLD_LABEL] + sorted(df["country"].unique())
focus_choice = st.sidebar.selectbox("Focus country", country_list, index=0)
is_world = focus_choice == WORLD_LABEL
focus = None if is_world else focus_choice
focus_continent = None if is_world else df.loc[df["country"] == focus, "continent"].iloc[0]

years = sorted(df["year"].unique())
snapshot_year = st.sidebar.selectbox("Snapshot year", years, index=len(years) - 1)

# The key includes the focus choice, so the default resets (to the focus country's
# continent, or to every continent in the world view) whenever the focus changes.
all_continents = list(df["continent"].unique())
continents = st.sidebar.multiselect(
    "Continent (bubble chart and bar charts)",
    options=all_continents,
    default=all_continents if is_world else [focus_continent],
    key=f"continents_{focus_choice}",
)

# ---------- Filtered data (bubble chart background) ----------
filtered = df[df["continent"].isin(continents)]

# ---------- Helpers ----------
year_df = df[df["year"] == snapshot_year]
continent_year_df = year_df if is_world else year_df[year_df["continent"] == focus_continent]

def country_value(country, year, column):
    s = df.loc[(df["country"] == country) & (df["year"] == year), column]
    return s.iloc[0] if not s.empty else None

def fmt(value, decimals=0, prefix=""):
    return "N/A" if value is None or pd.isna(value) else f"{prefix}{value:,.{decimals}f}"

def rank_text(column):
    """Rank of the focus country within its continent for the snapshot year (1 = highest)."""
    value = country_value(focus, snapshot_year, column)
    if value is None:
        return "N/A"
    rank = int((continent_year_df[column] > value).sum()) + 1
    return f"#{rank} of {len(continent_year_df)}"

def top_text(column, decimals=0, prefix=""):
    """World view: the country with the highest value for the snapshot year."""
    row = year_df.loc[year_df[column].idxmax()]
    return f"{row['country']} ({fmt(row[column], decimals, prefix)})"

# ---------- Title and KPIs ----------
kpi_color = WORLD_INK if is_world else FOCUS_RED
st.markdown(
    f"""
    <style>
    .st-key-value_row [data-testid="stMetricValue"],
    .st-key-value_row [data-testid="stMetricValue"] * {{color: {kpi_color} !important;}}
    </style>
    """,
    unsafe_allow_html=True,
)

with st.container(key="title_row"):
    if is_world:
        st.markdown(f"### The World's Gapminder Dashboard, {snapshot_year}")
    else:
        st.markdown(
            f"### <span style='color:{FOCUS_RED}'>{focus}'s</span> Gapminder Dashboard, {snapshot_year}",
            unsafe_allow_html=True
        )

# Row 1: numeric KPIs. Life expectancy is the headline (first, widest, largest).
with st.container(key="value_row"):
    n1, n2, n3 = st.columns([1.4, 1, 1])
    if is_world:
        n1.metric("Average Life Expectancy (years)", fmt(year_df["lifeExp"].mean(), 1))
        n2.metric("Average GDP per Capita", fmt(year_df["gdpPercap"].mean(), 0, "$"))
        n3.metric("World Population", fmt(year_df["pop"].sum()))
    else:
        n1.metric("Life Expectancy (years)",
                  fmt(country_value(focus, snapshot_year, "lifeExp"), 1))
        n2.metric("GDP per Capita",
                  fmt(country_value(focus, snapshot_year, "gdpPercap"), 0, "$"))
        n3.metric("Population",
                  fmt(country_value(focus, snapshot_year, "pop")))

# Row 2: context KPIs (smaller), directly beneath their numeric KPIs
with st.container(key="rank_row"):
    r1, r2, r3 = st.columns([1.4, 1, 1])
    if is_world:
        r1.metric("Highest Life Expectancy", top_text("lifeExp", 1))
        r2.metric("Highest GDP per Capita", top_text("gdpPercap", 0, "$"))
        r3.metric("Largest Population", top_text("pop"))
    else:
        r1.metric(f"Life Expectancy Rank in {focus_continent}", rank_text("lifeExp"))
        r2.metric(f"GDP per Capita Rank in {focus_continent}", rank_text("gdpPercap"))
        r3.metric(f"Population Rank in {focus_continent}", rank_text("pop"))

# ---------- Bubble chart ----------
data_year = filtered[filtered["year"] == snapshot_year]

# Fixed scale so bubble sizes don't change when filters change
sizeref = 2.0 * df["pop"].max() / (100 ** 2)

others_opacity = OTHERS_OPACITY_WORLD if is_world else OTHERS_OPACITY_FOCUS

fig = go.Figure()

for continent, color in continent_colors.items():
    cdf = data_year[data_year["continent"] == continent]
    fig.add_trace(go.Scatter(
        x=cdf["gdpPercap"],
        y=cdf["lifeExp"],
        mode="markers",
        name=continent,
        legendgroup=continent,   # legend entry comes from the equal-size proxy below
        showlegend=False,
        marker=dict(size=cdf["pop"], sizemode="area", sizeref=sizeref,
                    sizemin=4, color=color, opacity=others_opacity,
                    line=dict(width=0.5, color="white")),
        customdata=cdf[["country", "pop"]],
        hovertemplate=("<b>%{customdata[0]}</b><br>"
                       "GDP per capita: $%{x:,.0f}<br>"
                       "Life expectancy: %{y:.1f}<br>"
                       "Population: %{customdata[1]:,.0f}<extra></extra>"),
    ))

LEGEND_SYMBOL = 12

if not is_world:
    focus_df = df[df["country"] == focus].sort_values("year")
    # Focus country: full opacity for the snapshot year, partly faded otherwise
    focus_opacity = [1.0 if y == snapshot_year else FOCUS_OTHER_YEAR_OPACITY for y in focus_df["year"]]

    fig.add_trace(go.Scatter(
        x=focus_df["gdpPercap"],
        y=focus_df["lifeExp"],
        mode="lines+markers",
        name=focus,
        legendgroup="focus",
        showlegend=False,   # the legend entry comes from the solid proxy trace below
        line=dict(color="black", width=1.5),
        marker=dict(size=focus_df["pop"], sizemode="area", sizeref=sizeref,
                    sizemin=5, color=FOCUS_RED, opacity=focus_opacity,
                    line=dict(width=1, color="black")),
        customdata=focus_df[["year", "pop"]],
        hovertemplate=(f"<b>{focus}</b><br>"
                       "Year: %{customdata[0]}<br>"
                       "GDP per capita: $%{x:,.0f}<br>"
                       "Life expectancy: %{y:.1f}<br>"
                       "Population: %{customdata[1]:,.0f}<extra></extra>"),
    ))

    # Legend entry for the focus country (listed first)
    fig.add_trace(go.Scatter(
        x=[None], y=[None],
        mode="lines+markers",
        name=focus,
        legendgroup="focus",
        legendrank=1,
        line=dict(color="black", width=1.5),
        marker=dict(size=LEGEND_SYMBOL, color=FOCUS_RED, opacity=1,
                    line=dict(width=1, color="black")),
        hoverinfo="skip",
        showlegend=True,
    ))

# Legend entries for the selected continents, all with the same symbol size and full
# opacity. They share a legendgroup with the real traces, so clicking an entry still
# hides/shows its bubbles.
for rank, (continent, color) in enumerate(continent_colors.items(), start=2):
    fig.add_trace(go.Scatter(
        x=[None], y=[None],
        mode="markers",
        name=continent,
        legendgroup=continent,
        legendrank=rank,
        marker=dict(size=LEGEND_SYMBOL, color=color, opacity=1,
                    line=dict(width=0.5, color="white")),
        hoverinfo="skip",
        showlegend=continent in continents,
    ))

if is_world:
    bubble_title = f"The World's Development ({snapshot_year})"
else:
    # Title compares to the selected continent, or "World" for anything but exactly one
    comparison_label = continents[0] if len(continents) == 1 else "the World"
    bubble_title = f"{focus}'s Development (1952 to 2007) vs. {comparison_label} ({snapshot_year})"

fig.update_layout(
    # Axis titles live in the subtitle instead of beside the axes
    title=chart_title(
        bubble_title,
        subtitle=f"GDP per Capita ($) vs. Life Expectancy (years) in {snapshot_year}. Bubbles Sized by Population"),
    template="plotly_white",
    legend=dict(x=0.02, y=0.98, tracegroupgap=0),   # tracegroupgap=0: tight spacing between entries
    height=BUBBLE_H,
    margin=dict(l=10, r=10, t=TOP_MARGIN, b=10),
    font=dict(size=11),
)

# Round-number ticks on the log axis (1-2-5 steps), with a fixed range that covers the data
tick_vals = [500, 1000, 2000, 5000, 10000, 20000, 50000, 100000]
fig.update_xaxes(
    type="log",
    range=[np.log10(200), np.log10(130000)],
    tickmode="array",
    tickvals=tick_vals,
    ticktext=[f"${x:,.0f}" for x in tick_vals],
)

# ---------- Comparison bar charts ----------
# Focus view: focus country, its continent's mean, the global mean, plus the mean of every
# other continent selected in the sidebar. World view: the global mean and each selected continent.
extra_continents = [c for c in continents if c != focus_continent]

def comparison_bar(column, metric_name, prefix="", decimals=1):
    # (label, value, color, is_focus)
    items = []
    if not is_world:
        items.append((focus, country_value(focus, snapshot_year, column), FOCUS_RED, True))
        items.append((f"{focus_continent} mean", continent_year_df[column].mean(),
                      continent_colors[focus_continent], False))
    items.append(("Global mean", year_df[column].mean(), GLOBAL_GRAY, False))
    for c in extra_continents:
        items.append((f"{c} mean",
                      year_df.loc[year_df["continent"] == c, column].mean(),
                      continent_colors[c], False))

    items = [i for i in items if i[1] is not None and not pd.isna(i[1])]
    items.sort(key=lambda t: t[1], reverse=True)   # highest to lowest

    labels = [i[0] for i in items]
    values = [i[1] for i in items]
    colors = [i[2] for i in items]
    # Light bars, except the selected country's, which keeps a black outline
    opacities = [FOCUS_BAR_OPACITY if i[3] else BAR_OPACITY for i in items]
    line_colors = ["black" if i[3] else "white" for i in items]
    line_widths = [0.75 if i[3] else 0.5 for i in items]

    bar = go.Figure(go.Bar(
        x=values,
        y=labels,
        orientation="h",
        marker=dict(color=colors, opacity=opacities,
                    line=dict(color=line_colors, width=line_widths)),
        text=[f"{prefix}{v:,.{decimals}f}" for v in values],
        textposition="outside",
        textfont=dict(size=10, color="#444444"),
        hovertemplate=f"<b>%{{y}}</b><br>{metric_name}: {prefix}%{{x:,.{decimals}f}}<extra></extra>",
    ))
    bar.update_layout(
        title=chart_title(metric_name),
        xaxis=dict(range=[0, max(values) * 1.2], showgrid=False, showticklabels=False),
        yaxis=dict(autorange="reversed"),   # first (highest) bar on top
        template="plotly_white",
        height=BAR_H,                        # fixed; more bars = thinner bars
        bargap=0.5,                          # thin bars
        margin=dict(l=10, r=10, t=BAR_TOP_MARGIN, b=BAR_BOTTOM_MARGIN),
        font=dict(size=10),
        showlegend=False,
    )
    return bar

le_bar = comparison_bar("lifeExp", "Life Expectancy (years)", decimals=1)
gdp_bar = comparison_bar("gdpPercap", "GDP per Capita ($)", prefix="$", decimals=0)

# ---------- Layout ----------
# The bubble chart holds most of the information, so it gets the wider column.
left, right = st.columns([3, 2])
left.plotly_chart(fig, width="stretch")
right.plotly_chart(le_bar, width="stretch")
right.plotly_chart(gdp_bar, width="stretch")