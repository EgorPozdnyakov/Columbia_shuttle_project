"""Запись телеметрии Columbia при ручном полёте в KSP."""

import csv
import json
import math
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
G0 = 9.80665


def part_name(part):
    return "".join(c for c in part.name.lower() if c.isalnum())


def find_engines(parts):
    names = {"directssmeb": "ssme", "directsrb4": "srb", "directkj10": "oms"}
    groups = {"ssme": [], "srb": [], "oms": []}
    for engine in parts.engines:
        part = engine.part
        group = names.get(part_name(part))
        if group:
            groups[group].append((engine, part))
    return groups


def read_engines(groups, attached, row):
    for family, engines in groups.items():
        total = flow = 0.0
        for engine, part in engines:
            if part in attached:
                force = engine.thrust
                total += force
                if force > 0:
                    flow += force / (engine.specific_impulse * G0)
        row[family + "_N"] = total
        row[family + "_flow_kg_s"] = flow


def lift_in_vertical_plane(lift, velocity, radial):
    """Проекция подъёмной силы на обращённую вверх нормаль к скорости."""
    speed, radius = math.hypot(*velocity), math.hypot(*radial)
    if speed == 0 or math.hypot(*lift) == 0:
        return 0.0
    along = tuple(v / speed for v in velocity)
    up = tuple(x / radius for x in radial)
    radial_along = sum(a * b for a, b in zip(up, along))
    normal = tuple(a - radial_along * b for a, b in zip(up, along))
    length = math.hypot(*normal)
    return sum(a * b for a, b in zip(lift, normal)) / length if length > 1e-12 else 0.0


def read_state(vessel, ground, groups, tank, ut):
    attached = set(vessel.parts.all)
    flight = vessel.flight()
    surface = vessel.flight(ground)
    speed, vertical = surface.speed, surface.vertical_speed
    srbs = sum(part in attached for _, part in groups["srb"])
    et = int(tank in attached)
    configuration = "stack" if srbs else "stack_without_srbs" if et else "orbiter"
    row = dict(
        ut_s=ut, phase="manual", h_asl_m=flight.mean_altitude,
        v_surface_m_s=speed, vertical_m_s=vertical,
        surface_horizontal_m_s=math.sqrt(max(0.0, speed**2 - vertical**2)),
        mass_kg=vessel.mass, lon_deg=flight.longitude,
        rho_kg_m3=flight.atmosphere_density, q_Pa=flight.dynamic_pressure,
        srbs_attached=srbs, et_attached=et, aero_configuration=configuration,
        drag_n=math.hypot(*surface.drag),
        lift_normal_n=lift_in_vertical_plane(
            surface.lift, vessel.velocity(ground), vessel.position(ground)),
    )
    read_engines(groups, attached, row)
    return row


def record(conn, config):
    sc = conn.space_center
    vessel = sc.active_vessel
    ground = vessel.orbit.body.reference_frame
    groups = find_engines(vessel.parts)
    tank = next(p for p in vessel.parts.all if part_name(p) == "directststank")
    folder = BASE / "results" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    path = folder / "flight.csv"
    last_ut = None
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = None
        while not (BASE / "STOP").exists():
            ut = sc.ut
            if ut != last_ut:
                row = read_state(vessel, ground, groups, tank, ut)
                if writer is None:
                    writer = csv.DictWriter(file, fieldnames=list(row), delimiter=";")
                    writer.writeheader()
                    print("Запись начата:", path, flush=True)
                writer.writerow(row)
                file.flush()
                last_ut = ut
            time.sleep(config["loop_seconds"])
    print("Сохранено:", path, flush=True)


def main():
    import krpc
    config = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    with krpc.connect(name="Columbia telemetry", address=config["host"], port=config["port"],
                      timeout=5, handshake_timeout=60) as conn:
        record(conn, config)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Запись остановлена.", flush=True)
