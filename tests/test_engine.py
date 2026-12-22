import random
from fractions import Fraction as Fr

import pytest

from eatenyet import engine, reference
from eatenyet.docs import sample


@pytest.mark.parametrize("family", ["round", "fund", "antidil"])
def test_two_implementations_agree(family):
    rng = random.Random(7)
    for _ in range(400):
        t = sample(family, rng)
        a, b = engine.SOLVE[family](t), reference.SOLVE[family](t)
        for k in a:
            assert float(a[k]) == pytest.approx(b[k], rel=1e-6, abs=1e-3), (k, t)


def test_exit_agrees_with_pouring():
    rng = random.Random(8)
    for _ in range(25):
        t = sample("exit", rng)
        a, b = engine.exit_(t), reference.exit_(t, 20000)
        for k in a:
            assert float(a[k]) == pytest.approx(b[k], rel=2e-3, abs=float(t["proceeds"]) * 1e-4), (k, t)


def test_post_money_safe_owns_what_it_says():
    """$1m on a $10m post-money cap must own exactly 10% just before the new money and pool."""
    t = dict(founder_shares=9_000_000, granted_options=0, unissued_pool=0, pre_money=20_000_000, new_money=5_000_000, pool_post=0,
             instruments=[dict(amount=1_000_000, cap=10_000_000, discount=0, basis="post")])
    r = engine.round_(t)
    assert r["price_per_share"] == 2 and r["founders_pct"] == Fr(72)


def test_money_is_conserved():
    rng = random.Random(9)
    for _ in range(300):
        t = sample("exit", rng)
        for conv in ((False, False), (True, False), (False, True), (True, True)):
            c, p = engine._pay(t, conv)
            assert c + sum(p) == t["proceeds"] and min([c, *p]) >= 0


def test_full_catch_up_gives_exactly_carry_on_profit():
    t = dict(contributions=[(100, 1)], distribution=200, pref_rate=Fr(8, 100), catch_up=1, carry=Fr(1, 5))
    assert engine.fund(t)["gp_carry"] == 20


def test_ratchet_is_never_kinder_than_weighted_average():
    rng = random.Random(3)
    for _ in range(100):
        t = sample("antidil", rng)
        w, r = engine.antidil({**t, "method": "weighted"}), engine.antidil({**t, "method": "ratchet"})
        assert r["conversion_price"] <= w["conversion_price"] <= Fr(t["old_price"])
