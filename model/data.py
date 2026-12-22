"""Подготовка телеметрии KSP для двумерной модели полёта (0–200 с)."""

import csv
import math
from bisect import bisect_right
from pathlib import Path


FLIGHT = Path(__file__).resolve().parent.parent / "results" / "20261210_030602_687980" / "flight.csv"
R = 600000.0 # радиус кербина
MU = 3.5316e12 # гравитационный параметр
H_ATM = 70000.0 # верхняя граница атмосферы
RHO0 = 1.147 # плостность атмосферы у поверхности
H = 5670.0 # 
Q_MIN = 10.0  # Па: при малом q деление F/q ненадёжно
T_END = 200.0


def read_flight(path):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, delimiter=";")
        first = next(reader)
        ut0 = float(first["ut_s"])
        lon0 = float(first["lon_deg"])
        file.seek(0)
        for raw in csv.DictReader(file, delimiter=";"):
            t = float(raw["ut_s"]) - ut0
            if t > T_END:
                break

            h = float(raw["h_asl_m"])
            m = float(raw["mass_kg"])
            r = R + h
            phi = math.radians(float(raw["lon_deg"]) - lon0)
            x = r * math.sin(phi)
            y = r * math.cos(phi)

            # В модели широтой пренебрегаем, горизонтальное движение — на восток.
            v = float(raw["v_surface_m_s"])
            v_up = float(raw["vertical_m_s"])
            v_east = float(raw["surface_horizontal_m_s"])
            vx = v_up * math.sin(phi) + v_east * math.cos(phi)
            vy = v_up * math.cos(phi) - v_east * math.sin(phi)

            ssme = float(raw["ssme_N"])
            srb = float(raw["srb_N"])
            oms = float(raw["oms_N"])
            flow = (float(raw["ssme_flow_kg_s"]) + float(raw["srb_flow_kg_s"])
                    + float(raw["oms_flow_kg_s"]))

            rows.append(dict(t=t, ut_s=float(raw["ut_s"]), h=h, m=m, r=r,
                             x=x, y=y, v=v, vx=vx, vy=vy,
                             ssme=ssme, srb=srb, oms=oms, thrust=ssme+srb+oms,
                             flow=flow, rho=float(raw["rho_kg_m3"]),
                             q=float(raw["q_Pa"]), drag=float(raw["drag_n"]),
                             lift=float(raw["lift_normal_n"]),
                             srbs=int(raw["srbs_attached"]), et=int(raw["et_attached"]),
                             config=raw["aero_configuration"],
                             phase=raw["phase"]))
    return rows


def interpolate(rows, t, key):
    """Линейная интерполяция; за пределами таблицы — крайнее значение."""
    times = [row["t"] for row in rows]
    i = bisect_right(times, t)
    if i == 0:
        return rows[0][key]
    if i == len(rows):
        return rows[-1][key]
    a, b = rows[i-1], rows[i]
    fraction = (t - a["t"]) / (b["t"] - a["t"])
    return a[key] + fraction * (b[key] - a[key])


def prepare_aero(rows):
    """Cd*S и Cl*S определяем отдельно для каждой конфигурации."""
    aero = {}
    for row in rows:
        config = row["config"]
        if config not in aero:
            aero[config] = []
        if row["q"] >= Q_MIN:
            aero[config].append(dict(t=row["t"],
                                     cd_area=row["drag"] / row["q"],
                                     cl_area=row["lift"] / row["q"]))

    for row in rows:
        cd, cl = aero_at(aero, row["config"], row["t"])
        row["cd_area"] = cd
        row["cl_area"] = cl
    return aero


def aero_at(aero, config, t):
    points = aero[config]
    if not points:
        # У орбитера в этом полёте q=0: коэффициенты не определяются.
        return 0.0, 0.0
    return interpolate(points, t, "cd_area"), interpolate(points, t, "cl_area")


def split_modes(rows):
    """Разделяем данные при включении/выключении групп и отделениях."""
    liftoff = next(row["t"] for row in rows if row["srb"] > 0)
    modes = []
    previous = None
    for row in rows:
        row["on_pad"] = row["t"] < liftoff
        mode = (row["on_pad"], row["ssme"] > 0, row["srb"] > 0,
                row["oms"] > 0, row["srbs"], row["et"])
        if mode != previous:
            modes.append([])
            previous = mode
        row["mode"] = len(modes) - 1
        modes[-1].append(row)
    return liftoff, modes


def find_separations(rows):
    separations = []
    for i in range(1, len(rows)):
        a, b = rows[i-1], rows[i]
        if b["srbs"] < a["srbs"] or b["et"] < a["et"]:
            # Из скачка массы вычитаем топливо, сгоревшее до отделения.
            dt = b["t"] - a["t"]
            fuel = a["flow"] * dt
            if b["srbs"] < a["srbs"]:
                name = "SRB"
            else:
                name = "ET"
            separations.append(dict(name=name, t=b["t"],
                                    mass=a["m"] - b["m"] - fuel))
    return separations


