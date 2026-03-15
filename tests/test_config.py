from config import Settings

def test_defaults():
    s = Settings()
    assert s.port == 8000
    assert s.sweep_interval_minutes == 15
    assert s.price_refresh_seconds == 60
    assert s.crypto_watchlist == ["BTC", "ETH", "BNB", "SOL", "XRP"]

def test_crypto_watchlist_parsed():
    s = Settings(crypto_watchlist="BTC,ETH")
    assert s.crypto_watchlist == ["BTC", "ETH"]

def test_vn30_watchlist_parsed():
    s = Settings(vn30_watchlist="VIC,VHM")
    assert s.vn30_watchlist == ["VIC", "VHM"]
