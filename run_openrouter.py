"""
Run TradingAgents pipeline using OpenRouter + MiniMax M2.7
Usage: python run_openrouter.py [TICKER] [DATE]
Example: python run_openrouter.py AAPL 2025-01-15
"""
import sys
import os
from datetime import date, timedelta

from dotenv import load_dotenv

# Load .env from /opt/trading/.env
load_dotenv("/opt/trading/.env")

from tradingagents.graph.trading_graph import TradingAgentsGraph
from tradingagents.default_config import DEFAULT_CONFIG

# --- Config ---
ticker = sys.argv[1] if len(sys.argv) > 1 else "AAPL"
analysis_date = sys.argv[2] if len(sys.argv) > 2 else (date.today() - timedelta(days=3)).isoformat()

config = DEFAULT_CONFIG.copy()
config["llm_provider"] = "openrouter"
config["deep_think_llm"] = "minimax/minimax-m2.7"
config["quick_think_llm"] = "minimax/minimax-m2.7"
config["max_debate_rounds"] = 1
config["max_risk_discuss_rounds"] = 1
config["data_vendors"] = {
    "core_stock_apis": "yfinance",
    "technical_indicators": "yfinance",
    "fundamental_data": "yfinance",
    "news_data": "yfinance",
}

print(f"=== TradingAgents via OpenRouter/MiniMax ===")
print(f"Ticker: {ticker}")
print(f"Date:   {analysis_date}")
print(f"Model:  {config['deep_think_llm']}")
print("=" * 45)

ta = TradingAgentsGraph(debug=True, config=config)

_, decision = ta.propagate(ticker, analysis_date)

print("\n" + "=" * 45)
print("FINAL DECISION:")
print("=" * 45)
print(decision)
