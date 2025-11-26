import pytest
from arbitrage_system.strategies.cash_and_carry import CashAndCarryStrategy
from arbitrage_system.ingestion.base import MarketSnapshot
import time

@pytest.mark.asyncio
async def test_cash_carry_signal_generation():
    config = {'min_spread_pct': 1.0}
    strategy = CashAndCarryStrategy(config)
    
    ts = time.time()
    
    # 1. Spot Update (Price 100)
    spot = MarketSnapshot(
        timestamp=ts, exchange="binance", symbol="BTC/USDT",
        bid=99.9, ask=100.0, bid_vol=1, ask_vol=1
    )
    
    # 2. Future Update (Price 102) -> Spread 2%
    fut = MarketSnapshot(
        timestamp=ts, exchange="binance", symbol="BTC/USDT:USDT",
        bid=102.0, ask=102.1, bid_vol=1, ask_vol=1
    )
    
    # Feed spot first
    signal1 = await strategy.on_market_data(spot)
    assert signal1 is None # No future yet
    
    # Feed future
    signal2 = await strategy.on_market_data(fut)
    
    assert signal2 is not None
    assert signal2.strategy_name == "CashAndCarry"
    assert signal2.roi_estimate == 2.0 # (102 - 100)/100 = 0.02 = 2%

@pytest.mark.asyncio
async def test_cash_carry_no_signal_small_spread():
    config = {'min_spread_pct': 5.0} # High threshold
    strategy = CashAndCarryStrategy(config)
    ts = time.time()
    
    spot = MarketSnapshot(timestamp=ts, exchange="binance", symbol="BTC/USDT", bid=99, ask=100, bid_vol=1, ask_vol=1)
    fut = MarketSnapshot(timestamp=ts, exchange="binance", symbol="BTC/USDT:USDT", bid=101, ask=102, bid_vol=1, ask_vol=1)
    
    await strategy.on_market_data(spot)
    signal = await strategy.on_market_data(fut)
    
    assert signal is None # Spread 1% < 5%
