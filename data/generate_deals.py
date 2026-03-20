"""
generate_deals.py — Synthetic Deal Data Generator for Win/Loss Analysis Engine

Generates 150 realistic B2B deal records with structured fields and free-text
deal notes that contain natural language descriptions of what happened during
each sales engagement. The notes include signals that the NLP engine can later
extract: competitor mentions, objection types, champion/sponsor dynamics,
timeline pressure, and pricing friction.

Output: data/deals.csv (150 rows, 12 columns)
"""

import os
import random
import csv
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# Configuration — seed for reproducibility
# ---------------------------------------------------------------------------
random.seed(42)

# ---------------------------------------------------------------------------
# Domain data — companies, industries, and narrative building blocks
# These lists power the combinatorial generation of realistic deal scenarios.
# ---------------------------------------------------------------------------

COMPANIES = [
    "Apex Media Group", "BrightWave Digital", "Cascade Networks", "DataSphere Inc",
    "EchoPoint Analytics", "FusionScale", "GreenLight Media", "HorizonTech",
    "InsightStream", "JetBridge Solutions", "Kinetic Platforms", "LunarAds",
    "MetricEdge", "NovaStar Media", "OmniReach", "PivotPoint Digital",
    "QuantumLeap Media", "RedShift Analytics", "SkyVault Technologies",
    "TrueNorth Digital", "UltraVision Media", "VelocityAd", "WaveSync",
    "XcelRate Digital", "ZenithView Media", "AlphaStream", "BetaPulse",
    "CrestLine Media", "DeltaForce Digital", "EverGreen Platforms",
    "Falcon Media", "GoldRush AdTech", "Harbinger Digital", "IronClad Media",
    "JadeWing Solutions", "KryptonAds", "LightPath Media", "MaverickTech",
    "NexGen Platforms", "OrionStar Digital", "PeakView Analytics",
    "QuartzMedia", "RippleTech", "SilverLine Digital", "TitanReach",
    "UnityAds", "ViperMedia", "WhiteOak Digital", "XenonPulse", "YieldMax Media"
]

INDUSTRIES = [
    "Media & Entertainment", "Sports & Live Events", "Financial Services",
    "Healthcare & Pharma", "Retail & CPG", "Technology & SaaS",
    "Automotive", "Travel & Hospitality"
]

# Stages in the sales pipeline — each deal reaches at least one stage
STAGES = [
    "Prospecting", "Discovery", "Demo", "Proposal", "Negotiation", "Closed"
]

# ---------------------------------------------------------------------------
# Note templates — parameterized strings that read like real CRM notes.
# Each template encodes different win/loss signals for NLP extraction.
# ---------------------------------------------------------------------------

# Templates for WON deals — each contains positive signals
WIN_TEMPLATES = [
    "Strong engagement from {role} at {company}. {champion_note} "
    "The team saw clear value in our {value_prop} capabilities. "
    "Closed after {detail} with minimal pushback on pricing.",

    "Deal progressed smoothly through {stages_reached} stages. "
    "{exec_note} Decision was made quickly once we demonstrated "
    "ROI projections showing {roi_pct}% improvement. {competitive_note}",

    "{company} was evaluating solutions for their {use_case} initiative. "
    "Our {differentiator} was the deciding factor. {champion_note} "
    "Final contract signed after {negotiation_detail}.",

    "Inbound lead from {company} looking to solve {pain_point}. "
    "{exec_note} We aligned our proposal with their Q{quarter} budget cycle "
    "and {champion_note} The deal closed {speed_note}.",

    "Long-standing relationship with {company} paid off. {champion_note} "
    "They expanded from their pilot program after seeing {metric_result}. "
    "{exec_note} Straightforward negotiation on terms.",
]

# Templates for LOST deals — each contains loss signals
LOSS_TEMPLATES = [
    "Engaged with {company} through {stages_reached} stages but lost to {competitor}. "
    "{loss_reason} {champion_note} "
    "The deal stalled when {stall_reason}.",

    "{company} ultimately chose to go with an in-house solution. "
    "We had traction with {role} but {exec_note} "
    "{loss_reason} Price point was a significant concern at ${price_concern}K.",

    "Promising early conversations with {company} around their {use_case} needs. "
    "However, {loss_reason} {champion_note} "
    "They went dark after {dark_reason}.",

    "Lost deal at {company} after reaching {stage_lost} stage. {competitor_note} "
    "{loss_reason} Our timeline for implementation didn't align with their "
    "{timeline_issue} deadline.",

    "Multi-threaded opportunity at {company} that we couldn't close. "
    "{exec_note} {loss_reason} The evaluation committee favored "
    "{competitor_advantage}. {champion_note}",
]

