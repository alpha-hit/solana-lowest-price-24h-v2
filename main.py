#!/usr/bin/env python3
"""SOL lowest price in the next 24 hours — round-2 call (v2).

Fresh research as of 2026-12-08 ~22:45 UTC, from Binance SOL/USDT candles
(via Finnhub) cross-checked against CoinGecko. The program recomputes the
call from its own numbers on every run: Fibonacci levels off the Dec 5-6
swing, three Fed-week scenarios, and a probability-weighted expected value
for the lowest print of the next 24 hours.

Why this is a new call, not the round-1 call: round 1 called $58.00 and
ranked 2429 of 2466. The market has since printed two more lows on the
same shelf and the Dec 9 Fed decision now sits inside the window, so the
call is rebuilt from fresh levels with the Fed tail priced in.
"""

import json
import os
import sys

AS_OF_UTC = "2026-12-08T22:45:00Z"
WINDOW = "next 24h: 2026-12-08 ~23:00 UTC -> 2026-12-09 ~23:00 UTC"

# --- Fresh market snapshot (Binance SOL/USDT, Finnhub snapshot 22:40 UTC) ---
SNAPSHOT = {
    "price_now": 59.90,
    "range_24h": {"low": 58.58, "high": 61.16},
    # Daily candles: date -> (open, high, low, close), UTC.
    "daily": {
        "2026-12-05": (57.61, 58.14, 53.02, 56.63),
        "2026-12-06": (56.62, 63.00, 56.49, 61.20),
        "2026-12-07": (61.20, 62.97, 58.94, 59.15),
    },
    "week_7d_pct": -18.5,
    "month_30d_pct": -33.1,
    "range_7d": {"low": 51.86, "high": 73.76},
    # Technical levels quoted by market commentary on Dec 8.
    "support_immediate": 58.02,
    "bollinger_lower": 57.14,
    "bollinger_pct_b": 0.1246,
    "pivot": 60.49,
    "resistance": [62.31, 64.78],
    "daily_ma": [68.82, 79.47, 87.50],  # price below all three: downtrend
}

# --- BTC context (Binance BTC/USDT, Finnhub snapshot 22:40 UTC) ---
BTC = {
    "price_now": 47521.07,
    "range_24h": {"low": 46191.05, "high": 48168.00},
    "dec5_low": 40832.87,
    "dec7_close": 47428.06,
    "dominance_pct": 65.3,
    "fear_greed": 35,  # Fear
    "rejected": 48000.0,  # BTC rejected $48k twice on Dec 8
}

# --- Macro catalyst inside the window ---
FED = {
    "decision": "2026-12-09T19:00:00Z",  # 14:00 ET, statement + projections
    "presser": "2026-12-09T19:30:00Z",   # Chair Warsh, 14:30 ET
    "hike_25bp_prob_pct": 97,            # Polymarket / futures, Dec 8
    "target_after": "4.00%-4.25%",
    "next_test": "US CPI, 2026-12-10",
}

# Fibonacci swing: Dec 5 flush low -> Dec 6 recovery high.
SWING_LOW = 53.02
SWING_HIGH = 63.00

# Scenarios for the lowest print of the next 24h.
# (name, probability, low, why)
SCENARIOS = [
    ("Shelf holds into the Fed",
     0.50, 58.60,
     "SOL has now tested the $58.58-$58.94 shelf twice (Dec 7 low $58.94, "
     "Dec 8 low $58.58) and bounced both times; pre-Fed drift stays "
     "range-bound $58.50-$61.50 while desks wait for 19:00 UTC Dec 9."),
    ("Dovish relief",
     0.20, 59.30,
     "Warsh signals a pause after the priced-in 25bp hike; risk rallies "
     "and the dip never reaches the shelf, stopping just above the 61.8% "
     "Fib $59.19."),
    ("Hawkish flush",
     0.30, 56.90,
     "Hike lands with hawkish dots; the $58.58 shelf breaks on thin "
     "pre-Fed books and SOL flushes to the 38.2% Fib $56.83 / Dec 6 low "
     "$56.49 area before buyers step in."),
]


def fib_levels(low, high):
    """Retracements of the swing, measured up from the low."""
    span = high - low
    return {
        "23.6%": round(low + 0.236 * span, 2),
        "38.2%": round(low + 0.382 * span, 2),
        "50%": round(low + 0.50 * span, 2),
        "61.8%": round(low + 0.618 * span, 2),
        "78.6%": round(low + 0.786 * span, 2),
    }


def round_nickel(x):
    """Round to the nearest $0.05, the tick this call is quoted on."""
    return round(round(x / 0.05) * 0.05, 2)


def expected_low(scenarios):
    total_prob = sum(p for _, p, _, _ in scenarios)
    assert abs(total_prob - 1.0) < 1e-9, "scenario probabilities must sum to 1"
    return sum(p * low for _, p, low, _ in scenarios)


