import asyncio
import logging
from arbitrage_system.config import load_config
from arbitrage_system.utils.logger import setup_logger
from arbitrage_system.ingestion.ccxt_client import CryptoClient
from arbitrage_system.ingestion.tinkoff_client import TinkoffClient
from arbitrage_system.ingestion.twelve_data_client import TwelveDataClient

async def main():
    logger = setup_logger("runner", "INFO")
    logger.info("Starting Arbitrage System Check...")

    try:
        config = load_config("config/config.yaml")
    except Exception as e:
        logger.critical(f"Failed to load config: {e}")
        return

    # --- TEST 1: TWELVE DATA ---
    if config['exchanges']['us_stock']['enabled']:
        logger.info("--- Testing TwelveData (US Stocks) ---")
        try:
            td_client = TwelveDataClient(config['exchanges']['us_stock'])
            logger.info("Fetching AAPL ticker...")
            snapshot = await td_client.get_ticker("AAPL")
            logger.info(f"SUCCESS: AAPL Price: {snapshot.last} | Bid: {snapshot.bid} | Ask: {snapshot.ask}")
        except Exception as e:
            logger.error(f"TwelveData Failed: {e}")

    # --- TEST 2: T-BANK (MOEX) ---
    if config['exchanges']['moex']['enabled']:
        logger.info("--- Testing T-Bank (MOEX) ---")
        try:
            t_client = TinkoffClient(config['exchanges']['moex'])
            # Use a known liquid Russian stock, e.g., Sberbank (SBER)
            # Note: Tinkoff API might need specific FIGI lookup, this is a smoke test for auth
            logger.info("Connecting to T-Bank...")
            # We try a simple fetch. If FIGI lookup fails, it proves Auth worked at least.
            try:
                snapshot = await t_client.get_ticker("BBG004730N88") # SBER FIGI
                logger.info(f"SUCCESS: SBER Price: {snapshot.last}")
            except Exception as e:
                logger.warning(f"T-Bank Connected but fetch failed (likely FIGI/Symbol issue): {e}")
        except Exception as e:
            logger.error(f"T-Bank Connection Failed: {e}")

    # --- TEST 3: BINANCE (Public) ---
    logger.info("--- Testing Binance (Public) ---")
    try:
        binance = CryptoClient(config['exchanges']['binance'])
        await binance.connect()
        snapshot = await binance.get_ticker("BTC/USDT")
        logger.info(f"SUCCESS: BTC Price: {snapshot.ask}")
        await binance.close()
    except Exception as e:
        logger.error(f"Binance Failed: {e}")

    logger.info("System Check Complete.")

if __name__ == "__main__":
    asyncio.run(main())
