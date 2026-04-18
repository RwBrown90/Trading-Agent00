"""
Persona Trader Panel
====================
5 legendary trader personas that analyze stocks through their unique philosophies.

Roster:
  1. Stanley Druckenmiller — Global macro, liquidity-first, regime classification
  2. Ed Seykota — Trend following, systems thinking, risk-first psychology
  3. Jesse Livermore — Tape reading, pivotal points, probe-then-press
  4. Mark Minervini — SEPA momentum, Stage 2, VCP entries, Trend Template
  5. William O'Neil — CAN SLIM, growth stocks, base patterns, market-first

Usage:
    from tradingagents.agents.personas import create_all_persona_nodes

    nodes = create_all_persona_nodes(llm)
    # nodes is a dict: {"druckenmiller": node_fn, "seykota": node_fn, ...}
"""

from .base import (
    PersonaSignal,
    create_persona_node,
    load_prompt,
    parse_persona_response,
)

PERSONA_NAMES = [
    "druckenmiller",
    "seykota",
    "livermore",
    "minervini",
    "oneil",
]


def create_all_persona_nodes(llm) -> dict:
    """Create all 5 persona trader nodes. Returns dict of {name: node_function}."""
    return {name: create_persona_node(name, llm) for name in PERSONA_NAMES}


__all__ = [
    "PersonaSignal",
    "create_persona_node",
    "create_all_persona_nodes",
    "load_prompt",
    "parse_persona_response",
    "PERSONA_NAMES",
]

# Stage 1 — Persona Selector
from .selector import create_persona_selector

# Stage 3.5 — Persona Overlay
from .overlay import create_persona_overlay

__all__ += [
    'create_persona_selector',
    'create_persona_overlay',
]
