"""Старт, отделение ускорителей и бака, довыведение Columbia на орбиту."""

import math

from .guidance import angle_error, burn_duration, circularization_dv, clamp, norm

LAUNCH_ROLL_DELAY_S = 7.
LAUNCH_ROLL_CLEARANCE_M = 100.
LAUNCH_ROLL_DURATION_S = 6.


def launch_roll_up(pad_azimuth_deg, roll_elapsed_s):
    """Плавный разворот от исходной ориентации на площадке к северу."""
    progress = clamp(roll_elapsed_s / LAUNCH_ROLL_DURATION_S, 0., 1.)
    blend = progress**2 * (3. - 2. * progress)
    azimuth = math.radians(pad_azimuth_deg + blend * angle_error(0., pad_azimuth_deg))
    return 0., math.cos(azimuth), math.sin(azimuth)


def stage_next(mission, target):
    if mission.control.current_stage != target + 1:
        raise RuntimeError("Ступень изменена вне программы.")
    mission.tick()
    mission.check_active()
    mission.require_normal_time("stage_" + str(target))
    if mission.control.current_stage != target + 1:
        raise RuntimeError("Ступень изменена вне программы.")
    mission.control.activate_next_stage()
    mission.stage = target
    if mission.control.current_stage != target:
        raise RuntimeError("Не удалось активировать ожидаемую ступень.")
    mission.event("stage_" + str(target))
    return mission.tick()


def launch(mission):
    mission.set_phase("SSME_ignition")
    mission.require_normal_time("launch_ignition")
    pad_height = mission.v.flight().mean_altitude
    # Спинка шаттла направлена по −Z. Местные оси — вверх, север, восток.
    _, roof_north, roof_east = mission.sc.transform_direction((0., 0., -1.), mission.v.reference_frame,
                                                              mission.surface_frame)
    pad_roof_azimuth = math.degrees(math.atan2(roof_east, roof_north))
    pad_roof_up = launch_roll_up(pad_roof_azimuth, 0.)
    mission.engage()
    mission.aim(89.5, up=pad_roof_up)
    mission.control.throttle = 1.
    row = stage_next(mission, 4)
    while min(row["ssme1_N"], row["ssme2_N"], row["ssme3_N"]) < 1000:
        row = mission.tick(timeout=8)
    stage_next(mission, 3)
    return pad_height, pad_roof_azimuth


def boost(mission, pad_height, pad_roof_azimuth):
    mission.set_phase("boost")
    roll_started_at = None
    seen = set()
    while True:
        row = mission.tick()
        forces = row["srb1_N"], row["srb2_N"]
        for i, force in enumerate(forces):
            if force > 1:
                seen.add(i)
        if row["met_s"] > 15 and len(seen) < 2:
            raise RuntimeError("Тяга обоих SRB не подтверждена.")
        if len(seen) == 2 and max(forces) <= 1:
            break
        h = row["h_asl_m"]
        pitch = clamp(90 - max(0., h - 800) / 550, 10, 89.5)
        if (roll_started_at is None and row["met_s"] >= LAUNCH_ROLL_DELAY_S
                and h - pad_height >= LAUNCH_ROLL_CLEARANCE_M):
            roll_started_at = row["ut_s"]
        roll_elapsed = 0. if roll_started_at is None else row["ut_s"] - roll_started_at
        if roll_elapsed < LAUNCH_ROLL_DURATION_S:
            mission.aim(pitch, up=launch_roll_up(pad_roof_azimuth, roll_elapsed))
        else:
            mission.aim(pitch)
        mission.control.throttle = clamp(28000 / max(28000, row["q_Pa"]), 0.4, 1)
    row = stage_next(mission, 2)
    if row["srbs_attached"]:
        raise RuntimeError("Ускорители остались на аппарате.")
    mission.event("SRB_separated")


def remaining_dv(mission):
    orbit = mission.orbit
    target = mission.radius + mission.cfg["orbit_pe_m"]
    return circularization_dv(mission.mu, orbit.apoapsis, orbit.semi_major_axis, target)


def main_ascent(mission):
    mission.set_phase("main_ascent")
    while True:
        row = mission.tick()
        dv = remaining_dv(mission)
        # Сбрасываем бак вне атмосферы, когда OMS остаётся короткий импульс.
        if (row["h_asl_m"] > mission.atmosphere_depth + 2000
                and row["ap_m"] >= mission.cfg["orbit_ap_m"] and dv < 100):
            break
        if not all(e.has_fuel for e in mission.groups["ssme"]):
            raise RuntimeError("ET исчерпан до готовности к OMS. Нужна настройка профиля подъёма.")
        ap_error = (mission.cfg["orbit_ap_m"] - row["ap_m"]) / 2000
        pitch = clamp(ap_error + 0.06 * (300 - row["vertical_m_s"]), 0, 35)
        mission.aim(pitch)
        mission.control.throttle = 1 if row["ap_eta_s"] < 35 else clamp(dv / 450, 0.2, 1)
    mission.control.throttle = 0
    for e in mission.groups["ssme"]:
        e.active = False
    tank = mission.et[0]
    tank_part_name = tank.name
    row = stage_next(mission, 1)
    if row["et_attached"]:
        raise RuntimeError("Бак не отделился.")
    mission.event("ET_separated")
    clear_external_tank(mission, tank, tank_part_name)


def nearby_external_tank(mission, name, frame):
    for vessel in mission.sc.vessels:
        if vessel != mission.v and norm(vessel.position(frame)) <= 80.:
            matches = vessel.parts.with_name(name)
            if matches:
                return matches[0]
    return None


