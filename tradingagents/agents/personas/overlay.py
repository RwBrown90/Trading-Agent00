"""
Stage 3.5 — Persona Panel Overlay
===================================
Runs the 4 remaining personas (those NOT selected in Stage 1)
against the Trader's decision. Short, structured output.

Each persona gives:
- signal: bullish / bearish / neutral
- conviction: no_conviction / pilot / moderate / high / maximum
- agreement: agree / disagree / partial
- key_point: one sentence — what they'd flag or do differently
"""
import os
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv('/opt/trading/.env')

PROMPT_DIR = os.environ.get('PERSONA_PROMPT_DIR', '/opt/trading/persona-prompts')
PERSONA_NAMES = ['druckenmiller', 'seykota', 'livermore', 'minervini', 'oneil']

OVERLAY_TEMPLATE = """The trading team has analyzed {company} and the Trader has proposed: {trader_decision}

Review this decision through your specific trading framework.

## Market Data
{market_report}

## Fundamentals
{fundamentals_report}

Respond in JSON only:
{{
  "signal": "bullish|bearish|neutral",
  "conviction": "no_conviction|pilot|moderate|high|maximum",
  "agreement": "agree|disagree|partial",
  "key_point": "one sentence from your framework's perspective"
}}
"""


def load_prompt(persona_name: str) -> str:
    prompt_path = Path(PROMPT_DIR) / f'{persona_name}.md'
    if not prompt_path.exists():
        return f'You are a {persona_name}-style trading analyst.'
    return prompt_path.read_text(encoding='utf-8')


def create_persona_overlay(llm):
    # Override LLM with OpenRouter/MiniMax for persona operations
    try:
        from tradingagents.agents.personas.base import get_openrouter_llm
        llm = get_openrouter_llm()
    except Exception:
        pass  # Fall back to provided LLM if OpenRouter unavailable

    """Run the 4 non-selected personas as parallel overlay analysts."""

    def overlay_node(state) -> dict:
        selected = state.get('selected_persona', '')
        trader_decision = state.get('trader_investment_plan', 'No trader decision available.')
        company = state.get('company_of_interest', 'Unknown')
        market_report = state.get('market_report', '')[:2000]
        fundamentals_report = state.get('fundamentals_report', '')[:1500]

        remaining = [p for p in PERSONA_NAMES if p != selected]
        overlay_signals = {}

        for persona in remaining:
            system_prompt = load_prompt(persona)
            user_message = OVERLAY_TEMPLATE.format(
                company=company,
                trader_decision=trader_decision[:500],
                market_report=market_report,
                fundamentals_report=fundamentals_report,
            )

            messages = [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_message},
            ]

            try:
                response = llm.invoke(messages)
                content = response.content if hasattr(response, 'content') else str(response)

                text = content
                if '```json' in text:
                    text = text.split('```json')[1].split('```')[0]
                elif '```' in text:
                    text = text.split('```')[1].split('```')[0]

                data = json.loads(text.strip())
                overlay_signals[persona] = data
            except Exception as e:
                overlay_signals[persona] = {
                    'signal': 'neutral',
                    'conviction': 'no_conviction',
                    'agreement': 'partial',
                    'key_point': f'Error: {e}',
                }

        summary_lines = [f'PERSONA OVERLAY ({len(remaining)} analysts on Trader decision):']
        for name, sig in overlay_signals.items():
            emoji = {'bullish': '🟢', 'bearish': '🔴', 'neutral': '⚪'}.get(sig.get('signal', ''), '❓')
            summary_lines.append(
                f'{emoji} {name.upper()}: {sig.get("signal","?")} | {sig.get("conviction","?")} | '
                f'{sig.get("agreement","?")} — {sig.get("key_point","")}'
            )

        overlay_summary = '\n'.join(summary_lines)

        return {
            'persona_overlay': overlay_signals,
            'persona_overlay_summary': overlay_summary,
        }

    return overlay_node