def acceleration(rows, i, key):
    """Производная скорости внутри режима, с учётом неравных шагов."""
    if i == 0:
        a, b = rows[0], rows[1]
        return (b[key] - a[key]) / (b["t"] - a["t"])
    if i == len(rows) - 1:
        a, b = rows[i-1], rows[i]
        return (b[key] - a[key]) / (b["t"] - a["t"])
    a, b, c = rows[i-1], rows[i], rows[i+1]
    dt1 = b["t"] - a["t"]
    dt2 = c["t"] - b["t"]
    slope1 = (b[key] - a[key]) / dt1
    slope2 = (c[key] - b[key]) / dt2
    return (dt2 * slope1 + dt1 * slope2) / (dt1 + dt2)


def recover_thrust(modes):
    """Из ma = F_тяги + F_тяж + F_сопр + F_под (формула 9)."""
    for mode in modes:
        for i, row in enumerate(mode):
            row["theta"] = None  # радианы от положительной оси x
            row["ux"] = row["uy"] = 0.0
            if row["on_pad"] or row["thrust"] == 0 or len(mode) < 2:
                continue

            ax = acceleration(mode, i, "vx")
            ay = acceleration(mode, i, "vy")
            m, r = row["m"], row["r"]
            gx = -MU * m * row["x"] / r**3
            gy = -MU * m * row["y"] / r**3

            dx = dy = lx = ly = 0.0
            vx, vy = row["vx"], row["vy"]
            v = math.hypot(vx, vy)
            if v > 0:
                drag = row["q"] * row["cd_area"]
                lift = row["q"] * row["cl_area"]
                dx, dy = -drag * vx / v, -drag * vy / v
                lx, ly = -lift * vy / v, lift * vx / v

            tx = m * ax - gx - dx - lx
            ty = m * ay - gy - dy - ly
            length = math.hypot(tx, ty)
            if length > 0:
                row["theta"] = math.atan2(ty, tx)
                row["ux"], row["uy"] = tx / length, ty / length


def load(path=FLIGHT):
    rows = read_flight(path)
    aero = prepare_aero(rows)
    liftoff, modes = split_modes(rows)
    separations = find_separations(rows)
    recover_thrust(modes)
    return dict(source=str(Path(path).resolve()), rows=rows,
                m0=rows[0]["m"], h0=rows[0]["h"],
                x0=0.0, y0=R+rows[0]["h"], vx0=0.0, vy0=0.0,
                liftoff=liftoff,
                aero=aero, modes=modes, separations=separations,
                mode_times=[mode[0]["t"] for mode in modes])


def inputs_at(data, t, mode_index=None):
    """Входы для RK4; mode_index задаёт сторону разрыва на границе режима."""
    if mode_index is None:
        mode_index = bisect_right(data["mode_times"], t) - 1
    mode = data["modes"][mode_index]
    thrust = interpolate(mode, t, "thrust")
    flow = interpolate(mode, t, "flow")
    cd, cl = aero_at(data["aero"], mode[0]["config"], t)

    # Интерполируем единичный вектор, а не угол (нет скачка через ±pi).
    direction = [row for row in mode if row["theta"] is not None]
    theta = None
    ux = uy = 0.0
    if direction:
        ux = interpolate(direction, t, "ux")
        uy = interpolate(direction, t, "uy")
        length = math.hypot(ux, uy)
        if length > 0:
            ux, uy = ux / length, uy / length
            theta = math.atan2(uy, ux)

    return dict(thrust=thrust, flow=flow, cd_area=cd, cl_area=cl,
                theta=theta, thrust_x=thrust*ux, thrust_y=thrust*uy,
                on_pad=mode[0]["on_pad"], config=mode[0]["config"])


def save_prepared(data, path):
    """Сохраняем восстановленные данные отдельно, не меняя flight.csv."""
    fields = ["source", "ut_s", "t", "mode", "config", "on_pad", "thrust",
              "flow", "cd_area", "cl_area", "theta_rad", "ux", "uy",
              "thrust_x_N", "thrust_y_N"]
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, delimiter=";")
        writer.writeheader()
        for row in data["rows"]:
            result = dict(source=data["source"], ut_s=row["ut_s"], t=row["t"],
                          mode=row["mode"], config=row["config"], on_pad=row["on_pad"],
                          thrust=row["thrust"], flow=row["flow"],
                          cd_area=row["cd_area"], cl_area=row["cl_area"],
                          theta_rad=row["theta"], ux=row["ux"], uy=row["uy"],
                          thrust_x_N=row["thrust"]*row["ux"],
                          thrust_y_N=row["thrust"]*row["uy"])
            writer.writerow(result)


if __name__ == "__main__":
    data = load()
    save_prepared(data, FLIGHT.with_name("thrust-prepared.csv"))
    print(f"Samples: {len(data['rows'])}, last t = {data['rows'][-1]['t']:.3f} s")
    print(f"m0 = {data['m0']:.3f} kg, h0 = {data['h0']:.3f} m")
    print(f"Liftoff: {data['liftoff']:.3f} s")
    for event in data["separations"]:
        print(f"{event['name']}: {event['t']:.3f} s, {event['mass']:.3f} kg")
    print("Mode boundaries:", [round(t, 3) for t in data["mode_times"]])
    print("Prepared: thrust-prepared.csv")
