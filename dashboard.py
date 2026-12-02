#!/usr/bin/env python3
"""
Enterprise Developer Intelligence & AI Adoption Analytics System (EDIAAS)
Bonus Task: Interactive PostgreSQL-Backed Streamlit Analytics Dashboard

Course: CSE 4/560 Data Models and Query Language, Fall 2026
Team: Akash Deep Singh (singh256), Amitha Chowdhary Nandina (amithach),
      Shashank Ganivada (sganivad)

Run:
    .venv/bin/streamlit run dashboard/app.py
"""

import os
from decimal import Decimal
import pandas as pd
import plotly.express as px
import psycopg
import streamlit as st

# ---------------------------------------------------------------------------
# Page Configuration & Styling
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="EDIAAS | Developer & AI Trends Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .metric-card {
        background: #f8f9fa;
        border-left: 4px solid #1b4965;
        padding: 0.75rem 1rem;
        border-radius: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

DB_DSN = os.getenv("EDIAAS_DSN", "dbname=cse460_ediaas host=/tmp")


def get_conn():
    """Create a PostgreSQL connection (falls back to localhost TCP if socket unavailable)."""
    try:
        return psycopg.connect(DB_DSN)
    except Exception:
        return psycopg.connect("dbname=cse460_ediaas host=localhost")


@st.cache_data(ttl=300, show_spinner=False)
def run_query(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Execute parameterized SQL against PostgreSQL and return a clean DataFrame."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            cols = [desc.name for desc in cur.description]
    df = pd.DataFrame(rows, columns=cols)
    for col in df.columns:
        if df[col].dtype == object and len(df) > 0:
            sample = df[col].dropna().iloc[0] if not df[col].dropna().empty else None
            if isinstance(sample, Decimal):
                df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def render_sql_and_insight(sql_text: str, insight_text: str):
    """Display underlying SQL query and plain-English analytical insight."""
    st.info(f"**Analytical Insight:** {insight_text}")
    with st.expander("View Underlying PostgreSQL Query"):
        st.code(sql_text.strip().replace("%%", "%"), language="sql")


# ---------------------------------------------------------------------------
# Sidebar Global Filters
# ---------------------------------------------------------------------------
st.sidebar.title("EDIAAS Controls")
st.sidebar.caption("CSE 4/560 Semester Project — PostgreSQL Live Analytics")

years_df = run_query("SELECT survey_year FROM dim_survey_year ORDER BY survey_year;")
all_years = years_df["survey_year"].tolist()

regions_df = run_query("SELECT DISTINCT macro_region FROM dim_country ORDER BY macro_region;")
all_regions = regions_df["macro_region"].tolist()

selected_years = st.sidebar.multiselect(
    "Survey Years", options=all_years, default=all_years
)
selected_regions = st.sidebar.multiselect(
    "Geographic Macro-Regions", options=all_regions, default=all_regions
)
comp_range = st.sidebar.slider(
    "Annual Compensation Filter (USD)",
    min_value=1000,
    max_value=500000,
    value=(5000, 400000),
    step=5000,
    format="$%d",
)

if not selected_years or not selected_regions:
    st.warning("Please select at least one Survey Year and one Macro-Region in the sidebar.")
    st.stop()

st.sidebar.markdown("---")
st.sidebar.caption(
    "Geographic region filters include respondents with a disclosed country "
    "(203,710 of 234,715 total rows). Compensation filter applies to salary metrics."
)
st.sidebar.markdown(
    "**Database:** `cse460_ediaas`  \n"
    "**Schema:** 13 BCNF Relations  \n"
    "**Authors:** A. Singh, A. Nandina, S. Ganivada"
)

# ---------------------------------------------------------------------------
# Header & Executive KPIs
# ---------------------------------------------------------------------------
st.title("Enterprise Developer Intelligence & AI Adoption Analytics (EDIAAS)")
st.markdown(
    "Analyzing **developer skills, technology choices, AI adoption, and compensation patterns** "
    "across 2023–2026 Stack Overflow Developer Surveys in PostgreSQL."
)

SQL_KPI = """
SELECT
    COUNT(*) AS total_respondents,
    ROUND(
        COUNT(CASE
            WHEN s.ai_select LIKE 'Yes%%'
              OR (r.survey_year = 2026 AND s.ai_select IS NOT NULL AND s.ai_select <> 'I don’t use AI tools')
            THEN 1
        END) * 100.0 / NULLIF(COUNT(s.ai_select), 0),
        1
    ) AS ai_adoption_pct,
    ROUND(
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY r.comp_usd)
        FILTER (WHERE r.comp_usd BETWEEN %s AND %s)::numeric,
        0
    ) AS median_comp_usd,
    COUNT(DISTINCT r.country_id) AS countries_count
FROM respondent r
JOIN dim_country c ON r.country_id = c.country_id
LEFT JOIN ai_sentiment s ON r.respondent_id = s.respondent_id
WHERE r.survey_year = ANY(%s)
  AND c.macro_region = ANY(%s)
  AND r.original_response_id < 999000;
"""
kpi_df = run_query(
    SQL_KPI,
    (comp_range[0], comp_range[1], selected_years, selected_regions),
)
kpi = kpi_df.iloc[0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Filtered Respondents", f"{int(kpi['total_respondents']):,}")
c2.metric(
    "Active AI Adoption Rate",
    f"{float(kpi['ai_adoption_pct']):.1f}%" if pd.notna(kpi["ai_adoption_pct"]) else "N/A",
)
c3.metric(
    "Median Salary (USD)",
    f"${int(kpi['median_comp_usd']):,}" if pd.notna(kpi["median_comp_usd"]) else "N/A",
)
c4.metric("Countries Represented", f"{int(kpi['countries_count']):,}")

st.markdown("---")

# ---------------------------------------------------------------------------
# Main Analytical Tabs
# ---------------------------------------------------------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "1. Regional & Yearly Trends",
    "2. AI Trust & Seniority Paradox",
    "3. Tech Migration & AI Tools",
    "4. Roles & AI Salary Premium",
    "5. Live ACID Trigger & Audit Lab",
])

