"""Расчёт первых 200 с выведения Columbia в KSP (неподвижный Кербин)."""

import csv
import math
from bisect import bisect_right
from pathlib import Path

from . import data
from .data import R, MU, H_ATM, RHO0, H


DT = 0.2
DT_CHECK = 0.1
T_END = 200.0


def density(h):
    # (14), (15): экспоненциальная атмосфера с границей 70 км.
    if h >= H_ATM:
        return 0.0
    return RHO0 * math.exp(-h / H)


def gravity(x, y):
    # (1), (6)–(8): проекции ускорения тяготения (F_тяж / m).
    r = math.hypot(x, y)
    return -MU * x / r**3, -MU * y / r**3


def thrust(inputs):
    # (10), (11): сумма тяг групп и восстановленный угол от оси x.
    theta = inputs["theta"]
    if theta is None:
        return 0.0, 0.0
    force = inputs["thrust"]
    return force * math.cos(theta), force * math.sin(theta)


def aerodynamics(h, vx, vy, cd_area, cl_area):
    # (2), (3), (14)–(16): скорость относительно воздуха, напор и силы.
    v = math.hypot(vx, vy)
    rho = density(h)
    q = rho * v**2 / 2
    drag = q * cd_area
    lift = q * cl_area
    if v == 0 or rho == 0:
        return rho, q, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

    # (17), (18): сопротивление против скорости, подъёмная сила по нормали.
    dx, dy = -drag * vx / v, -drag * vy / v
    lx, ly = -lift * vy / v, lift * vx / v
    return rho, q, drag, lift, dx, dy, lx, ly


def derivatives(t, z, prepared, mode_index):
    x, y, vx, vy, m = z
    inputs = data.inputs_at(prepared, t, mode_index)
    dm = -inputs["flow"]  # (12), (19г)

    # До снятия с опор положение и скорость постоянны, топливо расходуется.
    if inputs["on_pad"]:
        return 0.0, 0.0, 0.0, 0.0, dm

    h = math.hypot(x, y) - R  # (1)
    gx, gy = gravity(x, y)
    tx, ty = thrust(inputs)
    _, _, _, _, dx, dy, lx, ly = aerodynamics(
        h, vx, vy, inputs["cd_area"], inputs["cl_area"]
    )

    # (9), (19а)–(19г): второй закон Ньютона и система пяти ОДУ.
    ax = (tx + dx + lx) / m + gx
    ay = (ty + dy + ly) / m + gy
    return vx, vy, ax, ay, dm


def rk4(f, t, z, dt):
    """Один шаг классического RK4 для вектора состояния z."""
    k1 = f(t, z)  # (21а)
    z2 = tuple(zi + dt * ki / 2 for zi, ki in zip(z, k1))
    k2 = f(t + dt / 2, z2)  # (21б)
    z3 = tuple(zi + dt * ki / 2 for zi, ki in zip(z, k2))
    k3 = f(t + dt / 2, z3)  # (21в)
    z4 = tuple(zi + dt * ki for zi, ki in zip(z, k3))
    k4 = f(t + dt, z4)  # (21г)
    return tuple(zi + dt * (a + 2*b + 2*c + d) / 6
                 for zi, a, b, c, d in zip(z, k1, k2, k3, k4))  # (22)


def snapshot(t, z, prepared, mode_index, side="after"):
    """Одна строка расчёта для графиков и проверки."""
    x, y, vx, vy, m = z
    r = math.hypot(x, y)  # (1)
    h = r - R
    v = math.hypot(vx, vy)  # (2), (3)
    v_vertical = (x*vx + y*vy) / r  # (4), (5)
    v_horizontal = (y*vx - x*vy) / r
    inputs = data.inputs_at(prepared, t, mode_index)
    rho, q, drag, lift, dx, dy, lx, ly = aerodynamics(
        h, vx, vy, inputs["cd_area"], inputs["cl_area"]
    )
    tx, ty = thrust(inputs)
    return dict(t=t, side=side, mode=mode_index, config=inputs["config"],
                on_pad=inputs["on_pad"], x=x, y=y, vx=vx, vy=vy, m=m,
                r=r, h=h, v=v, v_vertical=v_vertical, v_horizontal=v_horizontal,
                rho=rho, q=q, drag=drag, lift=lift,
                drag_x=dx, drag_y=dy, lift_x=lx, lift_y=ly,
                thrust=inputs["thrust"], flow=inputs["flow"],
                theta_rad=inputs["theta"], thrust_x=tx, thrust_y=ty,
                cd_area=inputs["cd_area"], cl_area=inputs["cl_area"])


