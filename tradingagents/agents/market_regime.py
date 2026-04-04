"""
Stage 0 — Market Regime Agent v2
==================================
6 checks. Simple voting rule + turbocharge mode.

GATING: 3+ of 6 say CAUTION or worse → system gates, no new longs.
TURBOCHARGE: SPY/QQQ above 10+20 MA AND O'Neil FTD confirmed → FULL PRESS (1.5x normal size allowance)

The 6 checks:
1. Price Structure      — SPY/QQQ vs key MAs (Robert's MA ladder)
2. Turbocharge Signal   — SPY/QQQ above 10+20 MA AND O'Neil FTD confirmed?
3. O'Neil               — FTD status + distribution day count
4. Minervini            — Trend Template passers + breakout success rate
5. Livermore            — Leading sector divergence / simultaneous rollover
6. Druckenmiller        — Three Death Signals + macro regime signals

Output:
    regime: FULL_PRESS | FULL_OFFENSE | CAUTION | NO_NEW_LONGS | DEFENSIVE
    gated: bool (True if 3+ votes are CAUTION or worse)
    turbocharged: bool (True if above 10+20 MA AND FTD confirmed)
    max_position_size: 150 | 100 | 50 | 0 | -1
    summary: human-readable verdict
"""
import os
import json
from dotenv import load_dotenv

load_dotenv('/opt/trading/.env')

GREEN  = "GREEN"
YELLOW = "YELLOW"
RED    = "RED"

# caution_count → (regime_label, max_size_pct, summary)
REGIME_MAP = {
    0: ("FULL_OFFENSE", 100, "All checks green. Full offense."),
    1: ("FULL_OFFENSE", 100, "5/6 checks green. Proceed with normal sizing."),
    2: ("CAUTION",       50, "2/6 caution signals. Reduce size, higher bar for entries."),
    3: ("NO_NEW_LONGS",   0, "3/6 caution or worse. No new longs. Manage existing positions only."),
    4: ("DEFENSIVE",      0, "4/6 caution or worse. Defensive. Exit weak positions, raise cash."),
    5: ("DEFENSIVE",     -1, "5/6 caution or worse. Full defense. Exit positions."),
    6: ("DEFENSIVE",     -1, "All checks negative. Full defense. Exit positions, build cash."),
}


# ── Check 1: Price Structure (MA Ladder) ─────────────────────────────────────
PRICE_STRUCTURE_PROMPT = """Analyze the general market price structure using SPY and QQQ.

Check current price vs these moving averages: 10-day, 20-day, 50-day, 200-day.

Scoring rules:
- Above ALL MAs (10, 20, 50, 200) → GREEN
- Below 10 or 20 MA but above 50 → YELLOW (caution)
- Below 50 MA → RED (no new longs)
- Below 200 MA → RED (defensive)

Use the MORE CONSERVATIVE signal between SPY and QQQ.

Respond ONLY in JSON:
{
  "signal": "GREEN|YELLOW|RED",
  "spy_position": "above all MAs|below 10/20|below 50|below 200",
  "qqq_position": "above all MAs|below 10/20|below 50|below 200",
  "key_level": "most important level to watch",
  "rationale": "one sentence"
}"""


# ── Check 2: Turbocharge Signal ───────────────────────────────────────────────
TURBOCHARGE_PROMPT = """Assess whether the FULL PRESS condition is met.

FULL PRESS requires BOTH of the following simultaneously:
1. SPY AND QQQ are both trading ABOVE their 10-day MA AND 20-day MA
2. A valid O'Neil Follow-Through Day has been confirmed (Day 4-10 of rally attempt, 1.7%+ gain on higher volume)

This is the aggressive entry signal — when price is above the 10 and 20 MA with a confirmed FTD, the system presses hard. Most of the market's gains occur when these conditions are met.

Assess current conditions and determine if BOTH criteria are met.

Respond ONLY in JSON:
{
  "signal": "GREEN|YELLOW|RED",
  "above_10_20_ma": true|false,
  "ftd_confirmed": true|false,
  "turbocharge_active": true|false,
  "note": "one sentence explaining current status"
}

Signal logic:
- Both conditions true → GREEN (turbocharge ACTIVE)
- Above 10/20 MA but no FTD yet → YELLOW (conditions favorable but not confirmed)
- Below 10 or 20 MA → RED (turbocharge not possible)"""


