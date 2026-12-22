"""Выведение Columbia на орбиту Кербина в KSP через kRPC."""

import argparse
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

from . import ascent, telemetry
from .guidance import clamp, norm
from .telemetry import part_name

BASE = Path(__file__).resolve().parent.parent
THRUST_EPS_N = 1.


def cleanup(action, *args):
    try:
        action(*args)
    except Exception as exc:
        print(f"Ошибка при завершении ({getattr(action, '__name__', 'команда')}): {exc}", file=sys.stderr)


class Mission:
    def __init__(self, conn, config):
        self.sc, self.cfg = conn.space_center, config
        self.v = self.sc.active_vessel
        if self.v is None: raise RuntimeError("Выведи шаттл на стартовую площадку.")
        self.body, parts = self.v.orbit.body, self.v.parts
        self.control, self.ap = self.v.control, self.v.auto_pilot
        self.surface_frame = self.v.surface_reference_frame
        self.ground, self.inertial = self.body.reference_frame, self.body.non_rotating_reference_frame
        self.radius = self.body.equatorial_radius
        self.atmosphere_depth, self.mu = self.body.atmosphere_depth, self.body.gravitational_parameter
        self.stage, self.last_ut = self.control.current_stage, self.sc.ut
        self.phase, self.phase_start, self.last_print = "check", self.last_ut, -math.inf
        self.groups, self.engine_parts = telemetry.find_engines(parts)
        self.et = [p for p in parts.all if part_name(p) == "directststank"]
        self.nozzles = {}
        self.autopilot_started = False
        self.path = BASE / "results" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        self.path.mkdir(parents=True)
        self.flight_log = telemetry.FlightLog(self.path / "flight.csv")

    def event(self, name, *, ut_s=None, **details):
        record = {"event": name, "ut_s": self.sc.ut if ut_s is None else ut_s,
                  "met_s": self.v.met, **details}
        with (self.path / "events.jsonl").open("a", encoding="utf-8") as events:
            events.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(name, details or "", flush=True)

    def set_phase(self, phase):
        self.phase, self.phase_start = phase, self.sc.ut
        self.event(phase, ut_s=self.phase_start)

    def require_normal_time(self, reason):
        """При ручном ускорении возвращаем 1× и проверяем ответ KSP."""
        try:
            if self.sc.rails_warp_factor: self.sc.rails_warp_factor = 0
            if self.sc.physics_warp_factor: self.sc.physics_warp_factor = 0
            if self.sc.rails_warp_factor or self.sc.physics_warp_factor:
                raise RuntimeError("KSP не подтвердил 1×")
        except Exception as exc:
            raise RuntimeError(f"Не удалось вернуть 1× ({reason}): {exc}") from exc

    def check_active(self):
        if (BASE / "STOP").exists(): raise RuntimeError("Получен STOP. Завершаю управление.")
        if self.sc.active_vessel != self.v: raise RuntimeError("Изменился активный аппарат.")

    def check(self):
        self.check_active()
        self.require_normal_time("check")
        parts = self.v.parts
        if self.body.name != "Kerbin": raise RuntimeError("Для миссии нужен Кербин.")
        if any(len(self.groups[k]) != n for k, n in (("ssme", 3), ("srb", 2), ("oms", 2))) or len(self.et) != 1:
            raise RuntimeError("Нужны три SSME, два SRB, два OMS и внешний бак ET.")
        if self.v.crew_count < 2: raise RuntimeError("Нужны два кербала в кабине SOCK.")
        controlling = parts.controlling
        if controlling is None or part_name(controlling) != "benjee10shuttleforwardfuselage":
            raise RuntimeError("Выбери Control From Here на носовой кабине SOCK.")
        if self.control.nodes or self.v.thrust > THRUST_EPS_N:
            raise RuntimeError("Перед стартом убери узлы манёвра и выключи двигатели.")
        if self.cfg["orbit_ap_m"] < 110000 or self.cfg["orbit_pe_m"] < 85000:
            raise RuntimeError("Целевые высоты орбиты ниже допустимых 110/85 км.")
        if ({self.engine_parts[e].stage for e in self.groups["ssme"]} != {4}
                or {self.engine_parts[e].stage for e in self.groups["srb"]} != {3}
                or {c.part.stage for c in parts.launch_clamps} != {3} or self.stage != 5
                or {self.engine_parts[e].decouple_stage for e in self.groups["srb"]} != {2}
                or self.et[0].decouple_stage != 1):
            raise RuntimeError("Ожидается исходная последовательность 4 → 3 → 2 → 1 и стартовые опоры.")
        orbiter_engines = self.groups["ssme"] + self.groups["oms"]
        self.critical_parts = {parts.root, controlling} | {self.engine_parts[e] for e in orbiter_engines}
        print(f"Проверка завершена: {self.v.name}, {self.v.mass/1000:.2f} т. Старт на 1×.")

    def tick(self, timeout=1800):
        self.check_active()
        self.require_normal_time(self.phase)
        attached = set(self.v.parts.all)
        if not self.critical_parts <= attached: raise RuntimeError("Потеряна критическая деталь.")
        self.orbit, ut = self.v.orbit, self.sc.ut
        if self.orbit.body != self.body: raise RuntimeError("Выход из сферы влияния Кербина.")
        if ut < self.last_ut: raise RuntimeError("Загружено более раннее сохранение.")
        if ut - self.phase_start > timeout: raise RuntimeError("Превышено время этапа " + self.phase)
        row = telemetry.read_state(self, self.orbit, attached, ut)
        self.flight_log.write(row)
        self.last_ut = ut
        if (row["stage"] != self.stage or (self.stage >= 3 and row["srbs_attached"] != 2)
                or (self.stage >= 2 and row["et_attached"] != 1)):
            raise RuntimeError("Ступень или состав сборки изменены вне программы.")
        if ut - self.last_print >= 5:
            telemetry.print_status(row)
            self.last_print = ut
        time.sleep(self.cfg["loop_seconds"])
        return row

    def engage(self):
        self.autopilot_started = True
        self.control.sas = False
        self.ap.reference_frame = self.surface_frame
        self.ap.engaged = True

    def aim(self, pitch, heading=90, bank=0, *, up=None):
        ap = self.ap
        ap.reference_frame = self.surface_frame
        p, h = math.radians(clamp(pitch, -89.5, 89.5)), math.radians(heading)
        direction = (math.sin(p), math.cos(p) * math.cos(h), math.cos(p) * math.sin(h))
        if up is None:
            up = (0., 1., 0.) if pitch > 80 else (1., 0., 0.)
        ap.set_direction_and_up(direction, up, bank)

    def aim_thrust(self, direction, frame, family):
        local = self.sc.transform_direction(direction, frame, self.surface_frame)
        heading = math.degrees(math.atan2(local[2], local[1])) % 360
        pitch = math.degrees(math.atan2(local[0], math.hypot(local[1], local[2])))
        frame_vessel = self.v.reference_frame
        vectors = [nozzle.initial_thrust_direction(frame_vessel)
                   for engine in self.groups[family] for nozzle in telemetry.thrusters(self, engine)]
        net = tuple(sum(v[i] for v in vectors) for i in range(3))
        if net[1] <= 0 or abs(net[0]) > 0.1 * norm(net):
            raise RuntimeError("Необычное направление двигателей. Проверь Forward и ориентацию OMS.")
        tilt = math.degrees(math.atan2(-net[2], net[1]))
        self.aim(clamp(pitch - tilt, -89, 89), heading)

    def verify_orbit(self):
        self.control.throttle = 0.
        self.control.rcs = False
        for engine in self.groups["oms"]:
            engine.active = False
        self.set_phase("orbit_check")
        while True:
            row = self.tick(timeout=10)
            thrust_off = (row["throttle"] == 0 and abs(row["thrust_N"]) <= THRUST_EPS_N
                          and sum(abs(row[k]) for k in ("ssme_N", "srb_N", "oms_N")) <= THRUST_EPS_N)
            if thrust_off or row["ut_s"] - self.phase_start >= 5:
                break
        self.check_active()
        checks = ((row["srbs_attached"] == 0, "SRB не отделены"),
                  (row["et_attached"] == 0, "ET не отделён"),
                  (row["ap_m"] >= max(110000, self.cfg["orbit_ap_m"]), "апоцентр ниже цели"),
                  (row["pe_m"] >= max(85000, self.cfg["orbit_pe_m"]), "перицентр ниже цели"),
                  (0 <= row["eccentricity"] < 1, "орбита не замкнута"),
                  (thrust_off, "тяга не выключена"))
        errors = [reason for ok, reason in checks if not ok]
        result = {k: row[k] for k in ("ap_m", "pe_m", "eccentricity", "srbs_attached", "et_attached",
                                      "throttle", "thrust_N", "ssme_N", "srb_N", "oms_N")}
        self.event("orbit_failed" if errors else "orbit_verified", ut_s=row["ut_s"], **result, reasons=errors)
        if errors: raise RuntimeError("Орбита не подтверждена: " + "; ".join(errors))

    def run(self):
        self.check()
        pad_height, azimuth = ascent.launch(self)
        ascent.boost(self, pad_height, azimuth)
        ascent.main_ascent(self)
        ascent.insertion(self)
        self.verify_orbit()

    def close(self):
        if self.autopilot_started:
            cleanup(self.require_normal_time, "cleanup")
            for axis in ("throttle", "pitch", "yaw", "roll", "right", "up", "forward"):
                cleanup(setattr, self.control, axis, 0.)
            cleanup(setattr, self.ap, "engaged", False)
            cleanup(setattr, self.control, "rcs", False)
        cleanup(self.flight_log.close)
        print("Результаты:", self.path, flush=True)


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
    import krpc
    with krpc.connect(name="Columbia ascent", address=cfg["host"], port=cfg["port"],
                      timeout=5, handshake_timeout=60) as conn:
        mission = Mission(conn, cfg)
        try:
            mission.run()
        finally:
            mission.close()


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        print("Этап прерван:", exc or type(exc).__name__, file=sys.stderr)
        sys.exit(1)
