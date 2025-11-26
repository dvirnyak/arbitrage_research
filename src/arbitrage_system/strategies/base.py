from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from ..ingestion.base import MarketSnapshot

@dataclass
class Signal:
    strategy_name: str
    timestamp: float
    asset: str
    action: str # "BUY_SPOT_SELL_FUTURE"
    roi_estimate: float
    meta: Dict[str, Any]

class BaseStrategy(ABC):
    def __init__(self, config: Dict[str, Any]):
        self.config = config

    @abstractmethod
    async def on_market_data(self, snapshot: MarketSnapshot) -> Optional[Signal]:
        """
        Process a new market data update. 
        Returns a Signal if an opportunity is found, else None.
        """
        pass
