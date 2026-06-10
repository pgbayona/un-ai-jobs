"""Streamlit dashboard for UN AI Jobs analysis."""
import json
import re
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = Path(__file__).parent.parent / "data" / "jobs.db"

st.set_page_config(
    page_title="UN AI Jobs",
    page_icon="🌐",
    layout="wide",
)


@st.cache_data(ttl=3600)
def load_data() -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT * FROM jobs", conn)
    conn.close()

    df["skills_list"] = df["skills"].apply(json.loads)
    df["education_list"] = df["education"].apply(json.loads)
    df["themes_list"] = df["themes"].apply(json.loads)
    df["first_seen_date"] = pd.to_datetime(df["first_seen"], utc=True).dt.date
    df["grade_norm"] = df["grade"].apply(_normalize_grade)
    return df


def _normalize_grade(g: str) -> str:
    if not g or g.strip() in ("", "[[PositionGrade]]"):
        return "Unknown"
    g = g.strip().lower()
    if "senior" in g or g.startswith("p-5") or g.startswith("p-4"):
        return "Senior"
    if "principal" in g or g.startswith("p-6") or g.startswith("d"):
        return "Principal/Director"
    if "junior" in g or g.startswith("p-1") or g.startswith("p-2"):
        return "Junior"
    if "mid" in g or g.startswith("p-3"):
        return "Mid-level"
    # Passthrough UN grades like P-3, D2, etc.
    m = re.match(r"^(p-?\d|d-?\d|g-?\d)", g)
    if m:
        return g.upper()
    return g.title()


df = load_data()

# ── Sidebar filters ──────────────────────────────────────────────────────────
st.sidebar.title("Filters")

all_themes = sorted({t for themes in df["themes_list"] for t in themes})
selected_themes = st.sidebar.multiselect(
    "Theme", all_themes, default=all_themes,
    format_func=lambda x: x.replace("-", " ").title()
)

all_grades = sorted(df["grade_norm"].unique())
selected_grades = st.sidebar.multiselect("Grade", all_grades, default=all_grades)

search = st.sidebar.text_input("Search title / org", "")

# Apply filters
mask = (
    df["themes_list"].apply(lambda ts: any(t in selected_themes for t in ts))
    & df["grade_norm"].isin(selected_grades)
)
if search:
    q = search.lower()
    mask &= (
        df["title"].str.lower().str.contains(q, na=False)
        | df["organization"].str.lower().str.contains(q, na=False)
    )
filtered = df[mask]

# ── Header ───────────────────────────────────────────────────────────────────
st.title("UN AI Jobs — Skills Intelligence")
st.caption(
    f"Tracking AI, ML, and data-related job listings from unjobs.org. "
    f"Database last updated: {df['first_seen_date'].max()}"
)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Jobs", len(filtered))
col2.metric("Organizations", filtered["organization"].nunique())
all_skills = [s for sl in filtered["skills_list"] for s in sl]
col3.metric("Unique Skills", len(set(all_skills)))
col4.metric("Themes covered", len(all_themes))

st.divider()

# ── Top Skills ───────────────────────────────────────────────────────────────
left, right = st.columns(2)

with left:
    st.subheader("Top Skills in Demand")
    from collections import Counter
    skill_counts = Counter(all_skills).most_common(15)
    if skill_counts:
        skill_df = pd.DataFrame(skill_counts, columns=["Skill", "Jobs"])
        fig = px.bar(
            skill_df.sort_values("Jobs"),
            x="Jobs", y="Skill",
            orientation="h",
            color="Jobs",
            color_continuous_scale="Blues",
        )
        fig.update_layout(
            showlegend=False, coloraxis_showscale=False,
            margin=dict(l=0, r=0, t=0, b=0), height=420
        )
        st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Top Hiring Organizations")
    org_counts = (
        filtered[filtered["organization"] != ""]
        .groupby("organization")
        .size()
        .sort_values(ascending=False)
        .head(12)
        .reset_index()
    )
    org_counts.columns = ["Organization", "Jobs"]
    if not org_counts.empty:
        fig2 = px.bar(
            org_counts.sort_values("Jobs"),
            x="Jobs", y="Organization",
            orientation="h",
            color="Jobs",
            color_continuous_scale="Greens",
        )
        fig2.update_layout(
            showlegend=False, coloraxis_showscale=False,
            margin=dict(l=0, r=0, t=0, b=0), height=420
        )
        st.plotly_chart(fig2, use_container_width=True)

st.divider()

# ── Theme & Grade ─────────────────────────────────────────────────────────────
col_a, col_b = st.columns(2)

with col_a:
    st.subheader("Jobs by Theme")
    theme_counts = Counter(t for ts in filtered["themes_list"] for t in ts)
    theme_df = pd.DataFrame(
        theme_counts.most_common(),
        columns=["Theme", "Jobs"]
    )
    theme_df["Theme"] = theme_df["Theme"].str.replace("-", " ").str.title()
    if not theme_df.empty:
        fig3 = px.pie(
            theme_df, names="Theme", values="Jobs",
            color_discrete_sequence=px.colors.qualitative.Set2,
        )
        fig3.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=320)
        st.plotly_chart(fig3, use_container_width=True)

with col_b:
    st.subheader("Grade Distribution")
    grade_df = (
        filtered[filtered["grade_norm"] != "Unknown"]
        .groupby("grade_norm", as_index=False)
        .size()
    )
    grade_df.columns = ["Grade", "Jobs"]
    grade_df = grade_df.sort_values("Jobs", ascending=False)
    if not grade_df.empty:
        fig4 = px.bar(
            grade_df,
            x="Grade", y="Jobs",
            color="Jobs",
            color_continuous_scale="Purples",
        )
        fig4.update_layout(
            showlegend=False, coloraxis_showscale=False,
            margin=dict(l=0, r=0, t=0, b=0), height=320
        )
        st.plotly_chart(fig4, use_container_width=True)

st.divider()

# ── Education Requirements ────────────────────────────────────────────────────
st.subheader("Education Requirements")
edu_counts = Counter(
    e for el in filtered["education_list"] for e in el
).most_common(12)
if edu_counts:
    edu_df = pd.DataFrame(edu_counts, columns=["Requirement", "Jobs"])
    fig5 = px.bar(
        edu_df.sort_values("Jobs"),
        x="Jobs", y="Requirement",
        orientation="h",
        color="Jobs",
        color_continuous_scale="Oranges",
    )
    fig5.update_layout(
        showlegend=False, coloraxis_showscale=False,
        margin=dict(l=0, r=0, t=0, b=0), height=350
    )
    st.plotly_chart(fig5, use_container_width=True)

st.divider()

# ── Job Browser ───────────────────────────────────────────────────────────────
st.subheader(f"Job Listings ({len(filtered)} shown)")

display_df = filtered[["title", "organization", "grade_norm", "themes_list", "url"]].copy()
display_df["themes_list"] = display_df["themes_list"].apply(
    lambda ts: ", ".join(t.replace("-", " ").title() for t in ts)
)
display_df.columns = ["Title", "Organization", "Grade", "Themes", "URL"]

st.dataframe(
    display_df,
    column_config={
        "URL": st.column_config.LinkColumn("Link", display_text="Open"),
    },
    use_container_width=True,
    hide_index=True,
    height=400,
)
