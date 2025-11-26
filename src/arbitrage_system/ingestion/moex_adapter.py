from typing import List, Dict, Any
from tinkoff.invest import AsyncClient, InstrumentStatus, InstrumentIdType
from tinkoff.invest.services import InstrumentsService
import time
from .base import DataSource, MarketSnapshot

class TinkoffClient(DataSource):
    def __init__(self, credentials: Dict[str, Any]):
        super().__init__("moex", credentials)
        self.token = credentials.get('token')
        self.client = None
        self.figi_map = {} # Map symbol -> FIGI

    async def connect(self):
        # Tinkoff client is a context manager, but we can simulate persistent connection
        # Ideally, we wrap calls in `async with AsyncClient(...)`
        pass 

    async def close(self):
        pass

    async def _get_figi(self, symbol: str) -> str:
        if not self.token:
            raise ValueError("Tinkoff token not provided")
            
        if symbol in self.figi_map:
            return self.figi_map[symbol]

        async with AsyncClient(self.token) as client:
            # Search for the instrument
            # Note: Symbol format on MOEX might differ (e.g. SBER)
            instruments = await client.instruments.find_instrument(query=symbol)
            for item in instruments.instruments:
                if item.ticker == symbol:
                    self.figi_map[symbol] = item.figi
                    return item.figi
        return None

    async def fetch_ticker(self, symbol: str) -> MarketSnapshot:
        figi = await self._get_figi(symbol)
        if not figi:
            raise ValueError(f"Symbol {symbol} not found on MOEX")

        async with AsyncClient(self.token) as client:
            orderbook = await client.market_data.get_order_book(figi=figi, depth=1)
            
            if not orderbook.bids or not orderbook.asks:
                return None

            # Convert quotation to float (units + nano/1e9)
            def q_to_float(q):
                return q.units + q.nano / 1e9

            best_bid = q_to_float(orderbook.bids[0].price)
            best_ask = q_to_float(orderbook.asks[0].price)
            
            return MarketSnapshot(
                timestamp=time.time(),
                exchange="moex",
                symbol=symbol,
                bid=best_bid,
                ask=best_ask,
                last=(best_bid + best_ask) / 2 # Approximation if last_price not fetched
            )

    async def get_available_symbols(self) -> List[str]:
        # Fetching ALL symbols is heavy, return a subset for now or implement scanning
        return ["SBER", "GAZP", "LKOH"] 