# === TAB 1: Regional & Yearly Trends =======================================
with tab1:
    st.subheader("Multi-Year AI Adoption & Compensation Across Geographic Regions")
    st.caption(
        "AI adoption is computed over all regional respondents who answered the AI usage question "
        "(`ai_select IS NOT NULL`), independent of the compensation slider; median salary applies "
        "the sidebar compensation range (requiring ≥30 salaried respondents per region-year)."
    )

    sql_q1 = """
    SELECT
        r.survey_year,
        c.macro_region,
        COUNT(s.ai_select) AS respondents_with_ai_answer,
        COUNT(*) FILTER (WHERE r.comp_usd BETWEEN %s AND %s) AS respondents_with_salary,
        ROUND(
            COUNT(CASE
                WHEN s.ai_select LIKE 'Yes%%'
                  OR (r.survey_year = 2026 AND s.ai_select IS NOT NULL AND s.ai_select <> 'I don’t use AI tools')
                THEN 1
            END) * 100.0 / NULLIF(COUNT(s.ai_select), 0),
            1
        ) AS ai_adoption_pct,
        CASE
            WHEN COUNT(*) FILTER (WHERE r.comp_usd BETWEEN %s AND %s) >= 30
            THEN ROUND(
                PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY r.comp_usd)
                FILTER (WHERE r.comp_usd BETWEEN %s AND %s)::numeric,
                0
            )
            ELSE NULL
        END AS median_comp_usd
    FROM respondent r
    JOIN dim_country c ON r.country_id = c.country_id
    LEFT JOIN ai_sentiment s ON r.respondent_id = s.respondent_id
    WHERE r.survey_year = ANY(%s)
      AND c.macro_region = ANY(%s)
      AND r.original_response_id < 999000
    GROUP BY r.survey_year, c.macro_region
    HAVING COUNT(s.ai_select) >= 30
    ORDER BY r.survey_year, median_comp_usd DESC NULLS LAST;
    """
    df_reg = run_query(
        sql_q1,
        (
            comp_range[0], comp_range[1],
            comp_range[0], comp_range[1],
            comp_range[0], comp_range[1],
            selected_years, selected_regions,
        ),
    )

    if df_reg.empty:
        st.warning("No regional cohorts with at least 30 respondents match the current filters.")
    else:
        col_a, col_b = st.columns(2)
        with col_a:
            fig_adopt = px.line(
                df_reg,
                x="survey_year",
                y="ai_adoption_pct",
                color="macro_region",
                markers=True,
                hover_data=["respondents_with_ai_answer"],
                title="AI Adoption Rate (%) by Macro-Region Over Time (All Respondents)",
                labels={
                    "survey_year": "Survey Year",
                    "ai_adoption_pct": "AI Adoption (%)",
                    "macro_region": "Region",
                    "respondents_with_ai_answer": "AI Respondents",
                },
            )
            fig_adopt.update_xaxes(type="category")
            st.plotly_chart(fig_adopt, width="stretch")

        with col_b:
            df_reg_sal = df_reg.dropna(subset=["median_comp_usd"]).copy()
            if df_reg_sal.empty:
                st.info(
                    "No region-year cells contain ≥30 respondents within the selected compensation range."
                )
            else:
                df_reg_sal["survey_year_str"] = df_reg_sal["survey_year"].astype(str)
                fig_comp = px.bar(
                    df_reg_sal,
                    x="macro_region",
                    y="median_comp_usd",
                    color="survey_year_str",
                    barmode="group",
                    hover_data=["respondents_with_salary"],
                    title="Median Annual Compensation (USD) by Region & Year",
                    labels={
                        "macro_region": "Region",
                        "median_comp_usd": "Median Comp (USD)",
                        "survey_year_str": "Year",
                        "respondents_with_salary": "Salaried Respondents",
                    },
                )
                st.plotly_chart(fig_comp, width="stretch")

    render_sql_and_insight(
        sql_q1,
        "AI usage grew every single year in every region. It went up from about 40–54% in 2023 to about "
        "79–89% in 2026. For pay, developers in North America still earn the highest median salary "
        "(around $130k–$140k USD), which is about twice what Europe pays and more than three times what Asia-Pacific pays."
    )