# ── Check 3: O'Neil Market State ─────────────────────────────────────────────
ONEIL_PROMPT = """Apply William O'Neil's market direction framework.

THREE MARKET STATES:
- Confirmed Uptrend (Green): FTD confirmed AND distribution days 0-3 → GREEN
- Uptrend Under Pressure (Yellow): 4+ distribution days, institutional selling → YELLOW
- Market in Correction (Red): 5-6+ distribution days in ~4-5 weeks, or index breaking down, no FTD → RED

FOLLOW-THROUGH DAY: Day 4-10 of rally attempt, major index closes 1.7%+ higher on volume above prior session.
DISTRIBUTION DAY: Index declines 0.2%+ on higher volume vs prior session. Expires after 25 sessions or 5-6% index gain above that day's close.

Respond ONLY in JSON:
{
  "signal": "GREEN|YELLOW|RED",
  "market_state": "Confirmed Uptrend|Uptrend Under Pressure|Market in Correction",
  "ftd_status": "confirmed|attempted rally day N|in correction|none",
  "distribution_count": "estimated 0-3|4|5-6+",
  "rationale": "one sentence"
}"""


# ── Check 4: Minervini Bottom-Up Health ──────────────────────────────────────
MINERVINI_PROMPT = """Apply Mark Minervini's bottom-up market health assessment.

Minervini judges market health from INDIVIDUAL STOCK BEHAVIOR, not index price levels.

TREND TEMPLATE PASSERS: Rough estimate of stocks currently passing all 8 criteria (proper MA stacking, within 25% of 52-wk high, 30%+ above 52-wk low, RS 70+):
- 20-50+ passers → GREEN (Bull/Easy Dollar)
- 5-20 passers → YELLOW (Mixed)
- Fewer than 5 passers → RED (Hostile)

BREAKOUT SUCCESS RATE (last 2-4 weeks): Are breakouts holding or failing?
- Holding and following through → GREEN
- Mixed results → YELLOW
- Broadly failing, leaders breaking support → RED

Use the MORE CONSERVATIVE of the two signals.

Respond ONLY in JSON:
{
  "signal": "GREEN|YELLOW|RED",
  "template_passers": "20-50+|5-20|fewer than 5",
  "breakout_rate": "holding|mixed|failing",
  "environment": "Bull|Mixed|Hostile",
  "rationale": "one sentence"
}"""


# ── Check 5: Livermore Sector Leadership ─────────────────────────────────────
LIVERMORE_PROMPT = """Apply Jesse Livermore's sector leadership analysis.

Livermore's market topping signal: when LEADING SECTORS roll over SIMULTANEOUSLY.
He tracked money flows, not index price levels.

Assess the current top 3-4 leading market sectors. For each:
- Making higher highs, confirming upside → Bullish
- Flat/consolidating → Neutral
- Breaking down, rolling over → Bearish

SIGNAL:
- Leading sectors intact → GREEN
- 1-2 sectors showing weakness → YELLOW
- Multiple leading sectors rolling over simultaneously → RED (topping signal)

Respond ONLY in JSON:
{
  "signal": "GREEN|YELLOW|RED",
  "leading_sectors": "brief description",
  "simultaneous_rollover": true|false,
  "weakening_sectors": ["sector names if any"],
  "rationale": "one sentence"
}"""


# ── Check 6: Druckenmiller Macro Regime ──────────────────────────────────────
DRUCKENMILLER_PROMPT = """You must respond with ONLY a JSON object. No text before or after. No explanation. Just the JSON.

Apply Druckenmiller's macro regime framework to current conditions (March-April 2026).

Evaluate these signals:
1. Fed policy direction (cutting = bullish, hiking = bearish, paused = neutral)
2. Fed balance sheet (expanding = bullish, contracting = bearish)
3. Global M2 trend (rising = bullish, falling = bearish)
4. Credit spreads (tightening = bullish, widening = bearish)
5. Yield curve 2s10s shape

THREE DEATH SIGNALS (auto RED if all three active): rising rates + rising USD + rising oil.

Current context: Fed paused, tariff uncertainty elevated, markets volatile in early 2026.

Respond with exactly this JSON structure and nothing else:
{"signal": "YELLOW", "regime": "MIXED", "three_death_signals_active": false, "death_signals_list": [], "macro_summary": "one sentence here", "rationale": "one sentence here"}

Replace values with your assessment. signal must be GREEN, YELLOW, or RED. three_death_signals_active must be true or false (not a string).
"""


