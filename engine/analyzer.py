"""
analyzer.py — NLP Analysis Engine for Win/Loss Deal Data

Uses TF-IDF vectorization and keyword extraction to identify patterns
in deal notes. Analyzes text across won/lost segments to surface:
  - Common loss reasons (what language appears in lost deals)
  - Win factors (what language appears in won deals)
  - Stage-specific patterns (what signals appear at each pipeline stage)
  - Competitor impact (how competitor presence affects outcomes and language)

The engine operates on pandas DataFrames and returns structured dictionaries
that the Streamlit app and insights module can consume directly.
"""

import re
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from collections import Counter


# ---------------------------------------------------------------------------
# Keyword dictionaries — domain-specific terms that carry signal in deal notes.
# These are curated from common B2B sales vocabulary and map to categories
# that sales leaders care about when reviewing deal outcomes.
# ---------------------------------------------------------------------------

LOSS_KEYWORDS = {
    "price": ["price", "pricing", "cost", "expensive", "budget", "floor", "discount", "cheaper", "lower-cost"],
    "competition": ["competitor", "competing", "incumbent", "alternative", "beat", "chose", "vendor"],
    "champion": ["champion", "advocate", "sponsor", "internal", "influence", "push"],
    "timeline": ["timeline", "deadline", "implementation", "onboarding", "slow", "fast", "delay"],
    "product_fit": ["integration", "feature", "complex", "capabilities", "requirements", "support", "gap"],
    "decision_process": ["committee", "consensus", "procurement", "leadership", "change", "freeze", "reallocated"],
    "relationship": ["relationship", "prior", "existing", "trust", "dark", "ghost", "unresponsive"],
}

WIN_KEYWORDS = {
    "value_demonstrated": ["roi", "improvement", "lift", "reduction", "efficiency", "roas", "value"],
    "champion_support": ["champion", "advocated", "pushed", "championed", "internal advocate", "sponsor"],
    "executive_access": ["executive", "ceo", "cro", "cfo", "c-suite", "svp", "vp", "board"],
    "speed": ["quickly", "fast", "ahead of schedule", "smooth", "straightforward", "minimal"],
    "differentiation": ["differentiator", "deciding factor", "unique", "best", "strongest"],
    "pilot_success": ["pilot", "expanded", "demonstrated", "proof", "trial"],
}


