"""
app.py — Win/Loss Analysis Engine — Streamlit Application

NLP-powered tool that analyzes B2B deal outcomes and extracts actionable
patterns from structured data and free-text deal notes. Four tabs:

  1. Deal Explorer — Browse and filter all 150 deals
  2. Pattern Analysis — Auto-generated insights with supporting charts
  3. Loss Autopsy — Input a lost deal, find similar historical losses
  4. Win Playbook — Auto-generated playbook from winning patterns

Built for media sales leaders who want to move beyond gut instinct
and use data to understand why deals win or lose.
"""

import os
import sys
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

# ---------------------------------------------------------------------------
# Ensure imports work regardless of how Streamlit launches the script.
# Add the project root to sys.path so engine/ is importable.
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from engine.analyzer import DealAnalyzer
from engine.insights import InsightGenerator

# ---------------------------------------------------------------------------
# Page configuration — must be the first Streamlit command
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Win/Loss Analysis Engine",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS — clean styling consistent with a professional sales tool
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    /* Metric cards styling */
    div[data-testid="metric-container"] {
        background-color: #f8f9fa;
        border: 1px solid #e9ecef;
        border-radius: 8px;
        padding: 12px 16px;
    }
    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 8px 20px;
        border-radius: 6px 6px 0 0;
    }
    /* Insight cards */
    .insight-card {
        background-color: #f0f7ff;
        border-left: 4px solid #1f77b4;
        padding: 16px;
        margin: 12px 0;
        border-radius: 0 8px 8px 0;
    }
    .insight-headline {
        font-size: 1.1em;
        font-weight: 600;
        color: #1a1a2e;
        margin-bottom: 8px;
    }
    .insight-detail {
        color: #4a4a6a;
        font-size: 0.95em;
        margin-bottom: 8px;
    }
    .insight-action {
        color: #2d6a4f;
        font-size: 0.9em;
        font-style: italic;
    }
    /* Playbook styling */
    .playbook-stage {
        background-color: #f8f9fa;
        border-radius: 8px;
        padding: 16px;
        margin: 8px 0;
    }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Data loading — cached so it only runs once per session
# ---------------------------------------------------------------------------
@st.cache_data
def load_data() -> pd.DataFrame:
    """
    Load the generated deals CSV from the data/ directory.
    If the CSV doesn't exist, generate it on the fly by calling the generator.
    """
    csv_path = os.path.join(PROJECT_ROOT, "data", "deals.csv")

    if not os.path.exists(csv_path):
        # Auto-generate data if the CSV hasn't been created yet
        st.info("Generating deal data for the first time...")
        from data.generate_deals import main as generate_main
        generate_main()

    df = pd.read_csv(csv_path)

    # Convert boolean columns from string to actual booleans (CSV roundtrip issue)
    for col in ["competitor_present", "champion_identified", "exec_sponsor"]:
        if col in df.columns:
            df[col] = df[col].map({"True": True, "False": False, True: True, False: False})

    return df


# ---------------------------------------------------------------------------
# Initialize data and analysis engine
# ---------------------------------------------------------------------------
df = load_data()
analyzer = DealAnalyzer(df)
insight_gen = InsightGenerator(analyzer)


# ---------------------------------------------------------------------------
# Sidebar — global filters that apply across all tabs
# ---------------------------------------------------------------------------
st.sidebar.title("🔍 Win/Loss Engine")
st.sidebar.markdown("---")
st.sidebar.markdown("**Filter Deals**")

# Outcome filter — won, lost, or both
outcome_filter = st.sidebar.multiselect(
    "Outcome",
    options=["Won", "Lost"],
    default=["Won", "Lost"],
    help="Filter deals by outcome across all tabs"
)

# Industry filter
industries = sorted(df["industry"].unique())
industry_filter = st.sidebar.multiselect(
    "Industry",
    options=industries,
    default=industries,
    help="Filter by industry vertical"
)

# Deal value range filter
min_val = int(df["deal_value"].min())
max_val = int(df["deal_value"].max())
value_range = st.sidebar.slider(
    "Deal Value Range",
    min_value=min_val,
    max_value=max_val,
    value=(min_val, max_val),
    step=5000,
    format="$%d",
    help="Filter deals by value"
)

