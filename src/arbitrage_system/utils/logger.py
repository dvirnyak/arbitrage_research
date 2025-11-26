import logging

def setup_logger(name: str = "arbitrage_system", level: str = "INFO"):
    logging.basicConfig(
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        level=getattr(logging, level.upper())
    )
    return logging.getLogger(name)


