"""Pure ascent and orbit insertion calculations, SI units."""

import math


def clamp(value, lower, upper):
    """Limit a value to the given interval."""
    return max(lower, min(upper, value))


def norm(vector):
    """Return the Euclidean vector norm."""
    return math.hypot(*vector)


def angle_error(target, actual):
    """Return the shortest signed angular difference in degrees."""
    return (target - actual + 180) % 360 - 180


def circularization_dv(mu, ra, semi_major_axis, rp_target):
    """Calculate the velocity increment to reach the target periapsis."""
    desired = math.sqrt(mu * (2 / ra - 2 / (ra + rp_target)))
    actual = math.sqrt(max(0, mu * (2 / ra - 1 / semi_major_axis)))
    return max(0, desired - actual)


def burn_duration(mass, thrust, isp, dv):
    """Calculate burn time using the rocket equation and constant thrust."""
    if min(mass, thrust, isp) <= 0:
        raise ValueError("Для импульса нужны положительные масса, тяга и Isp")
    ve = isp * 9.80665
    return mass * ve / thrust * (-math.expm1(-dv / ve))
