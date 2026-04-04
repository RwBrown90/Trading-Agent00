#!/usr/bin/env python3
"""
Persona Panel Runner — MiniMax 2.7 via OpenRouter
===================================================
Run all 5 persona traders against a stock.

Usage:
    source /opt/trading/venv/bin/activate
    python -m tradingagents.agents.personas.runner AAPL
    python -m tradingagents.agents.personas.runner AAPL --model anthropic/claude-sonnet-4  # override model
"""
import sys
import os
import json
import argparse
from pathlib import Path
from dotenv import load_dotenv

load_dotenv("/opt/trading/.env")

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from tradingagents.agents.personas import create_all_persona_nodes, PERSONA_NAMES
from tradingagents.agents.personas.base import get_openrouter_llm


def get_stock_data(ticker: str) -> dict:
    """Fetch basic stock data using yfinance via OpenBB."""
    try:
        from openbb import obb
        price_data = obb.equity.price.historical(
            ticker, provider="yfinance", start_date="2024-01-01"
        ).to_dataframe()

        last = price_data.iloc[-1]
        prev_close = price_data.iloc[-2]["close"] if len(price_data) > 1 else last["close"]
        change_pct = ((last["close"] - prev_close) / prev_close) * 100

        ma50 = price_data["close"].tail(50).mean()
        ma200 = price_data["close"].tail(200).mean()
        high_52w = price_data["high"].tail(252).max()
        low_52w = price_data["low"].tail(252).min()

        # Calculate RSI
        closes = price_data["close"].tail(15)
        deltas = closes.diff().dropna()
        gains = deltas.where(deltas > 0, 0).mean()
        losses = (-deltas.where(deltas < 0, 0)).mean()
        rs = gains / losses if losses != 0 else 100
        rsi = 100 - (100 / (1 + rs))

        market_report = f"""## {ticker} Market Data (as of {price_data.index[-1].strftime('%Y-%m-%d')})
- Last Close: ${last['close']:.2f}
- Daily Change: {change_pct:+.1f}%
- Volume: {int(last['volume']):,}
- 50-day MA: ${ma50:.2f} ({'above' if last['close'] > ma50 else 'below'})
- 200-day MA: ${ma200:.2f} ({'above' if last['close'] > ma200 else 'below'})
- 52-week High: ${high_52w:.2f} ({((last['close'] - high_52w) / high_52w * 100):+.1f}% from high)
- 52-week Low: ${low_52w:.2f} ({((last['close'] - low_52w) / low_52w * 100):+.1f}% from low)
- RSI(14): {rsi:.1f}
- Trend: {'Bullish' if last['close'] > ma50 > ma200 else 'Bearish' if last['close'] < ma50 < ma200 else 'Mixed'}
"""
        return {
            "market_report": market_report,
            "sentiment_report": "Sentiment data not available in standalone mode. Use full TradingAgents pipeline for social media analysis.",
            "news_report": "News data not available in standalone mode. Use full TradingAgents pipeline for news analysis.",
            "fundamentals_report": "Fundamentals not available in standalone mode. Use full TradingAgents pipeline for earnings, revenue, and balance sheet data.",
            "company_of_interest": ticker,
        }
    except Exception as e:
        return {
            "market_report": f"Failed to fetch data for {ticker}: {e}",
            "sentiment_report": "N/A",
            "news_report": "N/A",
            "fundamentals_report": "N/A",
            "company_of_interest": ticker,
        }


def main():
    parser = argparse.ArgumentParser(description="Persona Panel Runner")
    parser.add_argument("ticker", help="Stock ticker to analyze")
    parser.add_argument("--model", default=None, help="Override model (e.g., anthropic/claude-sonnet-4)")
    parser.add_argument("--personas", default=None, help="Comma-separated persona names (default: all)")
    args = parser.parse_args()

    ticker = args.ticker.upper()
    personas_to_run = args.personas.split(",") if args.personas else PERSONA_NAMES

    print(f"\n{'='*60}")
    print(f"  PERSONA PANEL — Analyzing {ticker}")
    print(f"  Model: {args.model or os.environ.get('PERSONA_MODEL', 'minimax/minimax-m2.7')}")
    print(f"  Personas: {', '.join(personas_to_run)}")
    print(f"{'='*60}\n")

    # Fetch stock data
    print(f"Fetching data for {ticker}...")
    state = get_stock_data(ticker)
    state["persona_signals"] = {}
    print(state["market_report"])

    # Create LLM and persona nodes
    llm = get_openrouter_llm(model=args.model)
    nodes = create_all_persona_nodes(llm)

    # Run each persona
    for name in personas_to_run:
        if name not in nodes:
            print(f"  ⚠️  Unknown persona: {name}")
            continue
        print(f"\n{'—'*50}")
        print(f"  🎯 Running {name.upper()}...")
        print(f"{'—'*50}")
        try:
            result = nodes[name](state)
            state.update(result)
            signal = state["persona_signals"][name]
            emoji = {"bullish": "🟢", "bearish": "🔴", "neutral": "⚪"}.get(signal["signal"], "❓")
            print(f"  {emoji} Signal: {signal['signal'].upper()}")
            print(f"  📊 Conviction: {signal['conviction']}")
            print(f"  💯 Confidence: {signal['confidence']}%")
            if signal.get("thesis_break"):
                print(f"  ⚡ Thesis break: {signal['thesis_break'][:200]}")
            print(f"\n  📝 Reasoning:")
            # Print reasoning with word wrap
            reasoning = signal["reasoning"]
            for i in range(0, min(len(reasoning), 1500), 80):
                print(f"  {reasoning[i:i+80]}")
            if len(reasoning) > 1500:
                print(f"  ... ({len(reasoning) - 1500} more chars)")
        except Exception as e:
            print(f"  ❌ ERROR: {e}")
            import traceback
            traceback.print_exc()

    # Summary
    signals = state.get("persona_signals", {})
    if signals:
        print(f"\n{'='*60}")
        print(f"  PANEL SUMMARY — {ticker}")
        print(f"{'='*60}")

        bullish = sum(1 for s in signals.values() if s["signal"] == "bullish")
        bearish = sum(1 for s in signals.values() if s["signal"] == "bearish")
        neutral = sum(1 for s in signals.values() if s["signal"] == "neutral")

        print(f"  🟢 Bullish: {bullish}  |  🔴 Bearish: {bearish}  |  ⚪ Neutral: {neutral}")
        print()
        for name, sig in signals.items():
            emoji = {"bullish": "🟢", "bearish": "🔴", "neutral": "⚪"}.get(sig["signal"], "❓")
            print(f"  {emoji} {name:15s}  {sig['signal']:8s}  {sig['conviction']:15s}  {sig['confidence']}%")

        # Consensus
        if bullish > bearish and bullish > neutral:
            consensus = "BULLISH"
        elif bearish > bullish and bearish > neutral:
            consensus = "BEARISH"
        else:
            consensus = "MIXED / NO CONSENSUS"
        avg_confidence = sum(s["confidence"] for s in signals.values()) / len(signals)
        print(f"\n  📋 Panel Consensus: {consensus} (avg confidence: {avg_confidence:.0f}%)")

    # Save full results
    output_path = f"/opt/trading/data/persona-{ticker}-{os.popen('date +%Y%m%d-%H%M%S').read().strip()}.json"
    with open(output_path, "w") as f:
        json.dump({"ticker": ticker, "model": args.model or os.environ.get("PERSONA_MODEL", "minimax/minimax-m2.7"), "signals": signals}, f, indent=2)
    print(f"\n  💾 Full results: {output_path}")


if __name__ == "__main__":
    main()
