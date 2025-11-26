import ccxt.async_support as ccxt
from typing import List, Dict, Any
import asyncio
import time
from .base import DataSource, MarketSnapshot

class CryptoClient(DataSource):
    def __init__(self, exchange_id: str, credentials: Dict[str, Any]):
        super().__init__(exchange_id, credentials)
        exchange_class = getattr(ccxt, exchange_id)
        self.exchange = exchange_class({
            'apiKey': credentials.get('api_key'),
            'secret': credentials.get('secret'),
            'enableRateLimit': True,
            'options': {'defaultType': 'future'} # Default to futures for easier funding rate access
        })

    async def connect(self):
        await self.exchange.load_markets()

    async def close(self):
        await self.exchange.close()

    async def fetch_ticker(self, symbol: str) -> MarketSnapshot:
        ticker = await self.exchange.fetch_ticker(symbol)
        
        # Try to get funding rate if available (common in futures)
        funding_rate = None
        if 'info' in ticker and 'lastFundingRate' in ticker['info']:
             # Binance specific field, logic might need adjustment per exchange
             funding_rate = float(ticker['info']['lastFundingRate'])

        return MarketSnapshot(
            timestamp=time.time(),
            exchange=self.name,
            symbol=symbol,
            bid=ticker['bid'],
            ask=ticker['ask'],
            bid_vol=ticker.get('bidVolume'),
            ask_vol=ticker.get('askVolume'),
            last=ticker['last'],
            funding_rate=funding_rate
        )

    async def get_available_symbols(self) -> List[str]:
        if not self.exchange.markets:
            await self.exchange.load_markets()
        return list(self.exchange.markets.keys())