# Apply filters to create the working dataset
filtered_df = df[
    (df["outcome"].isin(outcome_filter)) &
    (df["industry"].isin(industry_filter)) &
    (df["deal_value"].between(value_range[0], value_range[1]))
]

# Sidebar summary stats for the filtered dataset
st.sidebar.markdown("---")
st.sidebar.markdown("**Filtered Dataset**")
st.sidebar.metric("Total Deals", len(filtered_df))
if len(filtered_df) > 0:
    win_rate = (filtered_df["outcome"] == "Won").mean()
    st.sidebar.metric("Win Rate", f"{win_rate*100:.1f}%")
    st.sidebar.metric("Avg Deal Value", f"${filtered_df['deal_value'].mean():,.0f}")


# ---------------------------------------------------------------------------
# Tab 1: Deal Explorer
# ---------------------------------------------------------------------------
tab1, tab2, tab3, tab4 = st.tabs([
    "📋 Deal Explorer",
    "📊 Pattern Analysis",
    "🔎 Loss Autopsy",
    "🏆 Win Playbook"
])

with tab1:
    st.header("Deal Explorer")
    st.markdown("Browse all deals with filters. Click column headers to sort.")

    # Summary metrics row — provides at-a-glance context for the filtered data
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric("Total Deals", len(filtered_df))
    with col2:
        won_count = (filtered_df["outcome"] == "Won").sum()
        st.metric("Won", won_count)
    with col3:
        lost_count = (filtered_df["outcome"] == "Lost").sum()
        st.metric("Lost", lost_count)
    with col4:
        if len(filtered_df) > 0:
            st.metric("Win Rate", f"{won_count / len(filtered_df) * 100:.1f}%")
        else:
            st.metric("Win Rate", "N/A")
    with col5:
        if len(filtered_df) > 0:
            st.metric("Total Pipeline", f"${filtered_df['deal_value'].sum():,.0f}")
        else:
            st.metric("Total Pipeline", "$0")

    st.markdown("---")

    # Display the deals table with formatted columns
    display_df = filtered_df[[
        "deal_id", "company", "industry", "deal_value", "stage_reached",
        "outcome", "sales_cycle_days", "competitor_present",
        "champion_identified", "exec_sponsor"
    ]].copy()

    # Format deal value as currency for readability
    display_df["deal_value"] = display_df["deal_value"].apply(lambda x: f"${x:,.0f}")

    # Replace boolean columns with more readable labels
    for col in ["competitor_present", "champion_identified", "exec_sponsor"]:
        display_df[col] = display_df[col].map({True: "Yes", False: "No"})

    st.dataframe(
        display_df,
        use_container_width=True,
        height=500,
        column_config={
            "deal_id": "Deal ID",
            "company": "Company",
            "industry": "Industry",
            "deal_value": "Deal Value",
            "stage_reached": "Stage Reached",
            "outcome": "Outcome",
            "sales_cycle_days": "Cycle (Days)",
            "competitor_present": "Competitor?",
            "champion_identified": "Champion?",
            "exec_sponsor": "Exec Sponsor?",
        }
    )

    # Expandable deal notes section — click a deal to see its full notes
    st.markdown("---")
    st.subheader("Deal Notes")
    selected_deal = st.selectbox(
        "Select a deal to view notes",
        options=filtered_df["deal_id"].tolist(),
        format_func=lambda x: f"{x} — {filtered_df[filtered_df['deal_id'] == x]['company'].values[0]}"
    )

    if selected_deal:
        deal_row = filtered_df[filtered_df["deal_id"] == selected_deal].iloc[0]
        col_a, col_b = st.columns([1, 2])
        with col_a:
            st.markdown(f"**Company:** {deal_row['company']}")
            st.markdown(f"**Industry:** {deal_row['industry']}")
            st.markdown(f"**Value:** ${deal_row['deal_value']:,.0f}")
            st.markdown(f"**Outcome:** {'🟢 Won' if deal_row['outcome'] == 'Won' else '🔴 Lost'}")
            st.markdown(f"**Cycle:** {deal_row['sales_cycle_days']} days")
        with col_b:
            st.markdown("**Deal Notes:**")
            st.info(deal_row["deal_notes"])