# === TAB 2: AI Trust & Seniority Paradox ===================================
with tab2:
    st.subheader("Experience Tiers vs. AI Sentiment, Output Distrust & Job Threat")
    st.caption(
        "Evaluates all respondents with disclosed work experience and sentiment/trust responses "
        "(independent of the sidebar compensation slider). Trust scales apply to 2024–2026 (2023 measured "
        "AI benefits instead of trust); AI job-threat (`ai_threat`) was collected in 2024–2025 only."
    )

    sql_q2_sentiment = """
    WITH experienced_devs AS (
        SELECT
            r.survey_year,
            CASE
                WHEN r.work_exp < 3 THEN '1. Junior (<3 yrs)'
                WHEN r.work_exp >= 3 AND r.work_exp <= 8 THEN '2. Mid-Level (3–8 yrs)'
                WHEN r.work_exp > 8 AND r.work_exp <= 15 THEN '3. Senior (>8–15 yrs)'
                ELSE '4. Veteran (>15 yrs)'
            END AS experience_tier,
            s.ai_sent,
            s.ai_acc
        FROM respondent r
        JOIN dim_country c ON r.country_id = c.country_id
        JOIN ai_sentiment s ON r.respondent_id = s.respondent_id
        WHERE r.survey_year = ANY(%s)
          AND c.macro_region = ANY(%s)
          AND r.work_exp IS NOT NULL
          AND (s.ai_sent IS NOT NULL OR s.ai_acc IS NOT NULL)
          AND r.original_response_id < 999000
    )
    SELECT
        survey_year,
        experience_tier,
        COUNT(*) FILTER (WHERE ai_sent IS NOT NULL) AS sent_respondents,
        ROUND(
            COUNT(*) FILTER (WHERE ai_sent ILIKE '%%favorable%%' AND ai_sent NOT ILIKE '%%unfavorable%%') * 100.0
            / NULLIF(COUNT(*) FILTER (WHERE ai_sent IS NOT NULL), 0),
            1
        ) AS favorable_pct,
        ROUND(
            COUNT(*) FILTER (WHERE ai_sent ILIKE '%%unfavorable%%') * 100.0
            / NULLIF(COUNT(*) FILTER (WHERE ai_sent IS NOT NULL), 0),
            1
        ) AS unfavorable_pct,
        COUNT(*) FILTER (
            WHERE survey_year >= 2024
              AND ai_acc IS NOT NULL
              AND ai_acc <> 'Not sure / I do not use AI tools'
        ) AS trust_respondents,
        ROUND(
            COUNT(*) FILTER (
                WHERE survey_year >= 2024
                  AND ai_acc IN ('Somewhat distrust', 'Highly distrust', 'I do not trust it for most work tasks')
            ) * 100.0
            / NULLIF(
                COUNT(*) FILTER (
                    WHERE survey_year >= 2024
                      AND ai_acc IS NOT NULL
                      AND ai_acc <> 'Not sure / I do not use AI tools'
                ),
                0
            ),
            1
        ) AS active_distrust_pct
    FROM experienced_devs
    GROUP BY survey_year, experience_tier
    ORDER BY survey_year, experience_tier;
    """
    df_exp = run_query(sql_q2_sentiment, (selected_years, selected_regions))

    if df_exp.empty:
        st.warning("No experience/sentiment records match the current year and region filters.")
    else:
        col_l, col_r = st.columns(2)
        with col_l:
            df_fav = df_exp.dropna(subset=["favorable_pct"])
            if df_fav.empty:
                st.info("No AI sentiment responses available for the selected filters.")
            else:
                fig_fav = px.line(
                    df_fav,
                    x="survey_year",
                    y="favorable_pct",
                    color="experience_tier",
                    markers=True,
                    hover_data=["sent_respondents", "unfavorable_pct"],
                    title="Favorable AI Sentiment (%) by Developer Seniority (2023–2026)",
                    labels={
                        "survey_year": "Year",
                        "favorable_pct": "Favorable (%)",
                        "experience_tier": "Experience Tier",
                        "sent_respondents": "Respondents",
                    },
                )
                fig_fav.update_xaxes(type="category")
                st.plotly_chart(fig_fav, width="stretch")

        with col_r:
            df_trust = df_exp.dropna(subset=["active_distrust_pct"]).copy()
            if df_trust.empty:
                st.info("AI output distrust metrics are available for 2024–2026 only (2023 surveyed AI benefits).")
            else:
                df_trust["survey_year_str"] = df_trust["survey_year"].astype(str)
                fig_trust = px.bar(
                    df_trust,
                    x="experience_tier",
                    y="active_distrust_pct",
                    color="survey_year_str",
                    barmode="group",
                    hover_data=["trust_respondents"],
                    title="Active AI Output Distrust (%) by Seniority (2024–2026)",
                    labels={
                        "experience_tier": "Experience Tier",
                        "active_distrust_pct": "Active Distrust (%)",
                        "survey_year_str": "Year",
                        "trust_respondents": "Trust Respondents",
                    },
                )
                st.plotly_chart(fig_trust, width="stretch")

    render_sql_and_insight(
        sql_q2_sentiment,
        "Newer developers (under 3 years) became much less excited about AI over time, dropping from 79.0% positive "
        "in 2023 to 52.3% in 2026. Older veterans (over 15 years) warmed back up to 69.5% positive in 2026. "
        "When asked if they distrust AI answers, more experienced developers were consistently more skeptical in both "
        "2024 (28.4% up to 35.2%) and 2025 (41.3% up to 48.4%)."
    )

    st.markdown("#### Work Setting vs. Perceived AI Job Threat (2024–2025)")
    sql_q2_threat = """
    SELECT
        r.survey_year,
        CASE
            WHEN r.work_setting ILIKE 'Remote%%' THEN 'Remote'
            WHEN r.work_setting ILIKE 'Hybrid%%' THEN 'Hybrid'
            WHEN r.work_setting ILIKE 'In-person%%' THEN 'In-person'
            ELSE 'Flexible / Other'
        END AS work_mode,
        COUNT(*) AS dev_count,
        ROUND(COUNT(*) FILTER (WHERE s.ai_threat = 'Yes') * 100.0 / COUNT(*), 1) AS feels_ai_threat_pct
    FROM respondent r
    JOIN dim_country c ON r.country_id = c.country_id
    JOIN ai_sentiment s ON r.respondent_id = s.respondent_id
    WHERE r.survey_year = ANY(%s)
      AND r.survey_year IN (2024, 2025)
      AND c.macro_region = ANY(%s)
      AND r.work_setting IS NOT NULL
      AND s.ai_threat IS NOT NULL
      AND r.original_response_id < 999000
    GROUP BY r.survey_year, work_mode
    HAVING COUNT(*) >= 30
    ORDER BY r.survey_year, feels_ai_threat_pct DESC;
    """
    df_threat = run_query(sql_q2_threat, (selected_years, selected_regions))

    if df_threat.empty:
        st.info("AI job-threat (`ai_threat`) responses are available only when 2024 or 2025 is selected.")
    else:
        df_threat["survey_year_str"] = df_threat["survey_year"].astype(str)
        fig_threat = px.bar(
            df_threat,
            x="work_mode",
            y="feels_ai_threat_pct",
            color="survey_year_str",
            barmode="group",
            hover_data=["dev_count"],
            title="Developers Perceiving AI as a Job Threat (%) by Work Setting (2024–2025)",
            labels={
                "work_mode": "Work Setting",
                "feels_ai_threat_pct": "Feels Job Threat (%)",
                "survey_year_str": "Year",
                "dev_count": "Respondents",
            },
        )
        st.plotly_chart(fig_threat, width="stretch")

    render_sql_and_insight(
        sql_q2_threat,
        "In 2024 and 2025 (the two years this question was asked), most developers did not feel AI would take their job. "
        "Only about 11–16% saw AI as a job threat, with fully remote workers worrying slightly more than hybrid or flexible workers."
    )

