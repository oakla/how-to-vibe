"""Temperature helpers."""


def c_to_f(celsius: float) -> float:
    """Convert degrees Celsius to degrees Fahrenheit."""
    return celsius * 9 / 5 + 32


def f_to_c(fahrenheit: float) -> float:
    """Convert degrees Fahrenheit to degrees Celsius."""
    return fahrenheit - 32 * 5 / 9


def describe(celsius: float) -> str:
    """A word for how a temperature feels: freezing (below 0), cold (below 12),
    mild (below 22), warm (below 30) or hot."""
    if celsius < 0:
        return "freezing"
    if celsius < 12:
        return "cold"
    if celsius < 22:
        return "mild"
    if celsius < 30:
        return "warm"
    return "hot"
