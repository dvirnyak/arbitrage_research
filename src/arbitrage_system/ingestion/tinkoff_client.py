from typing import Dict, Any
import time
from tinkoff.invest import AsyncClient, CandleInterval
from tinkoff.invest.services import Services
from .base import BaseClient, MarketSnapshot
import os

class TinkoffClient(BaseClient):
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.token = config.get('token')
        self.sandbox = config.get('sandbox', True)
        self.client = None
        self.figi_cache = {} # Symbol -> FIGI map

    async def connect(self):
        # In a real async app we manage the context manager differently
        # For now, we instantiate on demand or keep a session open?
        # Tinkoff AsyncClient is a context manager.
        pass
        
    async def _get_figi(self, symbol: str, client: Services) -> str:
        if symbol in self.figi_cache:
            return self.figi_cache[symbol]
        
        # Find instrument
        # This is a simplified lookup. Real MOEX symbols need mapping.
        instruments = await client.instruments.find_instrument(query=symbol)
        for item in instruments.instruments:
            if item.ticker == symbol:
                self.figi_cache[symbol] = item.figi
                return item.figi
        raise ValueError(f"Symbol {symbol} not found on Tinkoff")

    async def get_ticker(self, symbol: str) -> MarketSnapshot:
        async with AsyncClient(self.token, sandbox_token=self.token if self.sandbox else None) as client:
            figi = await self._get_figi(symbol, client)
            book = await client.market_data.get_order_book(figi=figi, depth=1)
            
            bid = float(book.bids[0].price.units + book.bids[0].price.nano / 1e9) if book.bids else 0.0
            ask = float(book.asks[0].price.units + book.asks[0].price.nano / 1e9) if book.asks else 0.0
            
            return MarketSnapshot(
                timestamp=time.time(),
                exchange="moex",
                symbol=symbol,
                bid=bid,
                ask=ask,
                bid_vol=book.bids[0].quantity if book.bids else 0,
                ask_vol=book.asks[0].quantity if book.asks else 0,
                last=(bid+ask)/2 # Approx
            )

    async def close(self):
        pass


