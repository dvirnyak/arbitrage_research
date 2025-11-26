from .base import BaseStrategy, Signal
from ..ingestion.base import MarketSnapshot
from typing import Dict, Optional, List
import time
import logging
import re

logger = logging.getLogger("strategy.calendar")

class CalendarSpreadStrategy(BaseStrategy):
    def __init__(self, config):
        super().__init__(config)
        self.futures: Dict[str, MarketSnapshot] = {}
        self.min_spread = config.get('min_spread_pct', 0.5)
        self.min_days_diff = config.get('min_days_diff', 7)

    def _get_expiry(self, symbol: str) -> Optional[str]:
        # Binance format often: BTCUSDT_230929
        # CCXT normalized: BTC/USDT:USDT-230929
        match = re.search(r'[_-](\d{6})', symbol)
        return match.group(1) if match else None

    async def on_market_data(self, snapshot: MarketSnapshot) -> Optional[Signal]:
        symbol = snapshot.symbol
        expiry = self._get_expiry(symbol)
        
        if not expiry:
            return None
            
        self.futures[symbol] = snapshot
        
        # Find Base Asset (e.g. BTC)
        base_asset = symbol.split('/')[0] if '/' in symbol else symbol.split('_')[0]
        
        # Find other futures for same base asset
        candidates = [s for s in self.futures if base_asset in s and s != symbol]
        
        for other_sym in candidates:
            other_snapshot = self.futures[other_sym]
            other_expiry = self._get_expiry(other_sym)
            
            if not other_expiry: continue
            
            # Compare Prices
            # Strategy: Buy Cheaper (usually Near), Sell Expensive (usually Far) -> Contango
            # Or Arbitrage if mispriced
            
            spread = snapshot.bid - other_snapshot.ask # Sell this, Buy other
            spread_pct = (spread / other_snapshot.ask) * 100
            
            if abs(spread_pct) > self.min_spread:
                action = "SELL_NEAR_BUY_FAR" if spread_pct > 0 else "BUY_NEAR_SELL_FAR"
                
                # Simple timestamp freshness check
                if abs(snapshot.timestamp - other_snapshot.timestamp) > 60:
                    continue

                return Signal(
                    strategy_name="CalendarSpread",
                    timestamp=time.time(),
                    asset=f"{symbol}|{other_sym}",
                    action=action,
                    roi_estimate=abs(spread_pct),
                    meta={
                        "leg1": symbol, "leg1_price": snapshot.bid,
                        "leg2": other_sym, "leg2_price": other_snapshot.ask,
                        "spread_pct": spread_pct
                    }
                )
        return None
