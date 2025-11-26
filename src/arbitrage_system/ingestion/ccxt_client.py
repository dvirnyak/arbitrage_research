import ccxt.async_support as ccxt
from typing import Dict, Any
import time
from .base import BaseClient, MarketSnapshot

class CryptoClient(BaseClient):
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        exchange_id = config.get('exchange_id', 'binance')
        exchange_class = getattr(ccxt, exchange_id)
        # Only set API keys if they exist and are not placeholders
        api_key = config.get('api_key')
        secret = config.get('secret')
        exchange_config = {'enableRateLimit': True}
        
        if api_key and not api_key.startswith(('your_', '$', '')):
            exchange_config['apiKey'] = api_key
            exchange_config['secret'] = secret
            
        self.exchange = exchange_class(exchange_config)

    async def connect(self):
        await self.exchange.load_markets()

    async def get_ticker(self, symbol: str) -> MarketSnapshot:
        ticker = await self.exchange.fetch_ticker(symbol)
        
        funding_rate = None
        if 'fundingRate' in ticker:
             funding_rate = ticker['fundingRate']
        
        # Try to fetch funding rate separately if not in ticker and it is a future
        # This is simplified; in production you'd have a separate streams loop
        if funding_rate is None and ":" in symbol:
             try:
                 fr_data = await self.exchange.fetch_funding_rate(symbol)
                 funding_rate = fr_data['fundingRate']
             except:
                 pass # Not all exchanges support this or it might fail

        return MarketSnapshot(
            timestamp=time.time(),
            exchange=self.exchange.id,
            symbol=symbol,
            bid=ticker['bid'],
            ask=ticker['ask'],
            bid_vol=ticker.get('bidVolume', 0),
            ask_vol=ticker.get('askVolume', 0),
            last=ticker['last'],
            funding_rate=funding_rate
        )

    async def close(self):
        await self.exchange.close()

