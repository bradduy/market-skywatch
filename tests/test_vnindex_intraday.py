# tests/test_vnindex_intraday.py
from datetime import datetime, timezone, timedelta
import pytest

ICT = timezone(timedelta(hours=7))

def _ict(weekday, hour, minute):
    """Build a timezone-aware datetime in ICT for the given weekday (0=Mon)."""
    # Find a Monday: 2026-03-16 is a Monday
    base = datetime(2026, 3, 16, tzinfo=ICT)
    day = base + timedelta(days=weekday)
    return day.replace(hour=hour, minute=minute, second=0)

def test_market_open_weekday_morning():
    from sweep.sources.vnindex_intraday import is_market_hours
    assert is_market_hours(_ict(0, 9, 0)) is True   # Mon 09:00

def test_market_open_weekday_midday():
    from sweep.sources.vnindex_intraday import is_market_hours
    assert is_market_hours(_ict(2, 11, 30)) is True  # Wed 11:30

def test_market_closed_at_cutoff():
    from sweep.sources.vnindex_intraday import is_market_hours
    assert is_market_hours(_ict(1, 14, 31)) is False  # Tue 14:31

def test_market_closed_weekend():
    from sweep.sources.vnindex_intraday import is_market_hours
    assert is_market_hours(_ict(5, 10, 0)) is False   # Sat 10:00

def test_market_closed_before_open():
    from sweep.sources.vnindex_intraday import is_market_hours
    assert is_market_hours(_ict(3, 8, 59)) is False   # Thu 08:59
