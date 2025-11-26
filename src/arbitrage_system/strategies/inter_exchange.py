from .base import BaseStrategy, Signal
from ..ingestion.base import MarketSnapshot
from typing import Dict, Optional
import time
import logging

logger = logging.getLogger("strategy.inter_ex")

class InterExchangeStrategy(BaseStrategy):
    def __init__(self, config):
        super().__init__(config)
        self.prices: Dict[str, Dict[str, MarketSnapshot]] = {} # {symbol: {exchange: snapshot}}
        self.min_spread = config.get('min_spread_pct', 0.5)

    async def on_market_data(self, snapshot: MarketSnapshot) -> Optional[Signal]:
        sym = snapshot.symbol
        exc = snapshot.exchange
        
        if sym not in self.prices:
            self.prices[sym] = {}
            
        self.prices[sym][exc] = snapshot
        
        # Compare with other exchanges
        for other_exc, other_snap in self.prices[sym].items():
            if other_exc == exc: continue
            
            # Check freshness
            if abs(snapshot.timestamp - other_snap.timestamp) > 10:
                continue
                
            # Arb Calculation
            # Case 1: Buy Here (Ask), Sell There (Bid)
            profit_1 = (other_snap.bid - snapshot.ask) / snapshot.ask * 100
            
            # Case 2: Buy There (Ask), Sell Here (Bid)
            profit_2 = (snapshot.bid - other_snap.ask) / other_snap.ask * 100
            
            best_profit = max(profit_1, profit_2)
            
            if best_profit > self.min_spread:
                direction = f"Buy {exc} -> Sell {other_exc}" if profit_1 > profit_2 else f"Buy {other_exc} -> Sell {exc}"
                return Signal(
                    strategy_name="InterExchange",
                    timestamp=time.time(),
                    asset=sym,
                    action=direction,
                    roi_estimate=best_profit,
                    meta={
                        "ex1": exc, "price1": snapshot.last,
                        "ex2": other_exc, "price2": other_snap.last
                    }
                )
        return None


