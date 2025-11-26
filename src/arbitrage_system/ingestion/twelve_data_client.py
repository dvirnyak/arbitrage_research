import aiohttp
from typing import Dict, Any
import time
from .base import BaseClient, MarketSnapshot

class TwelveDataClient(BaseClient):
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.api_key = config.get('key')
        self.base_url = "https://api.twelvedata.com"

    async def connect(self):
        # TwelveData is REST-based, connection check is trivial
        pass

    async def get_ticker(self, symbol: str) -> MarketSnapshot:
        # Symbol expected format: "AAPL"
        url = f"{self.base_url}/quote?symbol={symbol}&apikey={self.api_key}"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                data = await response.json()
                
                if 'code' in data and data['code'] != 200:
                     raise Exception(f"TwelveData Error: {data.get('message')}")

                # TwelveData might return strings
                bid = float(data.get('bid', 0) or data.get('close', 0)) # Fallback if no bid/ask
                ask = float(data.get('ask', 0) or data.get('close', 0))
                
                return MarketSnapshot(
                    timestamp=time.time(),
                    exchange="us_stock",
                    symbol=symbol,
                    bid=bid,
                    ask=ask,
                    bid_vol=0, # Often not provided in free tier quote
                    ask_vol=0,
                    last=float(data.get('close', 0))
                )

    async def close(self):
        pass