# ---------------------------------------------------------------------------
# Parameterization pools — fill in the note template placeholders
# ---------------------------------------------------------------------------

ROLES = ["the VP of Marketing", "their Head of Digital", "the CMO",
         "the Director of Sales", "a Senior Manager", "the CRO",
         "the SVP of Revenue", "the Director of Partnerships"]

CHAMPION_YES = [
    "Our internal champion, the VP of Sales, pushed hard for us.",
    "Had a strong champion in their Director of Digital who advocated internally.",
    "The Head of Revenue Operations championed our solution through procurement.",
    "Our champion on the marketing team helped us navigate their buying process.",
    "An internal advocate in their analytics group built the business case for us.",
]

CHAMPION_NO = [
    "We never established a strong internal champion.",
    "Lacked a clear internal advocate to push the deal forward.",
    "No one inside the org was willing to sponsor the initiative.",
    "Our main contact didn't have enough influence to drive the decision.",
    "Without an internal champion, momentum stalled.",
]

EXEC_YES = [
    "Executive sponsor (CRO) was engaged from the start.",
    "The CEO personally joined the final presentation.",
    "Had executive-level buy-in from their SVP of Revenue.",
    "Their CFO validated the business case during our proposal stage.",
    "C-suite engagement accelerated the procurement process.",
]

EXEC_NO = [
    "Could never get above director level.",
    "No executive sponsor materialized despite multiple attempts.",
    "Leadership team was not involved in the evaluation.",
    "Failed to secure C-suite access — deal stayed at manager level.",
    "Exec team was focused on other priorities and never engaged.",
]

VALUE_PROPS = [
    "audience targeting", "real-time analytics", "cross-platform measurement",
    "programmatic automation", "first-party data integration",
    "attribution modeling", "predictive forecasting", "campaign optimization"
]

DIFFERENTIATORS = [
    "real-time reporting dashboard", "AI-powered segmentation engine",
    "cross-channel attribution model", "self-serve campaign builder",
    "white-glove onboarding process", "custom data integrations"
]

USE_CASES = [
    "digital transformation", "audience growth", "ad revenue optimization",
    "data monetization", "subscriber retention", "cross-platform measurement",
    "programmatic expansion", "brand safety compliance"
]

PAIN_POINTS = [
    "declining linear ratings", "fragmented audience data",
    "low campaign ROAS", "manual reporting processes",
    "poor cross-channel visibility", "advertiser churn",
    "slow sales cycles", "competitive pricing pressure"
]

LOSS_REASONS = [
    "Price was the primary objection — they wanted 30% below our floor.",
    "The decision-maker had a prior relationship with the competing vendor.",
    "Our product didn't support a key integration they required.",
    "Budget was reallocated to a different initiative mid-cycle.",
    "The buying committee couldn't reach consensus on vendor selection.",
    "They felt our onboarding timeline was too long for their needs.",
    "A last-minute leadership change reshuffled their priorities.",
    "They perceived our solution as too complex for their team's capabilities.",
    "ROI projections didn't meet their internal threshold of 3x.",
    "Procurement added requirements we couldn't meet within their timeline.",
]

COMPETITORS = [
    "Competitor X (TradeDesk)", "Competitor Y (Xandr)", "Competitor Z (FreeWheel)",
    "a smaller niche player", "their incumbent vendor", "an enterprise platform",
    "a lower-cost alternative", "a well-funded startup"
]

COMPETITOR_ADVANTAGES = [
    "a lower price point with similar features",
    "deeper integration with their existing tech stack",
    "a more aggressive discount structure",
    "stronger brand recognition in their vertical",
    "a faster implementation timeline",
    "existing relationships at the executive level"
]


