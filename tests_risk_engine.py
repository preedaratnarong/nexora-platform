from __future__ import annotations

import sys
from pathlib import Path

# Add parent directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from core.risk_manager import RiskManager
from core.signal_engine import SignalEngine
from core.settings_store import SettingsStore


class MockSymbolInfo:
    def __init__(self, symbol: str, point: float = 0.00001, tick_size: float = 0.00001, tick_value: float = 1.0, min_vol: float = 0.01, max_vol: float = 100.0, step: float = 0.01):
        self.symbol = symbol
        self.point = point
        self.trade_tick_size = tick_size
        self.trade_tick_value = tick_value
        self.volume_min = min_vol
        self.volume_max = max_vol
        self.volume_step = step


def test_risk_manager_lot_calculation():
    print("Testing RiskManager...")
    rm = RiskManager()
    
    # 1. Test Forex EURUSD ($1,000 equity, 0.5% risk, 20 pips SL)
    info_forex = MockSymbolInfo("EURUSD", point=0.00001, tick_size=0.00001, tick_value=1.0)
    config = {"use_dynamic_lot": True, "risk_percent": 0.5, "default_lot": 0.02}
    # 20 pips = 0.00200
    lot_forex = rm.calculate_lot_size("EURUSD", 1000.0, 0.00200, info_forex, config)
    print(f"  EURUSD ($1000 equity, 0.5% risk, 20 pips SL): {lot_forex:.2f} Lot")
    assert 0.01 <= lot_forex <= 0.05, f"Expected small safe lot, got {lot_forex}"

    # 2. Test Gold XAUUSD ($500 equity, 0.5% risk, $3 SL distance)
    info_gold = MockSymbolInfo("XAUUSD", point=0.01, tick_size=0.01, tick_value=1.0)
    lot_gold = rm.calculate_lot_size("XAUUSD", 500.0, 3.0, info_gold, config)
    print(f"  XAUUSD ($500 equity, 0.5% risk, $3 SL): {lot_gold:.2f} Lot")
    assert 0.01 <= lot_gold <= 0.05, f"Expected safe gold lot, got {lot_gold}"

    # 3. Test Basket SL Check
    hit, msg = rm.check_basket_sl({"sl_target_usd": 30.0}, -35.0)
    print(f"  Basket SL Check (-$35 with limit $30): hit={hit}, msg={msg}")
    assert hit is True

    # 4. Test Daily Loss Limit
    rm.record_loss("XAUUSD", -25.0, cooldown_minutes=15)
    rm.record_loss("EURUSD", -30.0, cooldown_minutes=15)
    daily_hit, daily_msg = rm.check_daily_loss_limit({"daily_loss_limit_usd": 50.0}, floating_profit=0.0)
    print(f"  Daily Loss Check ($55 loss with limit $50): hit={daily_hit}, msg={daily_msg}")
    assert daily_hit is True

    # 5. Test Cooldown
    in_cd, rem = rm.is_symbol_in_cooldown("XAUUSD")
    print(f"  XAUUSD in cooldown: in_cd={in_cd}, rem={rem}s")
    assert in_cd is True

    print("✅ RiskManager tests PASSED!")


def test_signal_engine():
    print("Testing SignalEngine...")
    se = SignalEngine()

    # Generate test candle sequence with upward trend
    candles = []
    base = 1.0800
    for i in range(100):
        base += 0.0001
        candles.append({
            "time": 1700000000 + i * 900,
            "open": base,
            "high": base + 0.0008,
            "low": base - 0.0002,
            "close": base + 0.0006,
            "volume": 1200,
        })

    analysis = se.analyze_symbol("EURUSD", candles)
    print(f"  EURUSD Bullish Trend Analysis:")
    print(f"    Score: {analysis['score']}%")
    print(f"    Direction: {analysis['direction']}")
    print(f"    ATR: {analysis['atr']:.5f}")
    print(f"    SL Distance: {analysis['sl_distance']:.5f}")
    print(f"    TP Distance: {analysis['tp_distance']:.5f}")
    print(f"    Brain Count: {len(analysis['brain_scores'])}")

    assert analysis["score"] >= 60, f"Expected high score for uptrend, got {analysis['score']}"
    assert analysis["direction"] == "BUY"
    assert len(analysis["brain_scores"]) == 16
    print("✅ SignalEngine tests PASSED!")


if __name__ == "__main__":
    test_risk_manager_lot_calculation()
    test_signal_engine()
    print("\n🎉 ALL VERIFICATION TESTS PASSED SUCCESSFULLY!")