def simulate(prepared, dt=DT, t_end=T_END):
    """Расчёт с базовым шагом dt и точным учётом границ режимов."""
    # (20): начальные условия из первой строки текущего flight.csv.
    z = (prepared["x0"], prepared["y0"], prepared["vx0"],
         prepared["vy0"], prepared["m0"])
    mode_times = prepared["mode_times"]
    separations = {event["t"]: event["mass"]
                   for event in prepared["separations"]}

    # Узлы интерполяции делим точно, чтобы не пересекать изломы входных рядов.
    # Основная сетка сохраняется, в том числе общие точки для dt=0.2 и 0.1.
    times = {round(i * dt, 12) for i in range(math.floor(t_end / dt) + 1)}
    times.update(row["t"] for row in prepared["rows"] if row["t"] <= t_end)
    times.update(t for t in mode_times if t <= t_end)
    times.update(t for t in separations if t <= t_end)
    times.add(t_end)
    times = sorted(times)

    mode_index = 0
    result = [snapshot(0.0, z, prepared, mode_index)]
    for t, next_t in zip(times, times[1:]):
        # Все четыре подшага используют один режим, в том числе k4 на его границе.
        # Новая тяга и расход вступают в силу только после завершения интервала.
        def f(stage_t, stage_z):
            return derivatives(stage_t, stage_z, prepared, mode_index)

        z = rk4(f, t, z, next_t - t)
        if next_t in separations:
            result.append(snapshot(next_t, z, prepared, mode_index, side="before"))
            x, y, vx, vy, m = z
            # (13): мгновенный сброс массы; координаты и скорость непрерывны.
            z = (x, y, vx, vy, m - separations[next_t])

        mode_index = bisect_right(mode_times, next_t) - 1
        result.append(snapshot(next_t, z, prepared, mode_index))

    return result


def save_results(rows, path):
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def verify(rows, prepared):
    """Проверки физики, не зависящие от совпадения с KSP."""
    initial = rows[0]
    for a, b in zip(rows, rows[1:]):
        assert b["m"] <= a["m"] + 1e-8, "Масса увеличилась"
    for row in rows:
        assert row["m"] > 0, "Неположительная масса"
        if row["on_pad"]:
            assert all(row[k] == initial[k] for k in ("x", "y", "vx", "vy"))
        if row["h"] >= H_ATM:
            assert row["rho"] == row["q"] == row["drag"] == row["lift"] == 0
        # Скалярное произведение сопротивления со скоростью <= 0;
        # подъёмная сила перпендикулярна скорости (с учётом округления).
        assert row["vx"]*row["drag_x"] + row["vy"]*row["drag_y"] <= 1e-8
        assert math.isclose(row["vx"]*row["lift_x"], -row["vy"]*row["lift_y"],
                            rel_tol=1e-12, abs_tol=1e-8)

    for event in prepared["separations"]:
        before, after = [row for row in rows if row["t"] == event["t"]]
        assert math.isclose(before["m"] - after["m"], event["mass"], abs_tol=1e-8)
        assert all(before[k] == after[k] for k in ("x", "y", "vx", "vy"))
        print(f"{event['name']}: {event['t']:.6f} s, mass jump = "
              f"{before['m'] - after['m']:.3f} kg")


def compare_steps(main, check):
    """Максимальные разности строго на совпадающих временных отсчётах."""
    fine = {(row["t"], row["side"]): row for row in check}
    common = [(row, fine[(row["t"], row["side"])]) for row in main]
    print(f"Common samples: {len(common)} (including separation sides)")
    for key, unit in (("h", "m"), ("v", "m/s"), ("m", "kg"), ("x", "m"), ("y", "m")):
        difference = max(abs(a[key] - b[key]) for a, b in common)
        print(f"max |delta {key}| = {difference:.9f} {unit}")


def main():
    prepared = data.load()
    folder = Path(prepared["source"]).parent
    data.save_prepared(prepared, folder / "thrust-prepared.csv")
    main_rows = simulate(prepared, DT)
    check_rows = simulate(prepared, DT_CHECK)
    print("Checks, dt = 0.2 s:")
    verify(main_rows, prepared)
    print("Checks, dt = 0.1 s:")
    verify(check_rows, prepared)

    measured = prepared["rows"][-1]
    t = measured["t"]
    coarse = next(row for row in main_rows if row["t"] == t)
    fine = next(row for row in check_rows if row["t"] == t)
    print(f"\nKSP comparison at t = {t:.9f} s:")
    print("quantity            KSP           dt=0.2           dt=0.1       error(%)")
    for key, unit in (("h", "m"), ("v", "m/s"), ("m", "kg")):
        error = 100 * (coarse[key] - measured[key]) / measured[key]
        print(f"{key + ' (' + unit + ')':12s} {measured[key]:14.6f} "
              f"{coarse[key]:16.6f} {fine[key]:16.6f} {error:+12.6f}")

    print("\nStep convergence:")
    compare_steps(main_rows, check_rows)
    save_results(main_rows, folder / "model-dt-0.2.csv")
    save_results(check_rows, folder / "model-dt-0.1.csv")
    print("\nSaved: thrust-prepared.csv, model-dt-0.2.csv, model-dt-0.1.csv")


if __name__ == "__main__":
    main()