def _generate_deal_notes(outcome: str, company: str, champion: bool,
                         exec_sponsor: bool, competitor_present: bool,
                         stage_reached: str) -> str:
    """
    Generate 2-3 sentence free-text deal notes by selecting a template
    and filling placeholders with contextually appropriate values.

    Parameters:
        outcome: "Won" or "Lost" — determines which template set to use
        company: Company name for personalization
        champion: Whether a champion was identified (affects note content)
        exec_sponsor: Whether exec sponsor was present (affects note content)
        competitor_present: Whether a competitor was in the deal
        stage_reached: Furthest pipeline stage reached

    Returns:
        A natural-language string describing the deal outcome
    """
    if outcome == "Won":
        template = random.choice(WIN_TEMPLATES)
    else:
        template = random.choice(LOSS_TEMPLATES)

    # Build substitution dictionary with all possible placeholders
    subs = {
        "company": company,
        "role": random.choice(ROLES),
        "champion_note": random.choice(CHAMPION_YES) if champion else random.choice(CHAMPION_NO),
        "exec_note": random.choice(EXEC_YES) if exec_sponsor else random.choice(EXEC_NO),
        "value_prop": random.choice(VALUE_PROPS),
        "differentiator": random.choice(DIFFERENTIATORS),
        "use_case": random.choice(USE_CASES),
        "pain_point": random.choice(PAIN_POINTS),
        "roi_pct": str(random.randint(15, 65)),
        "quarter": str(random.randint(1, 4)),
        "detail": random.choice(["a thorough security review", "a two-week pilot",
                                  "a competitive bake-off", "a board-level presentation"]),
        "stages_reached": str(STAGES.index(stage_reached) + 1),
        "metric_result": random.choice(["3.2x ROAS on their pilot",
                                         "42% lift in campaign efficiency",
                                         "28% reduction in manual processes",
                                         "2x improvement in audience reach"]),
        "speed_note": random.choice(["ahead of schedule", "within two weeks",
                                      "faster than their typical buying cycle",
                                      "before the end of the quarter"]),
        "negotiation_detail": random.choice(["a single round of redlines",
                                              "two weeks of legal review",
                                              "a brief procurement cycle"]),
        "competitor": random.choice(COMPETITORS) if competitor_present else "an internal initiative",
        "loss_reason": random.choice(LOSS_REASONS),
        "stall_reason": random.choice(["budget freeze hit in Q3",
                                        "their internal champion left the company",
                                        "leadership changed direction on priorities",
                                        "they couldn't get IT sign-off on integrations"]),
        "price_concern": str(random.randint(50, 500)),
        "dark_reason": random.choice(["the demo", "our proposal submission",
                                       "the second meeting", "the pilot kickoff"]),
        "stage_lost": stage_reached,
        "competitor_note": f"Competitor was {random.choice(COMPETITORS)}." if competitor_present else "",
        "timeline_issue": random.choice(["Q4 launch", "January renewals",
                                          "upfront commitment", "board presentation"]),
        "competitor_advantage": random.choice(COMPETITOR_ADVANTAGES),
        "competitive_note": f"Beat out {random.choice(COMPETITORS)} in the evaluation." if competitor_present else "",
    }

    # Apply substitutions — use .format_map to handle missing keys gracefully
    try:
        return template.format_map(subs)
    except KeyError:
        # Fallback: return a simpler note if template substitution fails
        if outcome == "Won":
            return (f"Successfully closed deal with {company}. "
                    f"{'Strong champion support.' if champion else 'No clear champion.'} "
                    f"{'Executive sponsor engaged.' if exec_sponsor else 'No exec access.'}")
        else:
            return (f"Lost deal at {company}. {random.choice(LOSS_REASONS)} "
                    f"{'Champion tried but couldn\\'t get it done.' if champion else 'No internal champion.'}")


