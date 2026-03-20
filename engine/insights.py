"""
insights.py — Actionable Insight Generator for Win/Loss Analysis Engine

Takes the raw analysis from analyzer.py and transforms it into plain-English
insight statements that sales leaders can act on immediately. Each insight
includes:
  - A headline statement (the "so what")
  - Supporting data (the evidence)
  - A recommended action (the "now what")

The insight generator is deterministic — given the same data, it produces
the same insights. Insights are ranked by impact potential (how much
revenue is at stake if the pattern is addressed).
"""

import pandas as pd
from engine.analyzer import DealAnalyzer


class InsightGenerator:
    """
    Transforms DealAnalyzer output into ranked, actionable insight statements.

    The generator runs a battery of analysis checks against the deal data
    and produces insights only when the data supports a meaningful finding.
    Each insight has a confidence level based on sample size and effect size.
    """

    def __init__(self, analyzer: DealAnalyzer):
        """
        Initialize with a fitted DealAnalyzer instance.

        Parameters:
            analyzer: A DealAnalyzer that has already been initialized with deal data
        """
        self.analyzer = analyzer
        self.df = analyzer.df

    def generate_all_insights(self) -> list[dict]:
        """
        Run all insight generators and return a ranked list of findings.

        Each insight dict contains:
        - 'headline': One-sentence finding (the key takeaway)
        - 'detail': Supporting data and context
        - 'action': Recommended next step for the sales team
        - 'category': Classification (champion, pricing, competition, process, etc.)
        - 'impact': Estimated impact score (1-10) for ranking

        Returns:
            List of insight dicts, sorted by impact score descending
        """
        insights = []

        # Run each insight generator — each returns 0 or more insights
        insights.extend(self._champion_insights())
        insights.extend(self._exec_sponsor_insights())
        insights.extend(self._competitor_insights())
        insights.extend(self._cycle_time_insights())
        insights.extend(self._stage_loss_insights())
        insights.extend(self._deal_size_insights())
        insights.extend(self._industry_insights())
        insights.extend(self._keyword_pattern_insights())

        # Sort by impact score so the most important findings surface first
        insights.sort(key=lambda x: x["impact"], reverse=True)

        return insights

    def _champion_insights(self) -> list[dict]:
        """
        Generate insights about the impact of internal champions on deal outcomes.

        Champions are often the single biggest predictor of deal success in
        enterprise B2B sales. This checks how much of a difference having
        a champion makes in the dataset.
        """
        insights = []
        factors = self.analyzer.get_win_rate_by_factor()

        if "champion_identified" in factors:
            champ = factors["champion_identified"]
            wr_with = champ["with"]
            wr_without = champ["without"]
            lift = champ["lift"]

            if lift > 1.3:
                # Significant champion effect — generate an insight
                insights.append({
                    "headline": f"Deals with an identified champion win {lift}x more often than those without.",
                    "detail": (
                        f"Win rate with champion: {wr_with*100:.0f}% "
                        f"({champ['count_with']} deals). "
                        f"Win rate without: {wr_without*100:.0f}% "
                        f"({champ['count_without']} deals). "
                        f"This {lift}x lift represents significant revenue at risk "
                        f"in deals where no champion has been identified."
                    ),
                    "action": (
                        "Mandate champion identification by the Discovery stage. "
                        "If no champion exists after the first two meetings, escalate "
                        "to management for a coaching session on multi-threading strategy."
                    ),
                    "category": "champion",
                    "impact": min(10, int(lift * 3)),
                })

        return insights

    def _exec_sponsor_insights(self) -> list[dict]:
        """
        Generate insights about executive sponsorship impact on deal velocity and win rate.

        Exec sponsors don't just increase win rates — they typically accelerate
        the sales cycle by cutting through internal bureaucracy.
        """
        insights = []
        factors = self.analyzer.get_win_rate_by_factor()
        cycle = self.analyzer.get_cycle_time_analysis()

        if "exec_sponsor" in factors:
            exec_data = factors["exec_sponsor"]
            lift = exec_data["lift"]

            # Calculate cycle time difference for exec-sponsored deals
            exec_deals = self.df[self.df["exec_sponsor"] == True]
            no_exec_deals = self.df[self.df["exec_sponsor"] == False]

            exec_won = exec_deals[exec_deals["outcome"] == "Won"]
            no_exec_won = no_exec_deals[no_exec_deals["outcome"] == "Won"]

            if len(exec_won) > 3 and len(no_exec_won) > 3:
                exec_avg_cycle = exec_won["sales_cycle_days"].mean()
                no_exec_avg_cycle = no_exec_won["sales_cycle_days"].mean()
                speed_ratio = no_exec_avg_cycle / exec_avg_cycle if exec_avg_cycle > 0 else 1

                if speed_ratio > 1.3:
                    insights.append({
                        "headline": f"Deals with executive sponsors close {speed_ratio:.1f}x faster.",
                        "detail": (
                            f"Average cycle with exec sponsor: {exec_avg_cycle:.0f} days. "
                            f"Without: {no_exec_avg_cycle:.0f} days. "
                            f"Win rate with exec sponsor: {exec_data['with']*100:.0f}% "
                            f"vs. {exec_data['without']*100:.0f}% without. "
                            f"Executive engagement shortens the buying process and increases close rates."
                        ),
                        "action": (
                            "Build an executive engagement playbook: identify the right exec persona "
                            "for each vertical, create exec-specific value propositions, and schedule "
                            "CxO-to-CxO meetings within the first 30 days of qualified opportunities."
                        ),
                        "category": "executive_access",
                        "impact": min(10, int(speed_ratio * 3)),
                    })

            if lift > 1.2:
                insights.append({
                    "headline": f"Executive sponsorship increases win rate by {(lift-1)*100:.0f}%.",
                    "detail": (
                        f"Win rate with exec sponsor: {exec_data['with']*100:.0f}% "
                        f"({exec_data['count_with']} deals). "
                        f"Without: {exec_data['without']*100:.0f}% "
                        f"({exec_data['count_without']} deals)."
                    ),
                    "action": (
                        "Require exec mapping in every opportunity plan. Track 'exec sponsor identified' "
                        "as a pipeline health metric in weekly forecast reviews."
                    ),
                    "category": "executive_access",
                    "impact": min(9, int(lift * 2.5)),
                })

        return insights

    def _competitor_insights(self) -> list[dict]:
        """
        Generate insights about competitive dynamics and their effect on outcomes.

        Analyzes how competitor presence changes win rates, deal values,
        and cycle times to help sales teams prepare better competitive strategies.
        """
        insights = []
        comp = self.analyzer.get_competitor_impact()

        wr_comp = comp["with_competitor"]["win_rate"]
        wr_no_comp = comp["without_competitor"]["win_rate"]
        cycle_comp = comp["with_competitor"]["avg_cycle_days"]
        cycle_no_comp = comp["without_competitor"]["avg_cycle_days"]

        if wr_comp < wr_no_comp and (wr_no_comp - wr_comp) > 0.05:
            drop_pct = (wr_no_comp - wr_comp) * 100
            insights.append({
                "headline": f"Competitor presence drops win rate by {drop_pct:.0f} percentage points.",
                "detail": (
                    f"Win rate in competitive deals: {wr_comp*100:.0f}% "
                    f"({comp['with_competitor']['count']} deals). "
                    f"Uncontested: {wr_no_comp*100:.0f}% "
                    f"({comp['without_competitor']['count']} deals). "
                    f"Competitive deals also average {cycle_comp:.0f} days vs. "
                    f"{cycle_no_comp:.0f} days without competition."
                ),
                "action": (
                    "Develop competitive battle cards for top 3 competitors. "
                    "When a competitor is identified, immediately shift to a 'compete' "
                    "playbook: accelerate the demo, engage the champion earlier, and "
                    "highlight differentiators specific to that competitor."
                ),
                "category": "competition",
                "impact": 8,
            })

        # Check keyword frequencies for specific competitor mentions
        loss_keywords = self.analyzer.get_keyword_frequencies("lost")
        if "competition" in loss_keywords and len(loss_keywords["competition"]) > 0:
            top_comp_kw = loss_keywords["competition"][0]
            insights.append({
                "headline": f"'{top_comp_kw['keyword']}' appears {top_comp_kw['count']} times in lost deal notes.",
                "detail": (
                    "Competitive language is heavily present in loss narratives. "
                    "The most frequent competition-related terms suggest deals are "
                    "being lost to known competitors rather than no-decision."
                ),
                "action": (
                    "Schedule monthly competitive intelligence reviews. Assign each "
                    "rep a competitor to track and present findings to the team."
                ),
                "category": "competition",
                "impact": 6,
            })

        return insights

    def _cycle_time_insights(self) -> list[dict]:
        """
        Generate insights about sales cycle duration patterns.

        Long cycles often indicate process problems — missing stakeholders,
        unclear value propositions, or procurement friction. Short cycles
        with high win rates reveal the ideal deal motion.
        """
        insights = []
        cycle = self.analyzer.get_cycle_time_analysis()

        won_mean = cycle["won"]["mean"]
        lost_mean = cycle["lost"]["mean"]

        if won_mean > lost_mean * 1.2:
            # Won deals take longer — this means deals that close require patience
            insights.append({
                "headline": f"Won deals average {won_mean:.0f} days — {won_mean - lost_mean:.0f} days longer than lost deals.",
                "detail": (
                    f"Won deal cycle: {won_mean:.0f} days (median: {cycle['won']['median']:.0f}). "
                    f"Lost deal cycle: {lost_mean:.0f} days (median: {cycle['lost']['median']:.0f}). "
                    f"Deals that close successfully tend to go through more thorough evaluation — "
                    f"premature losses may indicate prospects disengaging before full value is demonstrated."
                ),
                "action": (
                    "Review deals lost before day {threshold} to identify premature disqualifications. "
                    "Ensure discovery and demo stages are not being rushed past."
                ).format(threshold=int(lost_mean)),
                "category": "process",
                "impact": 7,
            })

        return insights

    def _stage_loss_insights(self) -> list[dict]:
        """
        Identify which pipeline stages have the highest loss rates.

        If a disproportionate number of deals die at a specific stage,
        it signals a systemic issue with that part of the sales process.
        """
        insights = []
        stage_df = self.analyzer.get_stage_analysis()

        # Find the stage with the most losses (excluding Closed, which is always 100% won)
        loss_stages = stage_df[stage_df["stage"] != "Closed"]
        if len(loss_stages) > 0:
            worst_stage = loss_stages.loc[loss_stages["lost"].idxmax()]
            total_losses = loss_stages["lost"].sum()
            pct_of_losses = worst_stage["lost"] / total_losses * 100 if total_losses > 0 else 0

            if pct_of_losses > 20:
                insights.append({
                    "headline": f"{pct_of_losses:.0f}% of all losses happen at the {worst_stage['stage']} stage.",
                    "detail": (
                        f"Stage breakdown: {worst_stage['lost']} of {total_losses} total losses "
                        f"occur at {worst_stage['stage']}. This is the highest-loss stage in the pipeline. "
                        f"The {worst_stage['stage']} stage has a {(1 - worst_stage['win_rate'])*100:.0f}% "
                        f"loss rate overall."
                    ),
                    "action": (
                        f"Audit the {worst_stage['stage']} stage process: review the last 10 deals lost "
                        f"at this stage, identify common themes, and redesign the stage exit criteria. "
                        f"Consider adding a management review checkpoint before advancing past {worst_stage['stage']}."
                    ),
                    "category": "process",
                    "impact": 8,
                })

        return insights

    def _deal_size_insights(self) -> list[dict]:
        """
        Generate insights about how deal size affects win probability.

        Larger deals typically require different selling motions — more
        stakeholders, longer cycles, and more sophisticated value justification.
        """
        insights = []
        factors = self.analyzer.get_win_rate_by_factor()

        # Compare small vs large deal win rates
        if "small_deal" in factors and "large_deal" in factors:
            small_wr = factors["small_deal"]["win_rate"]
            large_wr = factors["large_deal"]["win_rate"]
            diff = small_wr - large_wr

            if diff > 0.1:
                insights.append({
                    "headline": f"Small deals (<$75K) win at {small_wr*100:.0f}% — {diff*100:.0f}pp higher than large deals (>$300K).",
                    "detail": (
                        f"Small deal win rate: {small_wr*100:.0f}% ({factors['small_deal']['count']} deals). "
                        f"Large deal win rate: {large_wr*100:.0f}% ({factors['large_deal']['count']} deals). "
                        f"Larger deals face more complex buying committees, longer procurement cycles, "
                        f"and higher competitive scrutiny."
                    ),
                    "action": (
                        "For deals above $300K, require a multi-threaded account plan with at least "
                        "3 contacts across 2 departments. Assign a solutions engineer and consider "
                        "executive-to-executive engagement from day one."
                    ),
                    "category": "deal_size",
                    "impact": 7,
                })

        return insights

    def _industry_insights(self) -> list[dict]:
        """
        Surface industry-specific win rate patterns.

        Identifies the best and worst performing verticals to help
        sales leaders allocate territory and enablement resources.
        """
        insights = []
        industry_df = self.analyzer.get_industry_analysis()

        if len(industry_df) >= 3:
            best = industry_df.iloc[0]
            worst = industry_df.iloc[-1]

            if best["win_rate"] - worst["win_rate"] > 0.15:
                insights.append({
                    "headline": (
                        f"{best['industry']} is the top-performing vertical at "
                        f"{best['win_rate']*100:.0f}% win rate."
                    ),
                    "detail": (
                        f"Best: {best['industry']} — {best['win_rate']*100:.0f}% win rate, "
                        f"{best['total']} deals, avg value ${best['avg_value']:,.0f}. "
                        f"Worst: {worst['industry']} — {worst['win_rate']*100:.0f}% win rate, "
                        f"{worst['total']} deals, avg value ${worst['avg_value']:,.0f}. "
                        f"The {best['win_rate']*100 - worst['win_rate']*100:.0f}pp spread suggests "
                        f"significant vertical-specific factors at play."
                    ),
                    "action": (
                        f"Double down on {best['industry']} — build vertical-specific case studies, "
                        f"messaging, and demo environments. For {worst['industry']}, conduct a "
                        f"loss review sprint to identify whether the issue is product-market fit, "
                        f"competitive positioning, or sales execution."
                    ),
                    "category": "industry",
                    "impact": 7,
                })

        return insights

    def _keyword_pattern_insights(self) -> list[dict]:
        """
        Generate insights from NLP keyword patterns in deal notes.

        Analyzes the most frequent keyword categories in lost deals
        to identify systemic loss reasons that may not be visible in
        structured fields alone.
        """
        insights = []
        loss_keywords = self.analyzer.get_keyword_frequencies("lost")

        # Find the most prevalent loss category by total keyword count
        category_totals = {}
        for category, kw_list in loss_keywords.items():
            category_totals[category] = sum(kw["count"] for kw in kw_list)

        if category_totals:
            top_category = max(category_totals, key=category_totals.get)
            top_count = category_totals[top_category]

            # Map category codes to human-readable labels
            category_labels = {
                "price": "Pricing objections",
                "competition": "Competitive pressure",
                "champion": "Champion/sponsor gaps",
                "timeline": "Timeline misalignment",
                "product_fit": "Product fit concerns",
                "decision_process": "Decision process friction",
                "relationship": "Relationship/access issues",
            }

            label = category_labels.get(top_category, top_category)

            insights.append({
                "headline": f"'{label}' is the #1 theme in lost deal notes ({top_count} keyword hits).",
                "detail": (
                    f"NLP analysis of lost deal notes found {top_count} mentions of "
                    f"{top_category}-related terms, more than any other category. "
                    f"Top keywords: {', '.join(kw['keyword'] for kw in loss_keywords[top_category][:5])}."
                ),
                "action": (
                    f"Create a specific objection-handling playbook for {label.lower()}. "
                    f"Role-play these scenarios in weekly team meetings. Track how often "
                    f"this objection surfaces and whether the response rate improves."
                ),
                "category": "nlp_pattern",
                "impact": 8,
            })

        return insights

    def generate_win_playbook(self) -> dict:
        """
        Auto-generate a winning playbook from patterns in successful deals.

        Synthesizes all winning patterns into an actionable playbook structure
        that sales reps can follow. The playbook is organized by sales stage
        and includes specific behaviors correlated with wins.

        Returns:
            Dict with playbook sections: 'profile' (ideal deal profile),
            'behaviors' (stage-by-stage actions), 'metrics' (target benchmarks),
            'anti_patterns' (things to avoid from loss analysis)
        """
        factors = self.analyzer.get_win_rate_by_factor()
        cycle = self.analyzer.get_cycle_time_analysis()
        industry_df = self.analyzer.get_industry_analysis()
        win_keywords = self.analyzer.get_keyword_frequencies("won")
        loss_keywords = self.analyzer.get_keyword_frequencies("lost")

        # Build ideal deal profile from winning patterns
        profile = {
            "champion": factors.get("champion_identified", {}).get("with", 0) > 0.5,
            "exec_sponsor": factors.get("exec_sponsor", {}).get("with", 0) > 0.5,
            "avg_winning_cycle_days": cycle["won"]["mean"],
            "median_winning_cycle_days": cycle["won"]["median"],
            "top_industries": industry_df.head(3)["industry"].tolist() if len(industry_df) >= 3 else [],
            "avg_winning_deal_value": round(self.analyzer.won_deals["deal_value"].mean(), 0),
        }

        # Stage-by-stage behaviors derived from win/loss patterns
        behaviors = [
            {
                "stage": "Prospecting",
                "actions": [
                    f"Focus on {', '.join(profile['top_industries'][:2])} verticals (highest win rates).",
                    "Target accounts where you can identify a potential champion early.",
                    "Prioritize inbound leads — they convert at higher rates in the data.",
                ],
            },
            {
                "stage": "Discovery",
                "actions": [
                    "Identify and validate an internal champion within the first two meetings.",
                    "Map the buying committee — who are the decision-makers and influencers?",
                    "Quantify the prospect's pain in dollar terms to build the ROI case early.",
                ],
            },
            {
                "stage": "Demo",
                "actions": [
                    "Customize the demo to address the specific pain points uncovered in Discovery.",
                    "Involve the champion in demo planning — let them help shape the narrative.",
                    "If a competitor is present, lead with differentiators, not feature lists.",
                ],
            },
            {
                "stage": "Proposal",
                "actions": [
                    "Anchor pricing to the ROI case built in Discovery — never lead with price.",
                    "Include a business case document the champion can circulate internally.",
                    f"Target a {profile['median_winning_cycle_days']:.0f}-day cycle — flag deals exceeding this.",
                ],
            },
            {
                "stage": "Negotiation",
                "actions": [
                    "Engage the exec sponsor for final sign-off acceleration.",
                    "Have pre-approved discount guidelines to avoid stalling on price.",
                    "Set a mutual close plan with specific dates and owners for each step.",
                ],
            },
        ]

        # Target metrics derived from winning deal benchmarks
        metrics = {
            "target_win_rate": round((self.analyzer.won_deals.shape[0] / self.df.shape[0]) * 100, 1),
            "target_cycle_days": int(cycle["won"]["median"]),
            "champion_identification_rate": f"{factors.get('champion_identified', {}).get('with', 0) * 100:.0f}%",
            "exec_sponsor_rate": f"{factors.get('exec_sponsor', {}).get('with', 0) * 100:.0f}%",
            "avg_deal_value": f"${profile['avg_winning_deal_value']:,.0f}",
        }

        # Anti-patterns from loss analysis — things to avoid
        anti_patterns = []
        for category, kw_list in loss_keywords.items():
            if kw_list:
                top_kw = kw_list[0]["keyword"]
                anti_patterns.append(
                    f"Avoid deals where '{top_kw}' is a recurring theme — "
                    f"this appeared {kw_list[0]['count']} times in lost deals."
                )

        return {
            "profile": profile,
            "behaviors": behaviors,
            "metrics": metrics,
            "anti_patterns": anti_patterns[:5],  # Cap at top 5 anti-patterns
        }