# ---------------------------------------------------------------------------
# Tab 2: Pattern Analysis
# ---------------------------------------------------------------------------
with tab2:
    st.header("Pattern Analysis")
    st.markdown("Auto-generated insights extracted from deal data and NLP analysis of deal notes.")

    # Re-analyze using filtered data for context-specific insights
    filtered_analyzer = DealAnalyzer(filtered_df) if len(filtered_df) > 10 else analyzer
    filtered_insight_gen = InsightGenerator(filtered_analyzer) if len(filtered_df) > 10 else insight_gen

    # Generate and display insights as styled cards
    insights = filtered_insight_gen.generate_all_insights()

    if insights:
        for i, insight in enumerate(insights):
            st.markdown(f"""
            <div class="insight-card">
                <div class="insight-headline">💡 {insight['headline']}</div>
                <div class="insight-detail">{insight['detail']}</div>
                <div class="insight-action">→ {insight['action']}</div>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.warning("Not enough data in the current filter to generate insights. Try broadening your filters.")

    st.markdown("---")

    # Supporting charts — visual evidence behind the insights
    st.subheader("Supporting Analysis")

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        # Win rate by factor chart — bar chart comparing factors
        st.markdown("**Win Rate by Key Factor**")
        factors = filtered_analyzer.get_win_rate_by_factor()
        factor_data = []
        for factor_name in ["champion_identified", "exec_sponsor", "competitor_present"]:
            if factor_name in factors:
                f = factors[factor_name]
                clean_name = factor_name.replace("_", " ").title()
                factor_data.append({"Factor": f"With {clean_name}", "Win Rate": f["with"] * 100})
                factor_data.append({"Factor": f"Without {clean_name}", "Win Rate": f["without"] * 100})

        if factor_data:
            factor_chart_df = pd.DataFrame(factor_data)
            fig = px.bar(
                factor_chart_df,
                x="Factor",
                y="Win Rate",
                color="Win Rate",
                color_continuous_scale="RdYlGn",
                title="Win Rate by Factor Presence",
            )
            fig.update_layout(
                showlegend=False,
                yaxis_title="Win Rate (%)",
                xaxis_title="",
                height=400,
                coloraxis_showscale=False,
            )
            fig.update_traces(texttemplate="%{y:.1f}%", textposition="outside")
            st.plotly_chart(fig, use_container_width=True)

    with chart_col2:
        # Industry win rate chart — horizontal bar chart sorted by performance
        st.markdown("**Win Rate by Industry**")
        industry_df = filtered_analyzer.get_industry_analysis()
        if len(industry_df) > 0:
            fig2 = px.bar(
                industry_df,
                x="win_rate",
                y="industry",
                orientation="h",
                color="win_rate",
                color_continuous_scale="RdYlGn",
                title="Win Rate by Vertical",
                text=industry_df["win_rate"].apply(lambda x: f"{x*100:.0f}%"),
            )
            fig2.update_layout(
                showlegend=False,
                xaxis_title="Win Rate",
                yaxis_title="",
                height=400,
                coloraxis_showscale=False,
                xaxis_tickformat=".0%",
            )
            st.plotly_chart(fig2, use_container_width=True)

    chart_col3, chart_col4 = st.columns(2)

    with chart_col3:
        # Stage analysis chart — funnel showing where deals are lost
        st.markdown("**Pipeline Stage Analysis**")
        stage_df = filtered_analyzer.get_stage_analysis()
        if len(stage_df) > 0:
            fig3 = go.Figure()
            fig3.add_trace(go.Bar(
                name="Won", x=stage_df["stage"], y=stage_df["won"],
                marker_color="#2ecc71", text=stage_df["won"], textposition="auto"
            ))
            fig3.add_trace(go.Bar(
                name="Lost", x=stage_df["stage"], y=stage_df["lost"],
                marker_color="#e74c3c", text=stage_df["lost"], textposition="auto"
            ))
            fig3.update_layout(
                barmode="stack",
                title="Deals by Stage and Outcome",
                xaxis_title="Pipeline Stage",
                yaxis_title="Number of Deals",
                height=400,
            )
            st.plotly_chart(fig3, use_container_width=True)

    with chart_col4:
        # Sales cycle distribution — box plot comparing won vs lost
        st.markdown("**Sales Cycle Distribution**")
        if len(filtered_df) > 0:
            fig4 = px.box(
                filtered_df,
                x="outcome",
                y="sales_cycle_days",
                color="outcome",
                color_discrete_map={"Won": "#2ecc71", "Lost": "#e74c3c"},
                title="Sales Cycle Duration: Won vs. Lost",
            )
            fig4.update_layout(
                showlegend=False,
                xaxis_title="Outcome",
                yaxis_title="Days",
                height=400,
            )
            st.plotly_chart(fig4, use_container_width=True)

    # TF-IDF analysis section — what language distinguishes won from lost deals
    st.markdown("---")
    st.subheader("NLP Term Analysis")
    st.markdown("Top terms extracted from deal notes using TF-IDF analysis. "
                "Higher scores mean a term is more distinctive and important in that segment.")

    nlp_col1, nlp_col2 = st.columns(2)

    with nlp_col1:
        st.markdown("**Top Terms in Won Deals**")
        won_terms = filtered_analyzer.get_top_tfidf_terms("won", 12)
        if won_terms:
            terms_df = pd.DataFrame(won_terms)
            fig5 = px.bar(
                terms_df,
                x="score",
                y="term",
                orientation="h",
                color_discrete_sequence=["#2ecc71"],
                title="Distinctive Terms — Won Deals",
            )
            fig5.update_layout(height=400, yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(fig5, use_container_width=True)

    with nlp_col2:
        st.markdown("**Top Terms in Lost Deals**")
        lost_terms = filtered_analyzer.get_top_tfidf_terms("lost", 12)
        if lost_terms:
            terms_df = pd.DataFrame(lost_terms)
            fig6 = px.bar(
                terms_df,
                x="score",
                y="term",
                orientation="h",
                color_discrete_sequence=["#e74c3c"],
                title="Distinctive Terms — Lost Deals",
            )
            fig6.update_layout(height=400, yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(fig6, use_container_width=True)


# ---------------------------------------------------------------------------
# Tab 3: Loss Autopsy
# ---------------------------------------------------------------------------
with tab3:
    st.header("Loss Autopsy")
    st.markdown(
        "Input details about a lost deal and find the most similar historical losses. "
        "Understand what went wrong and what could have been done differently."
    )

    st.markdown("---")

    # Input form for the lost deal being analyzed
    autopsy_col1, autopsy_col2 = st.columns([1, 1])

    with autopsy_col1:
        st.subheader("Describe the Lost Deal")
        deal_notes_input = st.text_area(
            "Deal Notes",
            height=150,
            placeholder=(
                "Example: Lost to a competitor after reaching the proposal stage. "
                "The client was concerned about our pricing relative to the incumbent "
                "vendor. We had a good champion in marketing but couldn't get access "
                "to the C-suite for executive sponsorship."
            ),
            help="Describe what happened in 2-3 sentences. The NLP engine will match this "
                 "against historical deals to find similar patterns."
        )

        autopsy_industry = st.selectbox(
            "Industry (optional context)",
            options=["All Industries"] + industries,
            help="Narrow the search to a specific vertical"
        )

        num_similar = st.slider(
            "Number of Similar Deals to Show",
            min_value=3,
            max_value=10,
            value=5,
        )

        run_autopsy = st.button("🔎 Run Loss Autopsy", type="primary", use_container_width=True)

    with autopsy_col2:
        st.subheader("How It Works")
        st.markdown("""
        1. **You describe the deal** — Enter the key details of what happened in natural language.
        2. **NLP matching** — The engine converts your notes into a TF-IDF vector and measures
           cosine similarity against all historical lost deals.
        3. **Similar losses surface** — The most similar past losses are displayed with their
           full context, so you can spot patterns.
        4. **Actionable lessons** — Each similar deal includes what factors were present (champion,
           exec sponsor, competitor) so you can see what was missing.
        """)

    if run_autopsy and deal_notes_input:
        st.markdown("---")
        st.subheader("Most Similar Historical Losses")

        # Run similarity matching against lost deals
        similar_deals = analyzer.find_similar_deals(
            deal_notes=deal_notes_input,
            outcome_filter="Lost",
            n=num_similar
        )

        if len(similar_deals) > 0:
            # Filter by industry if specified
            if autopsy_industry != "All Industries":
                industry_matches = similar_deals[similar_deals["industry"] == autopsy_industry]
                if len(industry_matches) > 0:
                    similar_deals = industry_matches

            for idx, (_, deal) in enumerate(similar_deals.iterrows()):
                similarity_pct = deal["similarity"] * 100
                with st.expander(
                    f"**{deal['company']}** — {deal['industry']} — "
                    f"${deal['deal_value']:,.0f} — "
                    f"Similarity: {similarity_pct:.0f}%",
                    expanded=(idx == 0)  # Auto-expand the top match
                ):
                    # Deal metadata in columns
                    d_col1, d_col2, d_col3, d_col4 = st.columns(4)
                    with d_col1:
                        st.metric("Deal Value", f"${deal['deal_value']:,.0f}")
                    with d_col2:
                        st.metric("Stage Lost", deal["stage_reached"])
                    with d_col3:
                        st.metric("Cycle Days", f"{deal['sales_cycle_days']}")
                    with d_col4:
                        st.metric("Similarity", f"{similarity_pct:.0f}%")

                    # Factor analysis — what was present/missing in this deal
                    factor_cols = st.columns(3)
                    with factor_cols[0]:
                        champ = "✅ Yes" if deal["champion_identified"] else "❌ No"
                        st.markdown(f"**Champion:** {champ}")
                    with factor_cols[1]:
                        exec_s = "✅ Yes" if deal["exec_sponsor"] else "❌ No"
                        st.markdown(f"**Exec Sponsor:** {exec_s}")
                    with factor_cols[2]:
                        comp = "⚠️ Yes" if deal["competitor_present"] else "✅ No"
                        st.markdown(f"**Competitor:** {comp}")

                    # Full deal notes
                    st.markdown("**Deal Notes:**")
                    st.info(deal["deal_notes"])

            # Aggregate pattern analysis across similar losses
            st.markdown("---")
            st.subheader("Common Patterns Across Similar Losses")

            pattern_col1, pattern_col2, pattern_col3 = st.columns(3)
            with pattern_col1:
                champ_rate = similar_deals["champion_identified"].mean() * 100
                st.metric("Had Champion", f"{champ_rate:.0f}%",
                          delta=f"{'Below' if champ_rate < 50 else 'Above'} 50% threshold")
            with pattern_col2:
                exec_rate = similar_deals["exec_sponsor"].mean() * 100
                st.metric("Had Exec Sponsor", f"{exec_rate:.0f}%",
                          delta=f"{'Below' if exec_rate < 40 else 'Above'} 40% threshold")
            with pattern_col3:
                comp_rate = similar_deals["competitor_present"].mean() * 100
                st.metric("Had Competitor", f"{comp_rate:.0f}%")

            # Recommendations based on patterns
            st.markdown("**What Could Have Been Done Differently:**")
            recommendations = []
            if champ_rate < 50:
                recommendations.append(
                    "Most similar losses lacked a champion. "
                    "Invest more time in identifying and cultivating an internal advocate early."
                )
            if exec_rate < 40:
                recommendations.append(
                    "Executive sponsorship was absent in most similar losses. "
                    "Develop a strategy to engage C-level stakeholders before the proposal stage."
                )
            if comp_rate > 60:
                recommendations.append(
                    "Competitors were present in the majority of similar losses. "
                    "Deploy competitive battle cards and differentiate earlier in the sales process."
                )
            avg_cycle = similar_deals["sales_cycle_days"].mean()
            recommendations.append(
                f"Average cycle for similar losses was {avg_cycle:.0f} days. "
                f"Consider setting a 'deal health' alert if opportunities exceed this duration without advancing."
            )

            for rec in recommendations:
                st.markdown(f"- {rec}")

        else:
            st.warning("No similar deals found. Try providing more detail in the deal notes.")

    elif run_autopsy:
        st.warning("Please enter deal notes to run the autopsy.")


# ---------------------------------------------------------------------------
# Tab 4: Win Playbook
# ---------------------------------------------------------------------------
with tab4:
    st.header("Win Playbook")
    st.markdown(
        "Auto-generated playbook derived from patterns in winning deals. "
        "Use this as a coaching tool and deal review checklist."
    )

    # Generate the playbook from the full dataset (not filtered, for robustness)
    playbook = insight_gen.generate_win_playbook()

    st.markdown("---")

    # Section 1: Ideal Deal Profile
    st.subheader("🎯 Ideal Deal Profile")
    st.markdown("Characteristics of deals most likely to close based on historical patterns.")

    profile = playbook["profile"]
    prof_col1, prof_col2, prof_col3 = st.columns(3)
    with prof_col1:
        st.metric("Avg Winning Deal Value", f"${profile['avg_winning_deal_value']:,.0f}")
    with prof_col2:
        st.metric("Median Winning Cycle", f"{profile['median_winning_cycle_days']:.0f} days")
    with prof_col3:
        st.metric("Top Industries", ", ".join(profile["top_industries"][:2]) if profile["top_industries"] else "N/A")

    # Champion and exec sponsor indicators
    prof_col4, prof_col5 = st.columns(2)
    with prof_col4:
        champ_icon = "✅" if profile["champion"] else "⚠️"
        st.markdown(f"**Champion Identified:** {champ_icon} "
                    f"{'High correlation with wins' if profile['champion'] else 'Not strongly correlated'}")
    with prof_col5:
        exec_icon = "✅" if profile["exec_sponsor"] else "⚠️"
        st.markdown(f"**Exec Sponsor Present:** {exec_icon} "
                    f"{'High correlation with wins' if profile['exec_sponsor'] else 'Not strongly correlated'}")

    st.markdown("---")

    # Section 2: Stage-by-Stage Playbook
    st.subheader("📋 Stage-by-Stage Actions")
    st.markdown("Specific behaviors correlated with winning at each pipeline stage.")

    for stage_info in playbook["behaviors"]:
        with st.expander(f"**{stage_info['stage']}**", expanded=True):
            for action in stage_info["actions"]:
                st.markdown(f"- {action}")

    st.markdown("---")

    # Section 3: Target Metrics
    st.subheader("📈 Target Metrics")
    st.markdown("Benchmarks derived from winning deal patterns.")

    metrics = playbook["metrics"]
    met_col1, met_col2, met_col3, met_col4, met_col5 = st.columns(5)
    with met_col1:
        st.metric("Target Win Rate", f"{metrics['target_win_rate']}%")
    with met_col2:
        st.metric("Target Cycle", f"{metrics['target_cycle_days']} days")
    with met_col3:
        st.metric("Champion Rate", metrics["champion_identification_rate"])
    with met_col4:
        st.metric("Exec Sponsor Rate", metrics["exec_sponsor_rate"])
    with met_col5:
        st.metric("Avg Deal Value", metrics["avg_deal_value"])

    st.markdown("---")

    # Section 4: Anti-Patterns
    st.subheader("🚫 Anti-Patterns to Avoid")
    st.markdown("Common patterns found in lost deals. Watch for these warning signs.")

    for anti in playbook["anti_patterns"]:
        st.warning(anti)

    st.markdown("---")

    # Export playbook as text
    st.subheader("📥 Export Playbook")
    playbook_text = "WIN PLAYBOOK — Auto-Generated from Deal Analysis\n"
    playbook_text += "=" * 60 + "\n\n"
    playbook_text += "IDEAL DEAL PROFILE\n"
    playbook_text += f"  Avg Winning Value: ${profile['avg_winning_deal_value']:,.0f}\n"
    playbook_text += f"  Median Cycle: {profile['median_winning_cycle_days']:.0f} days\n"
    playbook_text += f"  Top Industries: {', '.join(profile['top_industries'])}\n\n"

    playbook_text += "STAGE-BY-STAGE ACTIONS\n"
    for stage_info in playbook["behaviors"]:
        playbook_text += f"\n  {stage_info['stage']}:\n"
        for action in stage_info["actions"]:
            playbook_text += f"    - {action}\n"

    playbook_text += "\nTARGET METRICS\n"
    for k, v in metrics.items():
        playbook_text += f"  {k.replace('_', ' ').title()}: {v}\n"

    playbook_text += "\nANTI-PATTERNS\n"
    for anti in playbook["anti_patterns"]:
        playbook_text += f"  - {anti}\n"

    st.download_button(
        label="Download Playbook (.txt)",
        data=playbook_text,
        file_name="win_playbook.txt",
        mime="text/plain",
        use_container_width=True,
    )