def generate_deals(n: int = 150) -> list[dict]:
    """
    Generate n synthetic deal records with realistic distributions.

    The data models real-world B2B sales patterns:
    - Win rate ~40% (realistic for enterprise software)
    - Larger deals have longer cycles and lower win rates
    - Executive sponsors and champions significantly impact outcomes
    - Competitor presence reduces win probability
    - Industry mix weighted toward media/tech (author's domain)

    Returns:
        List of dictionaries, each representing one deal record
    """
    deals = []

    for i in range(n):
        # Select company and industry
        company = random.choice(COMPANIES)
        industry = random.choice(INDUSTRIES)

        # Deal value — log-normal-ish distribution skewing toward mid-market
        # Range: $15K to $2.5M, median around $120K
        deal_value = int(random.lognormvariate(11.2, 0.9))
        deal_value = max(15000, min(2500000, deal_value))
        # Round to nearest $5K for realism
        deal_value = round(deal_value / 5000) * 5000

        # Key deal attributes — these influence the outcome probability
        champion_identified = random.random() < 0.55  # 55% of deals have a champion
        exec_sponsor = random.random() < 0.40  # 40% have exec sponsorship
        competitor_present = random.random() < 0.60  # 60% face a competitor

        # Calculate win probability based on factors (logistic-style weighting)
        # Base win rate of 30%, modified by key factors
        win_prob = 0.30
        if champion_identified:
            win_prob += 0.18  # Champions add ~18% to win rate
        if exec_sponsor:
            win_prob += 0.15  # Exec sponsors add ~15%
        if competitor_present:
            win_prob -= 0.12  # Competitors reduce by ~12%
        if deal_value > 500000:
            win_prob -= 0.08  # Large deals are harder to close
        if deal_value < 75000:
            win_prob += 0.05  # Smaller deals close easier

        # Clamp probability to reasonable bounds
        win_prob = max(0.12, min(0.82, win_prob))

        outcome = "Won" if random.random() < win_prob else "Lost"

        # Stage reached — won deals always reach Closed; lost deals stop earlier
        if outcome == "Won":
            stage_reached = "Closed"
        else:
            # Lost deals weighted toward later stages (more costly losses)
            stage_weights = [0.05, 0.15, 0.25, 0.30, 0.20, 0.05]
            stage_reached = random.choices(STAGES, weights=stage_weights, k=1)[0]

        # Sales cycle duration — correlates with deal size and outcome
        base_days = 30 + (deal_value / 25000)  # Larger deals take longer
        if outcome == "Lost":
            # Lost deals tend to be shorter (they don't complete the cycle)
            base_days *= random.uniform(0.4, 0.85)
        else:
            base_days *= random.uniform(0.8, 1.4)
        sales_cycle_days = max(7, int(base_days + random.gauss(0, 15)))

        # Generate contextual deal notes using the template system
        deal_notes = _generate_deal_notes(
            outcome=outcome,
            company=company,
            champion=champion_identified,
            exec_sponsor=exec_sponsor,
            competitor_present=competitor_present,
            stage_reached=stage_reached
        )

        deals.append({
            "deal_id": f"D-{i+1:04d}",
            "company": company,
            "industry": industry,
            "deal_value": deal_value,
            "stage_reached": stage_reached,
            "outcome": outcome,
            "sales_cycle_days": sales_cycle_days,
            "competitor_present": competitor_present,
            "champion_identified": champion_identified,
            "exec_sponsor": exec_sponsor,
            "deal_notes": deal_notes,
        })

    return deals


def main():
    """
    Entry point — generates deals and writes them to CSV.
    Prints summary statistics so the user can verify the data looks right.
    """
    deals = generate_deals(150)

    # Write to CSV in the data/ directory
    output_dir = os.path.dirname(os.path.abspath(__file__))
    output_path = os.path.join(output_dir, "deals.csv")

    fieldnames = [
        "deal_id", "company", "industry", "deal_value", "stage_reached",
        "outcome", "sales_cycle_days", "competitor_present",
        "champion_identified", "exec_sponsor", "deal_notes"
    ]

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(deals)

    # Print summary statistics for verification
    won = sum(1 for d in deals if d["outcome"] == "Won")
    lost = sum(1 for d in deals if d["outcome"] == "Lost")
    avg_value = sum(d["deal_value"] for d in deals) / len(deals)
    avg_cycle = sum(d["sales_cycle_days"] for d in deals) / len(deals)
    champ_rate = sum(1 for d in deals if d["champion_identified"]) / len(deals)
    exec_rate = sum(1 for d in deals if d["exec_sponsor"]) / len(deals)

    print(f"Generated {len(deals)} deals → {output_path}")
    print(f"  Won: {won} ({won/len(deals)*100:.0f}%)  |  Lost: {lost} ({lost/len(deals)*100:.0f}%)")
    print(f"  Avg deal value: ${avg_value:,.0f}")
    print(f"  Avg sales cycle: {avg_cycle:.0f} days")
    print(f"  Champion rate: {champ_rate*100:.0f}%  |  Exec sponsor rate: {exec_rate*100:.0f}%")


if __name__ == "__main__":
    main()