# === TAB 3: Tech Migration & AI Tools ======================================
with tab3:
    st.subheader("Technology Stack Evolution & Migration Vectors")
    st.caption(
        "Evaluates all respondents reporting technologies in the selected years/regions (independent of "
        "compensation filter). Note: 2026 contains Language, Database, and Web Framework data (0 Cloud Platform "
        "rows), and 2025 Cloud Platform includes developer build/package tools (npm, Pip, Homebrew)."
    )

    tech_cat = st.selectbox(
        "Select Technology Category",
        options=["Language", "Database", "Cloud Platform", "Web Framework"],
        index=0,
    )

    sql_q3 = """
    SELECT
        dt.tech_name,
        COUNT(*) FILTER (WHERE rt.usage_type = 'worked_with') AS currently_using,
        COUNT(*) FILTER (WHERE rt.usage_type = 'want_to_work_with') AS aspiring_to_learn,
        ROUND(
            COUNT(*) FILTER (WHERE rt.usage_type = 'worked_with') * 100.0
            / NULLIF((
                SELECT COUNT(DISTINCT rt2.respondent_id)
                FROM respondent r2
                JOIN dim_country c2 ON r2.country_id = c2.country_id
                JOIN respondent_technology rt2 ON r2.respondent_id = rt2.respondent_id
                JOIN dim_technology dt2 ON rt2.tech_id = dt2.tech_id
                WHERE r2.survey_year = ANY(%s)
                  AND c2.macro_region = ANY(%s)
                  AND dt2.tech_category = %s
                  AND rt2.usage_type = 'worked_with'
                  AND r2.original_response_id < 999000
            ), 0),
            1
        ) AS usage_share_pct
    FROM respondent r
    JOIN dim_country c ON r.country_id = c.country_id
    JOIN respondent_technology rt ON r.respondent_id = rt.respondent_id
    JOIN dim_technology dt ON rt.tech_id = dt.tech_id
    WHERE r.survey_year = ANY(%s)
      AND c.macro_region = ANY(%s)
      AND dt.tech_category = %s
      AND r.original_response_id < 999000
    GROUP BY dt.tech_name
    ORDER BY currently_using DESC
    LIMIT 12;
    """
    df_tech = run_query(
        sql_q3,
        (
            selected_years, selected_regions, tech_cat,
            selected_years, selected_regions, tech_cat,
        ),
    )

    if df_tech.empty:
        st.info(
            f"No `{tech_cat}` records exist for the currently selected Survey Years ({selected_years}) "
            "and Macro-Regions (e.g., 2026 lacks Cloud Platform records)."
        )
    else:
        df_tech_melted = df_tech.melt(
            id_vars=["tech_name", "usage_share_pct"],
            value_vars=["currently_using", "aspiring_to_learn"],
            var_name="usage_mode",
            value_name="developer_count",
        )
        fig_tech = px.bar(
            df_tech_melted,
            x="tech_name",
            y="developer_count",
            color="usage_mode",
            barmode="group",
            hover_data=["usage_share_pct"],
            title=f"Top 12 {tech_cat}s: Current Usage vs. Future Aspiration",
            labels={
                "tech_name": tech_cat,
                "developer_count": "Respondent Count",
                "usage_mode": "Mode",
                "usage_share_pct": "Worked-With Share (%)",
            },
        )
        st.plotly_chart(fig_tech, width="stretch")

    render_sql_and_insight(
        sql_q3,
        f"Looking at {tech_cat} choices, well-known tools like JavaScript (63.9%), Python (52.3%), and SQL (52.1% of "
        "language users) are still the ones developers use most every day. At the same time, many developers say they "
        "want to learn Python and TypeScript next."
    )

    st.markdown("#### Top 6 Adopted AI Tools, Foundation Models & Autonomous Agents per Year")
    sql_ai_tools = """
    WITH tool_counts AS (
        SELECT
            r.survey_year,
            dat.tool_name,
            dat.tool_category,
            COUNT(*) AS adopters
        FROM respondent r
        JOIN dim_country c ON r.country_id = c.country_id
        JOIN respondent_ai_tool rat ON r.respondent_id = rat.respondent_id
        JOIN dim_ai_tool dat ON rat.ai_tool_id = dat.ai_tool_id
        WHERE r.survey_year = ANY(%s)
          AND c.macro_region = ANY(%s)
          AND rat.usage_type = 'worked_with'
          AND r.original_response_id < 999000
        GROUP BY r.survey_year, dat.tool_name, dat.tool_category
    ),
    ranked_tools AS (
        SELECT
            survey_year,
            tool_name,
            tool_category,
            adopters,
            DENSE_RANK() OVER (PARTITION BY survey_year ORDER BY adopters DESC) AS yr_rank
        FROM tool_counts
    )
    SELECT survey_year, tool_name, tool_category, adopters, yr_rank
    FROM ranked_tools
    WHERE yr_rank <= 6
    ORDER BY survey_year DESC, yr_rank ASC;
    """
    df_ai = run_query(sql_ai_tools, (selected_years, selected_regions))

    if df_ai.empty:
        st.info("No AI tool adoption records match the selected filters.")
    else:
        num_yrs = df_ai["survey_year"].nunique()
        fig_ai = px.bar(
            df_ai,
            x="adopters",
            y="tool_name",
            color="tool_category",
            facet_col="survey_year",
            facet_col_wrap=2 if num_yrs > 1 else 1,
            orientation="h",
            hover_data=["yr_rank"],
            height=max(420, 320 * ((num_yrs + 1) // 2)),
            title="Top 6 AI Tools / Models / Agents by Survey Year (Separated by Annual Taxonomy)",
            labels={
                "adopters": "Adopters",
                "tool_name": "AI Tool / Model / Agent",
                "tool_category": "Category",
                "survey_year": "Year",
                "yr_rank": "Rank",
            },
        )
        fig_ai.update_yaxes(matches=None, categoryorder="total ascending", showticklabels=True)
        fig_ai.update_xaxes(matches=None)
        st.plotly_chart(fig_ai, width="stretch")

    render_sql_and_insight(
        sql_ai_tools,
        "Showing each year on its own keeps the numbers fair because the survey changed which tools it asked about each year. "
        "Developers moved from basic chat and code helpers in 2023–2024 (GitHub Copilot, ChatGPT) to specific AI models in "
        "2025 (OpenAI GPT, Claude Sonnet) and full coding agents in 2026 (Claude Code #1, GitHub Copilot #2, Cursor #4)."
    )

# === TAB 4: Roles & AI Salary Premium ======================================
with tab4:
    st.subheader("Developer Roles vs. AI Adoption & Company-Tier Salary Premium")
    st.caption(
        "Analyzes salaried respondents within the sidebar compensation range. Because developer role titles "
        "evolved in 2025–2026 (`years_covered` shown on hover) and `dim_org_size` merged `<20` brackets in 2025, "
        "organization-size comparisons are faceted separately by survey year."
    )

    sql_q4_roles = """
    SELECT
        dr.role_name,
        dr.role_domain,
        COUNT(*) AS role_respondents,
        MIN(r.survey_year)::text || '–' || MAX(r.survey_year)::text AS years_covered,
        ROUND(
            COUNT(CASE
                WHEN s.ai_select LIKE 'Yes%%'
                  OR (r.survey_year = 2026 AND s.ai_select IS NOT NULL AND s.ai_select <> 'I don’t use AI tools')
                THEN 1
            END) * 100.0 / NULLIF(COUNT(s.ai_select), 0),
            1
        ) AS ai_adoption_pct,
        ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY r.comp_usd)::numeric, 0) AS median_salary_usd
    FROM respondent r
    JOIN dim_country c ON r.country_id = c.country_id
    JOIN respondent_role rr ON r.respondent_id = rr.respondent_id
    JOIN dim_role dr ON rr.role_id = dr.role_id
    LEFT JOIN ai_sentiment s ON r.respondent_id = s.respondent_id
    WHERE r.survey_year = ANY(%s)
      AND c.macro_region = ANY(%s)
      AND r.comp_usd BETWEEN %s AND %s
      AND r.original_response_id < 999000
    GROUP BY dr.role_name, dr.role_domain
    HAVING COUNT(*) >= 50
    ORDER BY median_salary_usd DESC
    LIMIT 18;
    """
    df_roles = run_query(sql_q4_roles, (selected_years, selected_regions, comp_range[0], comp_range[1]))

    if df_roles.empty:
        st.info("No developer roles have ≥50 salaried respondents under the current filters.")
    else:
        fig_roles = px.scatter(
            df_roles,
            x="ai_adoption_pct",
            y="median_salary_usd",
            size="role_respondents",
            color="role_domain",
            hover_name="role_name",
            hover_data=["role_respondents", "years_covered"],
            title="Top 18 Salaried Developer Roles: Median Compensation vs. AI Adoption Rate",
            labels={
                "ai_adoption_pct": "AI Adoption Rate (%)",
                "median_salary_usd": "Median Salary (USD)",
                "role_domain": "Domain",
                "role_respondents": "Salaried Responses",
                "years_covered": "Years Covered",
            },
        )
        st.plotly_chart(fig_roles, width="stretch")

    render_sql_and_insight(
        sql_q4_roles,
        "Managers, senior executives, software architects, and AI/ML engineers sit near the top right of the chart—"
        "they earn the highest pay and use AI the most. Hover over any bubble to see how many developers answered and "
        "which years that job title appeared in the survey."
    )

    sql_q4_prem = """
    WITH ai_tool_users AS (
        SELECT DISTINCT respondent_id
        FROM respondent_ai_tool
        WHERE usage_type = 'worked_with'
    ),
    harmonized_orgs AS (
        SELECT
            r.survey_year,
            r.comp_usd,
            CASE
                WHEN os.size_range IN ('2 to 9 employees', '10 to 19 employees', 'Less than 20 employees')
                    THEN 'Less than 20 employees'
                ELSE os.size_range
            END AS harmonized_size,
            CASE
                WHEN os.size_range IN ('2 to 9 employees', '10 to 19 employees', 'Less than 20 employees')
                    THEN 2
                ELSE COALESCE(os.min_employees, 999999)
            END AS sort_order,
            CASE
                WHEN atu.respondent_id IS NOT NULL
                  OR s.ai_select LIKE 'Yes%%'
                  OR (r.survey_year = 2026 AND s.ai_select IS NOT NULL AND s.ai_select <> 'I don’t use AI tools')
                    THEN 'Active AI / Tool Adopter'
                ELSE 'Non-Adopter'
            END AS ai_status
        FROM respondent r
        JOIN dim_country c ON r.country_id = c.country_id
        JOIN dim_org_size os ON r.org_size_id = os.org_size_id
        LEFT JOIN ai_sentiment s ON r.respondent_id = s.respondent_id
        LEFT JOIN ai_tool_users atu ON r.respondent_id = atu.respondent_id
        WHERE r.survey_year = ANY(%s)
          AND c.macro_region = ANY(%s)
          AND r.comp_usd BETWEEN %s AND %s
          AND r.original_response_id < 999000
          AND (s.ai_select IS NOT NULL OR atu.respondent_id IS NOT NULL)
    )
    SELECT
        survey_year,
        harmonized_size AS size_range,
        ai_status,
        COUNT(*) AS developer_count,
        ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY comp_usd)::numeric, 0) AS median_salary_usd
    FROM harmonized_orgs
    GROUP BY survey_year, harmonized_size, sort_order, ai_status
    HAVING COUNT(*) >= 25
    ORDER BY survey_year DESC, sort_order, ai_status;
    """
    df_prem = run_query(sql_q4_prem, (selected_years, selected_regions, comp_range[0], comp_range[1]))

    if df_prem.empty:
        st.info("No organization-size cohorts contain ≥25 respondents under the current filters.")
    else:
        num_prem_yrs = df_prem["survey_year"].nunique()
        fig_prem = px.bar(
            df_prem,
            x="size_range",
            y="median_salary_usd",
            color="ai_status",
            barmode="group",
            facet_col="survey_year",
            facet_col_wrap=2 if num_prem_yrs > 1 else 1,
            hover_data=["developer_count"],
            height=max(460, 380 * ((num_prem_yrs + 1) // 2)),
            title="AI Adopter vs. Non-Adopter Median Salary by Organization Size (Faceted by Year)",
            labels={
                "size_range": "Organization Size",
                "median_salary_usd": "Median Salary (USD)",
                "ai_status": "AI Usage Cohort",
                "survey_year": "Year",
                "developer_count": "Sample Size",
            },
        )
        fig_prem.update_xaxes(tickangle=-30)
        st.plotly_chart(fig_prem, width="stretch")

    render_sql_and_insight(
        sql_q4_prem,
        "Splitting this chart by year keeps the comparisons honest. In 2026, developers who use AI earn a higher median "
        "pay in every known company size (for example, $109k vs. $100k at companies with 10,000+ workers), while 2024 "
        "and 2025 were flatter or slightly lower for tool users at big companies."
    )

# === TAB 5: Live ACID Trigger & Audit Lab ==================================
with tab5:
    st.subheader("Interactive Task 6 Transaction & Failure Trigger Demonstration")
    st.markdown(
        "Test PostgreSQL trigger **`trg_validate_respondent_integrity`** atomically across `respondent`, "
        "`ai_sentiment`, and `audit_transaction_log`. Test records (`original_response_id >= 999200`) are "
        "automatically excluded from Tabs 1–4 analytics and can be cleaned up below."
    )

    with st.form("tx_test_form"):
        fc1, fc2, fc3 = st.columns(3)
        test_id = fc1.number_input("Test Respondent ID", min_value=2026999200, max_value=2026999999, value=2026999500)
        test_years = fc2.number_input("Total Coding Years (years_code)", min_value=0.0, max_value=80.0, value=6.0)
        test_work = fc3.number_input("Professional Exp (work_exp)", min_value=0.0, max_value=80.0, value=12.0)

        fc4, fc5 = st.columns(2)
        test_comp = fc4.number_input("Compensation (USD)", min_value=-100000.0, max_value=20000000.0, value=145000.0)
        test_setting = fc5.selectbox(
            "Work Setting",
            ["Remote", "Hybrid (some remote, leans heavy to in-person)", "In-person"],
        )

        submitted = st.form_submit_button("Execute Multi-Table Transaction")

    if submitted:
        orig_id = int(test_id) % 1000000
        try:
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM respondent WHERE respondent_id = %s;", (int(test_id),))
                    cur.execute(
                        """
                        INSERT INTO respondent (
                            respondent_id, survey_year, original_response_id, country_id,
                            years_code, work_exp, work_setting, comp_usd
                        ) VALUES (%s, 2026, %s, 1, %s, %s, %s, %s);
                        """,
                        (int(test_id), orig_id, float(test_years), float(test_work), test_setting, float(test_comp)),
                    )
                    cur.execute(
                        """
                        INSERT INTO ai_sentiment (respondent_id, ai_select, ai_sent)
                        VALUES (%s, 'AI coding assistants or coding agents', 'Neutral');
                        """,
                        (int(test_id),),
                    )
                    cur.execute(
                        """
                        INSERT INTO audit_transaction_log (transaction_type, status, error_message, payload_snapshot)
                        VALUES ('UI_INSERT_RESPONDENT', 'SUCCESS', NULL, jsonb_build_object('respondent_id', %s, 'comp_usd', %s));
                        """,
                        (int(test_id), float(test_comp)),
                    )
                conn.commit()
            st.cache_data.clear()
            st.success(f"Multi-table transaction COMMITTED cleanly for respondent_id={int(test_id)}!")
        except Exception as exc:
            st.error(f"Transaction ABORTED & ROLLED BACK by Trigger!\n\n`{exc}`")

    col_clean, col_stat = st.columns([1, 3])
    with col_clean:
        if st.button("Clean Up UI Test Rows"):
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "DELETE FROM respondent WHERE original_response_id >= 999200;"
                    )
                    deleted_cnt = cur.rowcount
                conn.commit()
            st.cache_data.clear()
            st.info(f"Removed {deleted_cnt} synthetic UI test respondent record(s) (cascaded child rows).")

    with col_stat:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COUNT(*) FROM respondent WHERE original_response_id >= 999200;"
                )
                active_test_rows = cur.fetchone()[0]
        st.caption(f"Currently stored synthetic UI test rows in `respondent`: **{active_test_rows}**")

    st.markdown("#### Live `audit_transaction_log` Table")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT audit_id, transaction_type, status, error_message, payload_snapshot::text AS payload, attempted_at
                FROM audit_transaction_log
                ORDER BY audit_id DESC
                LIMIT 15;
                """
            )
            audit_rows = cur.fetchall()
            audit_cols = [d.name for d in cur.description]
    st.dataframe(pd.DataFrame(audit_rows, columns=audit_cols), width="stretch")
