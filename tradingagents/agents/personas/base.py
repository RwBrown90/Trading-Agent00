"""
Persona Trader Panel — Base module
Common schema, prompt loading, and node factory for all persona agents.
Uses OpenRouter (MiniMax 2.7 default) for LLM calls.
"""
import json
import os
from pathlib import Path
from typing import Optional

PROMPT_DIR = os.environ.get("PERSONA_PROMPT_DIR", "/opt/trading/persona-prompts")


class PersonaSignal:
    """Structured output from a persona trader."""

    def __init__(
        self,
        persona: str,
        signal: str,  # bullish / bearish / neutral
        conviction: str,  # no_conviction / pilot / moderate / high / maximum
        confidence: int,  # 0-100
        reasoning: str,
        thesis_break: str = "",
        key_metrics: Optional[dict] = None,
    ):
        self.persona = persona
        self.signal = signal
        self.conviction = conviction
        self.confidence = confidence
        self.reasoning = reasoning
        self.thesis_break = thesis_break
        self.key_metrics = key_metrics or {}

    def to_dict(self) -> dict:
        return {
            "persona": self.persona,
            "signal": self.signal,
            "conviction": self.conviction,
            "confidence": self.confidence,
            "reasoning": self.reasoning,
            "thesis_break": self.thesis_break,
            "key_metrics": self.key_metrics,
        }

    def __repr__(self):
        return f"PersonaSignal({self.persona}: {self.signal} @ {self.confidence}% [{self.conviction}])"


def load_prompt(persona_name: str) -> str:
    """Load a persona's system prompt from the prompts directory."""
    prompt_path = Path(PROMPT_DIR) / f"{persona_name}.md"
    if not prompt_path.exists():
        raise FileNotFoundError(f"Persona prompt not found: {prompt_path}")
    return prompt_path.read_text(encoding="utf-8")


def parse_persona_response(persona_name: str, response_text: str) -> PersonaSignal:
    """
    Parse LLM response into a PersonaSignal.
    Tries to extract JSON from the response, falls back to text analysis.
    """
    # Try to find JSON block in response
    try:
        text = response_text
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            text = text.split("```")[1].split("```")[0]

        data = json.loads(text.strip())
        return PersonaSignal(
            persona=persona_name,
            signal=data.get("signal", "neutral"),
            conviction=data.get("conviction", "moderate"),
            confidence=int(data.get("confidence", 50)),
            reasoning=data.get("reasoning", response_text),
            thesis_break=data.get("thesis_break", ""),
            key_metrics=data.get("key_metrics", {}),
        )
    except (json.JSONDecodeError, IndexError, KeyError):
        pass

    # Fallback: infer signal from text
    lower = response_text.lower()
    if "bullish" in lower and "bearish" not in lower:
        signal = "bullish"
    elif "bearish" in lower and "bullish" not in lower:
        signal = "bearish"
    else:
        signal = "neutral"

    return PersonaSignal(
        persona=persona_name,
        signal=signal,
        conviction="moderate",
        confidence=50,
        reasoning=response_text,
    )


def get_openrouter_llm(model: str = None):
    """Create an OpenRouter-backed LLM client via LangChain's ChatOpenAI."""
    from langchain_openai import ChatOpenAI
    from dotenv import load_dotenv
    load_dotenv("/opt/trading/.env")

    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY not set in /opt/trading/.env")

    model = model or os.environ.get("PERSONA_MODEL", "minimax/minimax-m2.7")

    return ChatOpenAI(
        model=model,
        openai_api_key=api_key,
        openai_api_base="https://openrouter.ai/api/v1",
        max_tokens=4096,
        default_headers={
            "HTTP-Referer": "https://neuralwire.ai",
            "X-Title": "TradingAgents Persona Panel",
        },
    )


def create_persona_node(persona_name: str, llm):
    """
    Factory: create a LangGraph-compatible node function for a persona trader.
    """
    system_prompt = load_prompt(persona_name)

    def persona_node(state) -> dict:
        market_report = state.get("market_report", "No market report available.")
        sentiment_report = state.get("sentiment_report", "No sentiment report available.")
        news_report = state.get("news_report", "No news report available.")
        fundamentals_report = state.get("fundamentals_report", "No fundamentals report available.")
        company = state.get("company_of_interest", "Unknown")

        debate_state = state.get("investment_debate_state", {})
        debate_history = debate_state.get("history", "No debate history available.")

        user_message = f"""Analyze {company} based on the following research:

## Market Research Report
{market_report}

## Social Media Sentiment Report
{sentiment_report}

## Latest News Report
{news_report}

## Company Fundamentals Report
{fundamentals_report}

## Bull/Bear Debate Summary
{debate_history}

---

Provide your analysis and trading signal for {company}. Include:
1. Your signal: bullish, bearish, or neutral
2. Your conviction level: no_conviction, pilot, moderate, high, or maximum
3. Your confidence (0-100)
4. Detailed reasoning in your persona's style and framework
5. What would break your thesis

Return your response as JSON:
```json
{{
    "signal": "bullish|bearish|neutral",
    "conviction": "no_conviction|pilot|moderate|high|maximum",
    "confidence": 0-100,
    "reasoning": "Your full analysis",
    "thesis_break": "What would invalidate this view",
    "key_metrics": {{}}
}}
```"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

        response = llm.invoke(messages)
        content = response.content if hasattr(response, "content") else str(response)

        persona_signal = parse_persona_response(persona_name, content)

        persona_signals = state.get("persona_signals", {})
        persona_signals[persona_name] = persona_signal.to_dict()

        return {"persona_signals": persona_signals}

    return persona_node