class DealAnalyzer:
    """
    Core NLP analysis engine that processes deal notes to extract patterns.

    Architecture:
    - TF-IDF vectorizer converts deal notes into numerical feature vectors
    - Keyword extraction identifies domain-specific terms in each segment
    - Statistical comparisons between won/lost segments surface differentiators
    - All methods return structured dicts for easy consumption by the UI layer
    """

    def __init__(self, df: pd.DataFrame):
        """
        Initialize the analyzer with a deals DataFrame.

        Parameters:
            df: DataFrame with columns including 'deal_notes', 'outcome',
                'stage_reached', 'competitor_present', 'champion_identified',
                'exec_sponsor', 'deal_value', 'sales_cycle_days'
        """
        self.df = df.copy()

        # Split into won/lost segments for comparative analysis
        self.won_deals = self.df[self.df["outcome"] == "Won"]
        self.lost_deals = self.df[self.df["outcome"] == "Lost"]

        # Fit TF-IDF vectorizer on all deal notes for consistent vocabulary
        # Using bigrams (1,2) to capture phrases like "price objection" or "exec sponsor"
        self.tfidf = TfidfVectorizer(
            max_features=500,          # Limit vocabulary to top 500 terms
            stop_words="english",       # Remove common English stopwords
            ngram_range=(1, 2),         # Unigrams and bigrams
            min_df=2,                   # Term must appear in at least 2 documents
            max_df=0.85,                # Ignore terms in >85% of documents (too common)
        )

        # Fit on all notes, then transform each segment separately
        self.tfidf.fit(self.df["deal_notes"].fillna(""))
        self.won_tfidf = self.tfidf.transform(self.won_deals["deal_notes"].fillna(""))
        self.lost_tfidf = self.tfidf.transform(self.lost_deals["deal_notes"].fillna(""))

    def get_top_tfidf_terms(self, segment: str = "lost", n: int = 15) -> list[dict]:
        """
        Extract the top N TF-IDF terms for a given segment (won or lost).

        This reveals which words/phrases are most distinctive and important
        in the notes of won vs. lost deals. High TF-IDF means a term is
        frequent in that segment but relatively rare overall.

        Parameters:
            segment: "won" or "lost" — which deal segment to analyze
            n: Number of top terms to return

        Returns:
            List of dicts with 'term' and 'score' keys, sorted by score desc
        """
        if segment == "won":
            tfidf_matrix = self.won_tfidf
        else:
            tfidf_matrix = self.lost_tfidf

        # Average TF-IDF score for each term across all documents in the segment
        # This gives us the most important terms for the segment as a whole
        feature_names = self.tfidf.get_feature_names_out()
        avg_scores = np.asarray(tfidf_matrix.mean(axis=0)).flatten()

        # Get top N indices sorted by average TF-IDF score
        top_indices = avg_scores.argsort()[-n:][::-1]

        return [
            {"term": feature_names[i], "score": round(float(avg_scores[i]), 4)}
            for i in top_indices
            if avg_scores[i] > 0  # Only include terms with non-zero scores
        ]

    def get_keyword_frequencies(self, segment: str = "lost") -> dict[str, list[dict]]:
        """
        Count occurrences of domain-specific keywords in deal notes by category.

        Unlike TF-IDF (which is data-driven), this uses curated keyword lists
        to map terms to business-meaningful categories like "price objection"
        or "champion support". This gives sales leaders language they recognize.

        Parameters:
            segment: "won" or "lost" — which deal segment to scan

        Returns:
            Dict mapping category names to lists of {keyword, count} dicts
        """
        if segment == "won":
            notes = " ".join(self.won_deals["deal_notes"].fillna("").str.lower())
            keyword_dict = WIN_KEYWORDS
        else:
            notes = " ".join(self.lost_deals["deal_notes"].fillna("").str.lower())
            keyword_dict = LOSS_KEYWORDS

        results = {}
        for category, keywords in keyword_dict.items():
            category_counts = []
            for kw in keywords:
                # Count occurrences of each keyword in the combined notes text
                count = len(re.findall(r'\b' + re.escape(kw) + r'\b', notes, re.IGNORECASE))
                if count > 0:
                    category_counts.append({"keyword": kw, "count": count})
            # Sort by count descending within each category
            category_counts.sort(key=lambda x: x["count"], reverse=True)
            results[category] = category_counts

        return results

    def get_win_rate_by_factor(self) -> dict[str, dict]:
        """
        Calculate win rates segmented by key deal factors.

        This is the core quantitative analysis — it shows how each factor
        (champion, exec sponsor, competitor, deal size, cycle length)
        correlates with win/loss outcomes. These stats power the insight
        statements like "Deals with exec sponsors close 2.4x faster."

        Returns:
            Dict with factor names as keys, each containing:
            - 'with': win rate when factor is present
            - 'without': win rate when factor is absent
            - 'lift': multiplicative lift (with / without)
            - 'count_with': number of deals with factor
            - 'count_without': number of deals without factor
        """
        results = {}

        # Boolean factors — champion, exec sponsor, competitor
        for factor in ["champion_identified", "exec_sponsor", "competitor_present"]:
            with_factor = self.df[self.df[factor] == True]
            without_factor = self.df[self.df[factor] == False]

            wr_with = (with_factor["outcome"] == "Won").mean() if len(with_factor) > 0 else 0
            wr_without = (without_factor["outcome"] == "Won").mean() if len(without_factor) > 0 else 0

            results[factor] = {
                "with": round(wr_with, 3),
                "without": round(wr_without, 3),
                "lift": round(wr_with / wr_without, 2) if wr_without > 0 else 0,
                "count_with": len(with_factor),
                "count_without": len(without_factor),
            }

        # Deal size buckets — small (<$75K), mid ($75K-$300K), large (>$300K)
        size_buckets = {
            "small_deal": self.df[self.df["deal_value"] < 75000],
            "mid_deal": self.df[(self.df["deal_value"] >= 75000) & (self.df["deal_value"] < 300000)],
            "large_deal": self.df[self.df["deal_value"] >= 300000],
        }
        for label, bucket in size_buckets.items():
            if len(bucket) > 0:
                wr = (bucket["outcome"] == "Won").mean()
                results[label] = {
                    "win_rate": round(wr, 3),
                    "count": len(bucket),
                    "avg_value": round(bucket["deal_value"].mean(), 0),
                }

        return results

    def get_stage_analysis(self) -> pd.DataFrame:
        """
        Analyze outcomes by the furthest pipeline stage reached.

        Shows where in the pipeline deals are being lost, which helps
        sales leaders identify process gaps. For example, if many deals
        are lost at the Proposal stage, it may indicate pricing or
        packaging issues.

        Returns:
            DataFrame with columns: stage, total, won, lost, win_rate
        """
        stage_order = ["Prospecting", "Discovery", "Demo", "Proposal", "Negotiation", "Closed"]
        stage_stats = []

        for stage in stage_order:
            stage_deals = self.df[self.df["stage_reached"] == stage]
            if len(stage_deals) == 0:
                continue
            won = (stage_deals["outcome"] == "Won").sum()
            lost = (stage_deals["outcome"] == "Lost").sum()
            total = len(stage_deals)
            stage_stats.append({
                "stage": stage,
                "total": total,
                "won": won,
                "lost": lost,
                "win_rate": round(won / total, 3) if total > 0 else 0,
            })

        return pd.DataFrame(stage_stats)

    def get_competitor_impact(self) -> dict:
        """
        Analyze how competitor presence affects deal outcomes across dimensions.

        Compares deals with and without competitors on: win rate, average deal
        value, average sales cycle length, and stage distribution. This helps
        sales leaders understand competitive dynamics and adjust strategy.

        Returns:
            Dict with 'with_competitor' and 'without_competitor' sub-dicts,
            each containing win_rate, avg_value, avg_cycle_days, count
        """
        comp = self.df[self.df["competitor_present"] == True]
        no_comp = self.df[self.df["competitor_present"] == False]

        return {
            "with_competitor": {
                "win_rate": round((comp["outcome"] == "Won").mean(), 3) if len(comp) > 0 else 0,
                "avg_value": round(comp["deal_value"].mean(), 0) if len(comp) > 0 else 0,
                "avg_cycle_days": round(comp["sales_cycle_days"].mean(), 1) if len(comp) > 0 else 0,
                "count": len(comp),
            },
            "without_competitor": {
                "win_rate": round((no_comp["outcome"] == "Won").mean(), 3) if len(no_comp) > 0 else 0,
                "avg_value": round(no_comp["deal_value"].mean(), 0) if len(no_comp) > 0 else 0,
                "avg_cycle_days": round(no_comp["sales_cycle_days"].mean(), 1) if len(no_comp) > 0 else 0,
                "count": len(no_comp),
            },
        }

    def get_cycle_time_analysis(self) -> dict:
        """
        Compare sales cycle duration between won and lost deals.

        Faster cycles often correlate with stronger champions and exec sponsors.
        This analysis helps set realistic timeline expectations and identify
        deals that are "stuck" relative to the average.

        Returns:
            Dict with won/lost cycle time stats (mean, median, std, min, max)
        """
        won_cycles = self.won_deals["sales_cycle_days"]
        lost_cycles = self.lost_deals["sales_cycle_days"]

        return {
            "won": {
                "mean": round(won_cycles.mean(), 1),
                "median": round(won_cycles.median(), 1),
                "std": round(won_cycles.std(), 1),
                "min": int(won_cycles.min()),
                "max": int(won_cycles.max()),
            },
            "lost": {
                "mean": round(lost_cycles.mean(), 1),
                "median": round(lost_cycles.median(), 1),
                "std": round(lost_cycles.std(), 1),
                "min": int(lost_cycles.min()),
                "max": int(lost_cycles.max()),
            },
        }

    def find_similar_deals(self, deal_notes: str, outcome_filter: str = "Lost",
                           n: int = 5) -> pd.DataFrame:
        """
        Find the N most similar historical deals to a given deal description.

        Uses cosine similarity on TF-IDF vectors to match the input text
        against all deals in the filtered segment. This powers the "Loss
        Autopsy" feature — given a lost deal, find similar historical losses
        to see what patterns emerge and what could have been done differently.

        Parameters:
            deal_notes: Free-text description of the deal to match against
            outcome_filter: "Won" or "Lost" — which segment to search
            n: Number of similar deals to return

        Returns:
            DataFrame of the N most similar deals with a 'similarity' column
        """
        from sklearn.metrics.pairwise import cosine_similarity

        # Transform the input notes using the fitted vectorizer
        input_vector = self.tfidf.transform([deal_notes])

        # Get the appropriate segment
        if outcome_filter == "Lost":
            segment_df = self.lost_deals.copy()
            segment_matrix = self.lost_tfidf
        else:
            segment_df = self.won_deals.copy()
            segment_matrix = self.won_tfidf

        if len(segment_df) == 0:
            return pd.DataFrame()

        # Compute cosine similarity between input and all deals in segment
        similarities = cosine_similarity(input_vector, segment_matrix).flatten()

        # Add similarity scores to the segment DataFrame
        segment_df = segment_df.copy()
        segment_df["similarity"] = similarities

        # Return top N most similar deals, sorted by similarity descending
        return segment_df.nlargest(n, "similarity")[
            ["deal_id", "company", "industry", "deal_value", "stage_reached",
             "sales_cycle_days", "competitor_present", "champion_identified",
             "exec_sponsor", "deal_notes", "similarity"]
        ]

    def get_industry_analysis(self) -> pd.DataFrame:
        """
        Break down win rates and deal characteristics by industry vertical.

        Helps sales leaders understand which verticals are most winnable
        and where to focus pipeline-building efforts.

        Returns:
            DataFrame with columns: industry, total, won, lost, win_rate,
            avg_value, avg_cycle_days
        """
        industry_stats = []
        for industry in sorted(self.df["industry"].unique()):
            ind_deals = self.df[self.df["industry"] == industry]
            won = (ind_deals["outcome"] == "Won").sum()
            lost = (ind_deals["outcome"] == "Lost").sum()
            total = len(ind_deals)
            industry_stats.append({
                "industry": industry,
                "total": total,
                "won": won,
                "lost": lost,
                "win_rate": round(won / total, 3) if total > 0 else 0,
                "avg_value": round(ind_deals["deal_value"].mean(), 0),
                "avg_cycle_days": round(ind_deals["sales_cycle_days"].mean(), 1),
            })

        return pd.DataFrame(industry_stats).sort_values("win_rate", ascending=False)