def clear_external_tank(mission, tank, tank_part_name):
    """Проверяем расхождение с баком и при необходимости отходим на RCS."""
    mission.set_phase("ET_clearance")
    control = mission.control
    frame = mission.v.reference_frame
    initial_rcs = control.rcs
    clear_since = None
    last_lateral = last_sample_ut = None
    search_done = False
    try:
        while True:
            row = mission.tick(timeout=32.)
            now = row["ut_s"]
            elapsed = now - mission.phase_start
            if tank is not None:
                try:
                    offset = tank.position(frame)
                except Exception as exc:
                    if not any(word in str(exc).lower() for word in ("destroyed", "not found", "does not exist")):
                        raise
                    tank = None
            if tank is None:
                control.right = control.up = 0.
                if not search_done:
                    tank = nearby_external_tank(mission, tank_part_name, frame)
                    search_done = True
                    if tank is not None:
                        continue
                if elapsed >= 12.:
                    mission.event("ET_clearance_untracked", elapsed_s=elapsed)
                    return False
                continue
            x, _, z = offset
            lateral = math.hypot(x, z)
            distance = norm(offset)
            opening = ((lateral - last_lateral) / (now - last_sample_ut)
                       if last_sample_ut is not None and now > last_sample_ut else 0.)
            last_lateral, last_sample_ut = lateral, now
            if (lateral >= 15. or distance >= 28.) and opening >= -.25:
                if clear_since is None:
                    clear_since = now
                if elapsed >= 3. and now - clear_since >= .8:
                    mission.event("ET_clearance_confirmed", elapsed_s=elapsed, distance_m=distance,
                                  lateral_distance_m=lateral)
                    return True
            else:
                clear_since = None
            if elapsed >= 28.:
                raise RuntimeError("Бак остался слишком близко к шаттлу после отделения.")
            # Сначала работает отделитель, затем при необходимости отходим боком на RCS.
            if (3. <= elapsed < 13. and clear_since is None and opening < .8 and lateral > 1.
                    and row["MonoPropellant_units"] > 25.):
                control.rcs = True
                control.right = -.6 * x / lateral
                control.up = .6 * z / lateral
            else:
                control.right = control.up = 0.
    finally:
        control.right = control.up = 0.
        control.rcs = initial_rcs


def insertion(mission):
    flight = mission.v.flight(mission.ground)
    orbit = mission.v.orbit
    if mission.et or mission.groups["srb"]:
        attached = set(mission.v.parts.all)
        if (any(p in attached for p in mission.et)
                or any(mission.engine_parts[e] in attached for e in mission.groups["srb"])):
            raise RuntimeError("Для довыведения сначала должны отделиться ET и оба SRB.")
    if (flight.mean_altitude <= mission.atmosphere_depth
            or orbit.eccentricity >= 1
            or orbit.apoapsis_altitude < mission.cfg["orbit_pe_m"]):
        raise RuntimeError("Довыведение требует полёта вне атмосферы и апоцентра выше целевого Пе.")
    if not mission.autopilot_started:
        mission.engage()
    mission.set_phase("OMS_coast")
    mission.require_normal_time("oms_preparation")
    burn_started = False
    # На низкой орбите ожидание может занять больше 1200 с.
    coast_timeout = max(1200., orbit.period + 300.)
    burn_timeout = 600.
    mission.control.throttle = 0.
    mission.control.rcs = True
    for e in mission.groups["oms"]:
        e.active = True
    while mission.v.orbit.periapsis_altitude < mission.cfg["orbit_pe_m"]:
        row = mission.tick(timeout=burn_timeout if burn_started else coast_timeout)
        if row["h_asl_m"] < mission.atmosphere_depth:
            raise RuntimeError("Не удалось завершить выведение до входа в атмосферу.")
        dv = remaining_dv(mission)
        engines = mission.groups["oms"]
        if not engines or not any(e.has_fuel for e in engines):
            raise RuntimeError("Топливо OMS исчерпано или двигатели отсутствуют: довыведение невозможно.")
        thrust = sum(e.available_thrust for e in engines)
        if thrust <= 0:
            raise RuntimeError("Нет доступной тяги OMS: довыведение невозможно.")
        duration = burn_duration(row["mass_kg"], thrust, engines[0].vacuum_specific_impulse, dv)
        ignition_lead = duration / 2 + 2.
        mission.aim_thrust(mission.orbital_velocity, mission.inertial, "oms")
        late_suborbital = (row["vertical_m_s"] < 0
                           and row["pe_m"] < mission.atmosphere_depth)
        start = row["ap_eta_s"] < ignition_lead or late_suborbital
        if start and not burn_started:
            mission.require_normal_time("oms_ignition")
            burn_started = True
            burn_timeout = max(180., 3 * duration + 120.)
            mission.set_phase("OMS_insertion")
            mission.event("OMS_burn_started", estimated_duration_s=duration,
                          ap_eta_s=row["ap_eta_s"], ignition_lead_s=ignition_lead)
        # После зажигания продолжаем импульс и за апоцентром, контролируя ориентацию.
        throttle = clamp(dv / 15, 0.03, 1) if burn_started and mission.ap.error < 5 else 0
        if throttle > 0 and mission.control.throttle == 0:
            mission.check_active()
            mission.require_normal_time("oms_ignition")
        mission.control.throttle = throttle
    mission.control.throttle = 0