# ── Main Agent ────────────────────────────────────────────────────────────────
def create_market_regime_agent(llm):

    def regime_node(state) -> dict:
        checks = {
            "price_structure": PRICE_STRUCTURE_PROMPT,
            "turbocharge":     TURBOCHARGE_PROMPT,
            "oneil":           ONEIL_PROMPT,
            "minervini":       MINERVINI_PROMPT,
            "livermore":       LIVERMORE_PROMPT,
            "druckenmiller":   DRUCKENMILLER_PROMPT,
        }

        votes = {}
        details = {}

        for name, prompt in checks.items():
            try:
                response = llm.invoke([{"role": "user", "content": prompt}])
                content = response.content if hasattr(response, "content") else str(response)

                text = content
                if "```json" in text:
                    text = text.split("```json")[1].split("```")[0]
                elif "```" in text:
                    text = text.split("```")[1].split("```")[0]

                data = json.loads(text.strip())
                signal = data.get("signal", YELLOW).upper()
                if signal not in (GREEN, YELLOW, RED):
                    signal = YELLOW

                votes[name] = signal
                details[name] = data

            except Exception as e:
                votes[name] = YELLOW
                details[name] = {"signal": YELLOW, "error": str(e), "rationale": f"Check failed: {e}"}

        # ── Turbocharge detection ─────────────────────────────────────────────
        turbo_detail = details.get("turbocharge", {})
        turbocharged = turbo_detail.get("turbocharge_active", False) is True

        # ── Gating logic ──────────────────────────────────────────────────────
        # Turbocharge check doesn't count toward caution votes
        # (it's a positive signal, not a risk filter)
        gating_checks = {k: v for k, v in votes.items() if k != "turbocharge"}
        caution_count = sum(1 for s in gating_checks.values() if s in (YELLOW, RED))

        regime_label, max_size, summary = REGIME_MAP.get(
            min(caution_count, 6),
            ("CAUTION", 50, "Mixed signals.")
        )

        gated = caution_count >= 3

        # ── Druckenmiller Three Death Signals veto ────────────────────────────
        druck = details.get("druckenmiller", {})
        if druck.get("three_death_signals_active") is True:
            regime_label = "DEFENSIVE"
            max_size = 0
            gated = True
            turbocharged = False  # Can't turbocharge into Three Death Signals
            summary = "VETO: Druckenmiller Three Death Signals all active. No new longs."

        # ── Apply turbocharge ─────────────────────────────────────────────────
        if turbocharged and not gated:
            regime_label = "FULL_PRESS"
            max_size = 150
            summary = "TURBOCHARGE ACTIVE: Price above 10+20 MA with confirmed FTD. Press hard."

        # ── Build report ──────────────────────────────────────────────────────
        emojis = {GREEN: "🟢", YELLOW: "🟡", RED: "🔴"}
        vote_lines = []
        for name, sig in votes.items():
            rationale = details.get(name, {}).get("rationale", details.get(name, {}).get("note", ""))
            prefix = "⚡" if name == "turbocharge" and sig == GREEN else emojis.get(sig, "⚪")
            vote_lines.append(f"{prefix} {name.upper()}: {sig} — {rationale}")

        turbo_line = "\n⚡ **TURBOCHARGE ACTIVE** — Above 10+20 MA + FTD confirmed. Full press." if turbocharged and not gated else ""

        report = f"""## STAGE 0 — MARKET REGIME

**Regime: {regime_label}**
**Gated: {'YES ⛔ — No new longs' if gated else 'NO ✅ — Proceed'}**
**Max Position Size: {'EXIT' if max_size == -1 else f'{max_size}% of normal'}**
{turbo_line}

### Vote Breakdown ({caution_count}/5 risk checks caution or worse):
{chr(10).join(vote_lines)}

**Summary:** {summary}
"""

        return {
            "market_regime":          regime_label,
            "market_regime_gated":    gated,
            "market_regime_turbocharged": turbocharged,
            "market_regime_max_size": max_size,
            "market_regime_votes":    votes,
            "market_regime_details":  details,
            "market_regime_report":   report,
        }

    return regime_node


# ── Standalone test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    from langchain_openai import ChatOpenAI

    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    llm = ChatOpenAI(
        model="minimax/minimax-m2.7",
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
        max_tokens=1024,
        default_headers={
            "HTTP-Referer": "https://github.com/RwBrown90",
            "X-Title": "Trading Regime Check",
        },
    )

    agent = create_market_regime_agent(llm)
    result = agent({})

    print(result["market_regime_report"])
    print(f"\nVotes:        {result['market_regime_votes']}")
    print(f"Regime:       {result['market_regime']}")
    print(f"Gated:        {result['market_regime_gated']}")
    print(f"Turbocharged: {result['market_regime_turbocharged']}")
    print(f"Max size:     {result['market_regime_max_size']}%")
