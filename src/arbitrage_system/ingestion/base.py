from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Dict, Any
import time

@dataclass
class MarketSnapshot:
    timestamp: float
    exchange: str
    symbol: str
    bid: float
    ask: float
    bid_vol: float
    ask_vol: float
    last: Optional[float] = None
    funding_rate: Optional[float] = None

class BaseClient(ABC):
    def __init__(self, config: Dict[str, Any]):
        self.config = config

    @abstractmethod
    async def connect(self):
        pass

    @abstractmethod
    async def get_ticker(self, symbol: str) -> MarketSnapshot:
        pass
        
    @abstractmethod
    async def close(self):
        pass
