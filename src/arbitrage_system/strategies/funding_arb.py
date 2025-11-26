from .base import BaseStrategy, Signal, MarketSnapshot
import time
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger("strategy.funding")

class FundingArbitrageStrategy(BaseStrategy):
    """
    Strategy 3: Carry Trade (Funding Rate Arbitrage).
    
    Logic:
    - Long Spot + Short Perpetual Future
    - Profit source: Positive Funding Rate paid by Longs to Shorts
    - Condition: Funding Rate > Threshold
    """
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        # Minimum Annual Percentage Yield to trigger signal
        self.min_annual_rate_pct = config.get('min_annual_rate_pct', 20.0) 
        self.funding_interval_hours = config.get('funding_interval_hours', 8)

    async def on_market_data(self, snapshot: MarketSnapshot) -> Optional[Signal]:
        # We need funding rate data. 
        # Usually attached to the Perpetual Future snapshot.
        
        if snapshot.funding_rate is None:
            return None
            
        # snapshot.funding_rate is usually the rate per interval (e.g. 0.0001 for 0.01%)
        rate = snapshot.funding_rate
        
        # Calculate Annualized Yield
        # APY = rate * (24 / interval) * 365
        intervals_per_day = 24 / self.funding_interval_hours
        apy_decimal = rate * intervals_per_day * 365
        apy_pct = apy_decimal * 100
        
        if apy_pct > self.min_annual_rate_pct:
            # We found a high funding rate!
            # Strategy: Short this Perp, Long the underlying Spot.
            
            logger.info(f"High Funding on {snapshot.symbol}: {apy_pct:.2f}% APY")
            
            return Signal(
                strategy_name="FundingCarry",
                timestamp=time.time(),
                asset=snapshot.symbol,
                action="LONG_SPOT_SHORT_PERP",
                roi_estimate=apy_pct, # This is annualized ROI
                meta={
                    "funding_rate_interval": rate,
                    "apy": apy_pct,
                    "price": snapshot.last
                }
            )
            
        return None


