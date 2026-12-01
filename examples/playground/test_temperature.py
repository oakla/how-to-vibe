import pytest

from temperature import c_to_f, describe, f_to_c


def test_c_to_f():
    assert c_to_f(100) == 212
    assert c_to_f(0) == 32


def test_f_to_c():
    assert f_to_c(212) == pytest.approx(100)
    assert f_to_c(32) == pytest.approx(0)


@pytest.mark.parametrize("celsius, word", [(-5, "freezing"), (5, "cold"), (15, "mild"), (25, "warm"), (35, "hot")])
def test_describe(celsius, word):
    assert describe(celsius) == word