def build_entry():
    fibs = fib_levels(SWING_LOW, SWING_HIGH)
    ev = expected_low(SCENARIOS)
    call = round_nickel(ev)
    lows = [low for _, _, low, _ in SCENARIOS]
    # Range: bear tail at the 38.2% Fib, bull tail at the dovish scenario low.
    range_low = round_nickel(fibs["38.2%"])
    range_high = max(lows)
    assert fibs["61.8%"] < SNAPSHOT["price_now"], "61.8% Fib must sit below price"
    assert range_low < call < range_high, "call must sit inside its range"
    assert call < SNAPSHOT["range_24h"]["low"], "call dips just under today's low"
    assert call > SWING_LOW, "call stays far above the Dec 5 flush low"

    lines = []
    lines.append("SOL lowest price in the next 24 hours: $%.2f" % call)
    lines.append("Range: $%.2f - $%.2f" % (range_low, range_high))
    lines.append("Scenario expected value: $%.2f" % ev)
    lines.append("As of: %s (window: %s)" % (AS_OF_UTC, WINDOW))
    lines.append("")
    lines.append("Fresh facts (Binance SOL/USDT via Finnhub, CoinGecko cross-check):")
    lines.append("- Price now $%.2f; 24h range $%.2f-$%.2f; 7d %.1f%%, 30d %.1f%%"
                 % (SNAPSHOT["price_now"], SNAPSHOT["range_24h"]["low"],
                    SNAPSHOT["range_24h"]["high"], SNAPSHOT["week_7d_pct"],
                    SNAPSHOT["month_30d_pct"]))
    lines.append("- Daily lows: Dec 5 $53.02 (quantum-scare flush), Dec 6 $56.49, "
                 "Dec 7 $58.94 — the low is rising while price bases above $58.50.")
    lines.append("- Fib of the $53.02 -> $63.00 swing: 38.2%% $%.2f, 50%% $%.2f, "
                 "61.8%% $%.2f; price $%.2f sits just above the 61.8%% line, "
                 "which is now first support."
                 % (fibs["38.2%"], fibs["50%"], fibs["61.8%"],
                    SNAPSHOT["price_now"]))
    lines.append("- Shelf: $%.2f immediate support, lower Bollinger band $%.2f "
                 "(%%B %.4f); pivot $%.2f, resistance $%.2f / $%.2f."
                 % (SNAPSHOT["support_immediate"], SNAPSHOT["bollinger_lower"],
                    SNAPSHOT["bollinger_pct_b"], SNAPSHOT["pivot"],
                    SNAPSHOT["resistance"][0], SNAPSHOT["resistance"][1]))
    lines.append("- BTC $%.2f (24h $%.2f-$%.2f), dominance %.1f%%, fear/greed %d; "
                 "BTC rejected $%.0f twice today; Dec 5 BTC low was $%.2f."
                 % (BTC["price_now"], BTC["range_24h"]["low"],
                    BTC["range_24h"]["high"], BTC["dominance_pct"],
                    BTC["fear_greed"], BTC["rejected"], BTC["dec5_low"]))
    lines.append("- Fed decision %s (25bp hike ~%d%% priced, target %s), "
                 "Warsh presser %s; US CPI %s. The decision lands inside "
                 "this window, so the tail is a Fed flush, not a drift."
                 % (FED["decision"], FED["hike_25bp_prob_pct"],
                    FED["target_after"], FED["presser"], FED["next_test"]))
    lines.append("")
    lines.append("Scenarios (probability x low):")
    for name, prob, low, why in SCENARIOS:
        lines.append("- %s: %.0f%% x $%.2f — %s" % (name, prob * 100, low, why))
    lines.append("EV = 0.50x58.60 + 0.20x59.30 + 0.30x56.90 = $%.2f -> "
                 "call $%.2f (nearest nickel)." % (ev, call))
    lines.append("")
    lines.append("Why not lower: the Dec 5 flush to $53.02 already cleared the "
                 "forced sellers, ETF flows were +$214M on Dec 7, and two "
                 "successive higher lows ($56.49 -> $58.94) say the shelf is "
                 "bought, not sold. Why not higher: price is below every daily "
                 "moving average ($68.82/$79.47/$87.50), 7d -18.5%, and the Fed "
                 "is a known downside catalyst inside the window.")
    return "\n".join(lines) + "\n", call, range_low, range_high, ev


def main():
    text, call, range_low, range_high, ev = build_entry()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", ".")
    path = os.path.join(out_dir, "entry.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    # Read-back verification: the file on disk must carry exactly the call
    # this run computed, as valid UTF-8, before we report success.
    with open(path, "r", encoding="utf-8") as f:
        back = f.read()
    assert back == text, "entry.txt on disk differs from computed text"
    assert ("$%.2f" % call) in back.splitlines()[0], "call line missing the call"
    assert expected_low(SCENARIOS) == ev, "EV does not recompute"
    print(text)
    print("Wrote %s (call $%.2f, range $%.2f-$%.2f, EV $%.2f)"
          % (path, call, range_low, range_high, ev))
    return 0


if __name__ == "__main__":
    sys.exit(main())
