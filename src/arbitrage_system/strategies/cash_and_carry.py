from .base import BaseStrategy, Signal
from ..ingestion.base import MarketSnapshot
from typing import Dict, Optional, List
import time
import logging

logger = logging.getLogger("strategy.cash_carry")

class CashAndCarryStrategy(BaseStrategy):
    def __init__(self, config):
        super().__init__(config)
        self.spot_prices: Dict[str, MarketSnapshot] = {}
        self.futures_prices: Dict[str, MarketSnapshot] = {}
        self.min_spread = config.get('min_spread_pct', 0.5)

    async def on_market_data(self, snapshot: MarketSnapshot) -> Optional[Signal]:
        symbol = snapshot.symbol
        
        # Store data based on symbol pattern
        # Simplified heuristic: "BTC/USDT" vs "BTC/USDT:USDT"
        if ":" in symbol: 
            self.futures_prices[symbol] = snapshot
            # Try to find matching spot
            asset_base = symbol.split(':')[0] # "BTC/USDT"
            spot_sym = asset_base 
            fut_sym = symbol
        else:
            self.spot_prices[symbol] = snapshot
            # Try to find matching future
            spot_sym = symbol
            fut_sym = f"{symbol}:USDT" # Often how CCXT denotes linear perps on Binance
            # Also check for quarterly futures if needed
            
        # Check for Arb
        if spot_sym in self.spot_prices and fut_sym in self.futures_prices:
            spot = self.spot_prices[spot_sym]
            fut = self.futures_prices[fut_sym]

            # Stale check (e.g. > 10 seconds old)
            if abs(spot.timestamp - fut.timestamp) > 10.0:
                return None
            
            # Validation
            if not spot.ask or not fut.bid or spot.ask <= 0 or fut.bid <= 0:
                return None

            # Calculate Spread: (Future Bid - Spot Ask) / Spot Ask
            # We buy Spot (at Ask) and Sell Future (at Bid)
            spread_pct = ((fut.bid - spot.ask) / spot.ask) * 100

            if spread_pct > self.min_spread:
                logger.info(f"Opportunity {spot_sym}: Spread {spread_pct:.2f}%")
                return Signal(
                    strategy_name="CashAndCarry",
                    timestamp=time.time(),
                    asset=spot_sym,
                    action="BUY_SPOT_SELL_FUTURE",
                    roi_estimate=spread_pct,
                    meta={
                        "spot_price": spot.ask,
                        "future_price": fut.bid,
                        "spot_ts": spot.timestamp,
                        "fut_ts": fut.timestamp
                    }
                )
        
        return None
