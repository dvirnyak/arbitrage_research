import pytest
from unittest.mock import AsyncMock, MagicMock
from arbitrage_system.ingestion.twelve_data_client import TwelveDataClient

@pytest.mark.asyncio
async def test_twelve_data_parsing(mocker):
    # Mock aiohttp response
    mock_json = {
        "symbol": "AAPL",
        "bid": "150.00",
        "ask": "150.10",
        "close": "150.05",
        "timestamp": 1234567890
    }
    
    # Complex mocking of aiohttp ClientSession context manager
    mock_response = AsyncMock()
    mock_response.json.return_value = mock_json
    
    # Mock the response context manager: async with session.get() as response
    mock_get_ctx = AsyncMock()
    mock_get_ctx.__aenter__.return_value = mock_response
    mock_get_ctx.__aexit__.return_value = None
    
    # Mock the session context manager: async with aiohttp.ClientSession() as session
    mock_session = MagicMock() # Session itself is NOT async, its context manager methods are
    mock_session.__aenter__.return_value = mock_session
    mock_session.__aexit__.return_value = None
    
    # session.get() is a sync method returning an async context manager
    mock_session.get.return_value = mock_get_ctx

    mocker.patch("aiohttp.ClientSession", return_value=mock_session)
    
    client = TwelveDataClient({'key': 'fake'})
    snapshot = await client.get_ticker("AAPL")
    
    assert snapshot.symbol == "AAPL"
    assert snapshot.bid == 150.0
    assert snapshot.ask == 150.1
    assert snapshot.exchange == "us_stock"

