from engine.delta import compute_delta, Alert

PREV = {"rates": {"vix": {"value": 18.0}}, "crypto": {"fear_greed": {"value": 45}}}
CURR_HIGH_VIX = {"rates": {"vix": {"value": 27.0}}, "crypto": {"fear_greed": {"value": 45}}}
CURR_EXTREME_FEAR = {"rates": {"vix": {"value": 18.0}}, "crypto": {"fear_greed": {"value": 16}}}

def test_vix_spike_triggers_alert():
    alerts = compute_delta(CURR_HIGH_VIX, PREV)
    vix_alerts = [a for a in alerts if a.field == "rates.vix.value"]
    assert len(vix_alerts) == 1
    assert vix_alerts[0].severity == "high"

def test_extreme_fear_triggers_alert():
    alerts = compute_delta(CURR_EXTREME_FEAR, PREV)
    fg_alerts = [a for a in alerts if a.field == "crypto.fear_greed.value"]
    assert len(fg_alerts) == 1

def test_no_change_no_alerts():
    alerts = compute_delta(PREV, PREV)
    assert alerts == []
