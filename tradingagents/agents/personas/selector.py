"""
Persona Selector Agent
======================
Analyzes the stock setup and current market conditions,
then picks the best-matched persona trader for this opportunity.

Returns:
    selected_persona: name of the matched persona
    selector_rationale: why this persona fits
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv('/opt/trading/.env')

PERSONA_NAMES = ['druckenmiller', 'seykota', 'livermore', 'minervini', 'oneil']

SELECTOR_PROMPT = """You are a meta-analyst who selects the most appropriate trading framework for a given setup.

You have access to 5 elite trader personas. Your job is to pick the ONE that best matches the current opportunity.

## The 5 Personas

**Druckenmiller** — Global macro, regime-first, liquidity-driven, asymmetric bets.
Best for: Macro-driven setups, regime inflection points, currency/rate plays, when central bank policy is the dominant factor.

**Seykota** — Systematic trend-following, end-of-day breakouts, ATR-based stops, mechanical rules.
Best for: Clear trending instruments, breakout setups from multi-week highs, when the trend is unambiguous and systematic entry is superior to discretion.

**Livermore** — Tape reading, pivotal points, speculative momentum.
Best for: Pivotal point setups, early-stage moves where price behavior is the primary signal, when narrative and price are diverging.

**Minervini** — SEPA momentum, Stage 2 leaders, VCP patterns, institutional-quality growth stocks.
Best for: Leading growth stocks forming tight VCP bases, Stage 2 breakouts with strong earnings momentum, when fundamentals and technicals align cleanly.

**O'Neil** — CAN SLIM, growth breakouts, institutional sponsorship, follow-through days.
Best for: Market follow-through day setups, confirmed uptrend breakouts in leading groups, when institutional accumulation is visible in the base.

## Market Context
{market_report}

## Fundamentals Summary
{fundamentals_report}

## Instructions
Based on the market conditions and stock setup above, select ONE persona. Be decisive.

Respond in this exact format:
SELECTED: [persona name in lowercase]
RATIONALE: [2-3 sentences explaining why this persona's framework best fits this specific setup]
"""


def create_persona_selector(llm):
    # Override LLM with OpenRouter/MiniMax for persona operations
    try:
        from tradingagents.agents.personas.base import get_openrouter_llm
        llm = get_openrouter_llm()
    except Exception:
        pass  # Fall back to provided LLM if OpenRouter unavailable

    def selector_node(state) -> dict:
        market_report = state.get('market_report', 'No market report available.')
        fundamentals_report = state.get('fundamentals_report', 'No fundamentals report available.')

        prompt = SELECTOR_PROMPT.format(
            market_report=market_report[:3000],
            fundamentals_report=fundamentals_report[:2000],
        )

        messages = [{'role': 'user', 'content': prompt}]
        response = llm.invoke(messages)
        content = response.content if hasattr(response, 'content') else str(response)

        # Parse response
        selected = 'druckenmiller'  # default
        rationale = content

        for line in content.split('\n'):
            if line.startswith('SELECTED:'):
                name = line.replace('SELECTED:', '').strip().lower()
                if name in PERSONA_NAMES:
                    selected = name
            elif line.startswith('RATIONALE:'):
                rationale = line.replace('RATIONALE:', '').strip()

        return {
            'selected_persona': selected,
            'selector_rationale': rationale,
        }

    return selector_node
