"""Телеметрия выведения Columbia на орбиту и запись flight.csv."""

import csv
import math

G0 = 9.80665


class FlightLog:
    def __init__(self, path):
        self.file = path.open("w", encoding="utf-8-sig", newline="")
        self.writer = None

    def write(self, row):
        if self.writer is None:
            self.writer = csv.DictWriter(self.file, fieldnames=list(row), delimiter=";")
            self.writer.writeheader()
        self.writer.writerow(row)
        self.file.flush()

    def close(self):
        self.file.close()


def part_name(part):
    return "".join(c for c in part.name.lower() if c.isalnum())


def find_engines(parts):
    names = {"directssmeb": "ssme", "directsrb4": "srb", "directkj10": "oms"}
    groups = {"ssme": [], "srb": [], "oms": []}
    engine_parts = {}
    for engine in parts.engines:
        part = engine.part
        group = names.get(part_name(part))
        if group:
            groups[group].append(engine)
            # После отделения обращение к engine.part может завершиться ошибкой.
            engine_parts[engine] = part
    return groups, engine_parts


def oms_propellant_mass(mission, row=None):
    """Масса топлива и окислителя OMS в кг."""
    resources = mission.v.resources if row is None else None
    mass = 0.
    for name in ("LiquidFuel", "Oxidizer"):
        amount = resources.amount(name) if row is None else row[name + "_units"]
        mass += amount * mission.oms_density[name]
    return mass


def finite(value, field):
    """Не допускаем отсутствующие или нечисловые измерения в CSV."""
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise RuntimeError(f"kRPC: нет достоверного измерения {field}: {value!r}")
    return value


def vector3(value, field):
    if value is None or len(value) != 3:
        raise RuntimeError(f"kRPC: недостоверный вектор {field}: {value!r}")
    for component in value:
        finite(component, field)
    return value


def read_engines(mission, attached, row):
    for family, engines in mission.groups.items():
        total = flow = 0.
        for index, engine in enumerate(engines, 1):
            name = f"{family}{index}_N"
            force = 0.  # Отделённый двигатель не создаёт тягу аппарата.
            if mission.engine_parts[engine] in attached:
                force = finite(engine.thrust, name)
                if force > 0:
                    isp = finite(engine.specific_impulse, f"{family}{index}_isp_s")
                    if isp <= 0:
                        raise RuntimeError(f"kRPC: неверный Isp двигателя {family}{index}: {isp}")
                    flow += force / (isp * G0)
            if family in ("ssme", "srb"):
                row[name] = force
            total += force
        row[family + "_N"] = total
        row[family + "_flow_kg_s"] = flow


def thrusters(mission, engine):
    if engine not in mission.nozzles:
        mission.nozzles[engine] = engine.thrusters
    return mission.nozzles[engine]


def lift_in_vertical_plane(lift, velocity, radial):
    """Знаковая проекция подъёмной силы на обращённую вверх нормаль к скорости."""
    for name, vector in (("lift", lift), ("velocity", velocity), ("position", radial)):
        vector3(vector, name)
    speed, radius = math.hypot(*velocity), math.hypot(*radial)
    if radius == 0:
        raise RuntimeError("kRPC: нулевой радиус положения аппарата")
    if math.hypot(*lift) == 0:
        return 0.  # Нулевая измеренная сила имеет нулевую проекцию.
    if speed == 0:
        raise RuntimeError("Нельзя определить нормаль к нулевой скорости при ненулевой подъёмной силе")
    along = tuple(v / speed for v in velocity)
    up = tuple(x / radius for x in radial)
    radial_along = sum(a * b for a, b in zip(up, along))
    normal = tuple(a - radial_along * b for a, b in zip(up, along))
    length = math.hypot(*normal)
    if length <= 1e-12:
        raise RuntimeError("Скорость направлена радиально: нормаль в плоскости полёта не определена")
    return sum(a * b for a, b in zip(lift, normal)) / length


def read_aero(mission, row, surface):
    if row["srbs_attached"]:
        row["aero_configuration"] = "stack"
    elif row["et_attached"]:
        row["aero_configuration"] = "stack_without_srbs"
    else:
        row["aero_configuration"] = "orbiter"
    # ground — система Кербина с началом в центре и вращением вместе с планетой.
    # Скорость относительно поверхности, положение и силы заданы в её осях.
    try:
        row["drag_n"] = math.hypot(*vector3(surface.drag, "drag"))
        lift = surface.lift
        row["lift_normal_n"] = lift_in_vertical_plane(
            lift, mission.v.velocity(mission.ground), mission.v.position(mission.ground))
        row["lift_n"] = math.hypot(*lift)
    except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
        raise RuntimeError(f"Не удалось измерить drag_n/lift_normal_n: {exc}") from exc


def read_state(mission, orbit, attached, ut):
    flight = mission.v.flight()
    surface = mission.v.flight(mission.ground)
    speed = finite(surface.speed, "v_surface_m_s")
    vertical = finite(surface.vertical_speed, "vertical_m_s")
    mission.orbital_velocity = vector3(mission.v.velocity(mission.inertial), "orbital_velocity")
    row = dict(ut_s=ut, met_s=mission.v.met, phase=mission.phase,
               h_asl_m=flight.mean_altitude, h_agl_m=flight.surface_altitude,
               v_surface_m_s=speed, v_orbit_m_s=math.hypot(*mission.orbital_velocity),
               vertical_m_s=vertical, surface_horizontal_m_s=math.sqrt(max(0., speed**2 - vertical**2)),
               mass_kg=mission.v.mass, thrust_N=mission.v.thrust,
               pitch_deg=flight.pitch, heading_deg=flight.heading, roll_deg=flight.roll,
               rho_kg_m3=flight.atmosphere_density, q_Pa=flight.dynamic_pressure,
               lat_deg=flight.latitude, lon_deg=flight.longitude,
               ap_m=orbit.apoapsis_altitude, pe_m=orbit.periapsis_altitude,
               ap_eta_s=orbit.time_to_apoapsis, eccentricity=orbit.eccentricity,
               stage=mission.control.current_stage, throttle=mission.control.throttle,
               srbs_attached=sum(mission.engine_parts[e] in attached for e in mission.groups["srb"]),
               et_attached=int(any(p in attached for p in mission.et)))
    read_engines(mission, attached, row)
    resources = mission.v.resources
    for name in ("LqdHydrogen", "Oxidizer", "LiquidFuel", "SolidFuel", "MonoPropellant"):
        row[name + "_units"] = resources.amount(name)
    read_aero(mission, row, surface)
    for name, value in row.items():
        if name not in ("phase", "aero_configuration"):
            finite(value, name)
    return row


def print_status(row):
    print(f"{row['phase']} | T+{row['met_s']:.1f} с | h {row['h_asl_m']/1000:.1f} км "
          f"| v {row['v_surface_m_s']:.0f} м/с | Ап {row['ap_m']/1000:.1f} км "
          f"| Пе {row['pe_m']/1000:.1f} км | тяга {row['throttle']:.2f}", flush=True)
