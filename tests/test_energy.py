"""F7 : batterie, tarifs et politiques."""

import pytest

from robohive.core.config import BatteryConfig, EnergyConfig
from robohive.energy.battery import Battery
from robohive.energy.policies import EnergyContext, OpportunisticPolicy, PredictivePolicy, ThresholdPolicy
from robohive.energy.tariffs import is_offpeak, price


def context(**changes):
    values = dict(hour=12.0, demand_now=1.0, demand_peak=1.0, hours_to_peak=0.0, offpeak_price=False, operational=12,
                  charging=0, queue=0, open_tasks=5)
    return EnergyContext(**(values | changes))


def test_charge_slows_down_after_the_knee():
    config = BatteryConfig()
    assert Battery(config, 50).charge_rate() == config.charge_fast
    assert Battery(config, 90).charge_rate() < config.charge_fast
    assert Battery(config, 80).ticks_to(99.5) > 0.5 * Battery(config, 20).ticks_to(80)


def test_drain_depends_on_activity_and_never_goes_negative():
    def after(**activity):
        battery = Battery(BatteryConfig(), 50)
        battery.drain(**activity)
        return battery.soc

    idle = after(moved=False, loaded=False, working=False)
    assert after(moved=True, loaded=True, working=False) < after(moved=True, loaded=False, working=False) < idle
    empty = Battery(BatteryConfig(), 0.001)
    empty.drain(True, True, False)
    assert empty.soc == 0 and empty.empty


def test_offpeak_crosses_midnight():
    config = EnergyConfig()
    assert is_offpeak(23, config) and is_offpeak(3, config) and not is_offpeak(12, config)
    assert price(3, config) < price(12, config)


def test_threshold_policy_ignores_the_forecast():
    policy = ThresholdPolicy(EnergyConfig())
    assert policy.decide(25, context(demand_peak=5)).action == "work"
    assert policy.decide(19, context()).target == 100


def test_opportunistic_policy_uses_quiet_moments():
    policy = OpportunisticPolicy(EnergyConfig())
    assert policy.decide(60, context(open_tasks=0)).action == "charge"
    assert policy.decide(60, context(open_tasks=3)).action == "work"


def test_predictive_policy_charges_before_the_peak():
    policy = PredictivePolicy(EnergyConfig())
    decision = policy.decide(60, context(demand_peak=2.5, hours_to_peak=1.5))
    assert decision.action == "charge" and "pic prévu" in decision.reason


@pytest.mark.parametrize("charging", [3, 6, 11])
def test_predictive_policy_keeps_enough_robots(charging):
    """Trop de robots déjà en charge : la règle de disponibilité interdit d'en ajouter un."""
    policy = PredictivePolicy(EnergyConfig())
    assert policy.decide(60, context(demand_peak=2.5, demand_now=1.2, charging=charging)).action == "work"


def test_number_of_chargers_is_respected(make_engine):
    """Le réglage agit vraiment, et une valeur impossible est refusée au lieu d'être ignorée."""
    engine = make_engine("journee_type", {"fleet": {"n_chargers": 2}})
    assert sum(len(s.spots) for s in engine.stations) == 2
    with pytest.raises(ValueError, match="places de recharge"):
        make_engine("journee_type", {"fleet": {"n_chargers": 8}})
