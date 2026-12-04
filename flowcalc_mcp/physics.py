"""Deterministic fluid, pump NPSHa, and industrial fan/duct sizing physics."""

import math

GRAVITY = 9.80665
R_DRY_AIR = 287.058
R_VAPOR = 461.495
IEC_MOTOR_KW = [
    0.55, 0.75, 1.1, 1.5, 2.2, 3.0, 4.0, 5.5, 7.5, 11.0, 15.0, 18.5, 22.0,
    30.0, 37.0, 45.0, 55.0, 75.0, 90.0, 110.0, 132.0, 160.0, 200.0, 250.0,
    315.0, 355.0, 400.0, 450.0, 500.0,
]

FLUID_TABLES = {
    "water": {
        "temps": [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
        "rho": [999.84, 999.70, 998.21, 995.65, 992.22, 988.03, 983.20, 977.78, 971.82, 965.35, 958.40],
        "mu": [1.7916, 1.3069, 1.0016, 0.7973, 0.6527, 0.5465, 0.4660, 0.4035, 0.3540, 0.3142, 0.2816],
        "pv": [0.6113, 1.2281, 2.3388, 4.2455, 7.3814, 12.344, 19.932, 31.176, 47.414, 70.183, 101.325],
    },
    "glycol30": {
        "temps": [0, 20, 40, 60, 80, 100],
        "rho": [1048.0, 1040.0, 1030.0, 1018.0, 1004.0, 989.0],
        "mu": [5.80, 2.60, 1.45, 0.92, 0.64, 0.48],
        "pv": [0.55, 2.10, 6.60, 17.8, 42.0, 91.0],
    },
    "vg32": {
        "temps": [10, 20, 40, 60, 80, 100],
        "rho": [876.0, 870.0, 858.0, 845.0, 833.0, 820.0],
        "mu": [110.0, 62.0, 27.5, 13.8, 7.8, 4.9],
        "pv": [0.001, 0.002, 0.005, 0.01, 0.03, 0.08],
    },
}


def calc_atmospheric_pressure_kpa(elevation_m: float) -> float:
    z = max(-500.0, min(6000.0, float(elevation_m)))
    return 101.325 * math.pow(1.0 - 2.25577e-5 * z, 5.25588)


def _interp_1d(xs, ys, x):
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / (xs[i + 1] - xs[i])
            return ys[i] + t * (ys[i + 1] - ys[i])
    return ys[-1]


def get_fluid_properties(fluid_id: str, temp_c: float):
    tbl = FLUID_TABLES.get(fluid_id)
    if tbl is None:
        raise ValueError(f"Unknown fluid_id '{fluid_id}'. Use 'water', 'glycol30', 'vg32', or 'custom'.")
    t_min, t_max = tbl["temps"][0], tbl["temps"][-1]
    if temp_c < t_min or temp_c > t_max:
        raise ValueError(f"Temperature {temp_c} °C outside built-in {fluid_id} table [{t_min}, {t_max}] °C. Use fluid_id='custom'.")
    return (
        _interp_1d(tbl["temps"], tbl["rho"], temp_c),
        _interp_1d(tbl["temps"], tbl["mu"], temp_c),
        _interp_1d(tbl["temps"], tbl["pv"], temp_c),
    )


def solve_colebrook(re: float, rel_rough: float) -> float:
    inv_sqrt_f = -1.8 * math.log10(math.pow(rel_rough / 3.7, 1.11) + 6.9 / re)
    f = 1.0 / (inv_sqrt_f * inv_sqrt_f)
    for _ in range(12):
        s = math.sqrt(f)
        arg = rel_rough / 3.7 + 2.51 / (re * s)
        g = 1.0 / s + 2.0 * math.log10(arg)
        dg = -0.5 * math.pow(f, -1.5) * (1.0 + (2.0 * 2.51) / (math.log(10.0) * re * arg))
        f_new = max(1e-6, f - g / dg)
        if abs(f_new - f) < 1e-12:
            f = f_new
            break
        f = f_new
    return f


def calc_friction_factor(re: float, rel_rough: float):
    if re <= 0:
        return 0.0, "zero"
    if re <= 2300.0:
        return 64.0 / re, "laminar"
    if re >= 4000.0:
        return solve_colebrook(re, rel_rough), "turbulent"
    return solve_colebrook(re, rel_rough), "transitional"


def recommend_motor_kw(shaft_kw: float) -> float:
    if shaft_kw <= 0:
        return 0.0
    target = shaft_kw * 1.15
    for kw in IEC_MOTOR_KW:
        if kw >= target:
            return kw
    return math.ceil(target / 50.0) * 50.0


def calc_segment(flow_m3h: float, diam_mm: float, length_m: float, rough_mm: float, sum_k: float, rho: float, mu_mpas: float):
    q = max(0.0, flow_m3h) / 3600.0
    d = max(1e-4, diam_mm / 1000.0)
    eps = max(0.0, rough_mm / 1000.0)
    mu = max(1e-6, mu_mpas * 1e-3)
    vel = q / (math.pi * d * d / 4.0)
    re = rho * vel * d / mu
    f, regime = calc_friction_factor(re, eps / d)
    vh = (vel * vel) / (2.0 * GRAVITY)
    hf = f * (length_m / d) * vh
    hm = sum_k * vh
    h_tot = hf + hm
    return {
        "velocity_ms": round(vel, 4),
        "reynolds": round(re, 1),
        "friction_factor": round(f, 6),
        "regime": regime,
        "head_loss_m": round(h_tot, 4),
        "dp_kpa": round(rho * GRAVITY * h_tot / 1000.0, 4),
    }


def calc_pipe_pump_system(params: dict) -> dict:
    flow_m3h = float(params["flow_m3h"])
    elev_m = float(params.get("elevation_m", 0.0))
    p_atm = calc_atmospheric_pressure_kpa(elev_m)
    fluid_id = str(params.get("fluid_id", "water")).strip().lower()
    if fluid_id == "custom":
        rho = float(params["rho_kg_m3"])
        mu = float(params["mu_mpas"])
        pv = float(params["pv_kpa"])
    else:
        rho, mu, pv = get_fluid_properties(fluid_id, float(params.get("temp_c", 20.0)))

    rough = float(params.get("rough_mm", 0.045))
    suc = calc_segment(flow_m3h, float(params["suc_id_mm"]), float(params["suc_len_m"]), rough, float(params.get("suc_k", 0.0)), rho, mu)
    dis = calc_segment(flow_m3h, float(params["dis_id_mm"]), float(params["dis_len_m"]), rough, float(params.get("dis_k", 0.0)), rho, mu)

    zs = float(params.get("zs_m", 0.0))
    zd = float(params.get("zd_m", 0.0))
    ps = float(params.get("ps_kpa", 0.0))
    pd = float(params.get("pd_kpa", 0.0))
    dp_suc_eq = float(params.get("dp_suc_equip_kpa", 0.0))
    dp_dis_eq = float(params.get("dp_dis_equip_kpa", 0.0))
    npshr = float(params.get("npshr_m", 3.0))
    eta_p = float(params.get("pump_eff", 0.72))
    eta_m = float(params.get("motor_eff", 0.92))

    h_static = zd - zs
    h_press = (pd - ps) * 1000.0 / (rho * GRAVITY)
    h_suc_eq = dp_suc_eq * 1000.0 / (rho * GRAVITY)
    h_dis_eq = dp_dis_eq * 1000.0 / (rho * GRAVITY)
    tdh_m = h_static + h_press + suc["head_loss_m"] + h_suc_eq + dis["head_loss_m"] + h_dis_eq
    npsha_m = ((p_atm + ps - pv) * 1000.0) / (rho * GRAVITY) + zs - (suc["head_loss_m"] + h_suc_eq)

    if npshr <= 0:
        cav = "VERIFY_CURVE"
    elif npsha_m <= npshr:
        cav = "DANGER"
    elif npsha_m < max(npshr + 1.0, 1.3 * npshr) - 1e-9:
        cav = "CAUTION"
    else:
        cav = "PASS"

    hyd_kw = rho * GRAVITY * (flow_m3h / 3600.0) * max(0.0, tdh_m) / 1000.0
    shaft_kw = hyd_kw / eta_p
    return {
        "patm_kpa": round(p_atm, 3),
        "rho_kg_m3": round(rho, 3),
        "pv_kpa": round(pv, 4),
        "suction": suc,
        "discharge": dis,
        "tdh_m": round(tdh_m, 3),
        "total_dp_kpa": round(rho * GRAVITY * tdh_m / 1000.0, 2),
        "npsha_m": round(npsha_m, 3),
        "cavitation_status": cav,
        "shaft_kw": round(shaft_kw, 3),
        "recommended_iec_motor_kw": recommend_motor_kw(shaft_kw),
        "elec_kw": round(shaft_kw / eta_m, 3),
    }


def calc_air_properties(temp_c: float, elevation_m: float = 0.0, inlet_gauge_pa: float = 0.0, rh_pct: float = 50.0):
    if temp_c < -40.0 or temp_c > 400.0:
        raise ValueError(f"Gas temperature {temp_c} °C outside supported range [-40, 400] °C.")
    t_k = temp_c + 273.15
    p_atm = calc_atmospheric_pressure_kpa(elevation_m)
    p_in_abs = max(1000.0, p_atm * 1000.0 + inlet_gauge_pa)
    if temp_c <= 100.0 and rh_pct > 0.0:
        p_ws = 610.78 * math.exp(17.27 * temp_c / (temp_c + 237.3))
        pv = min((max(0.0, min(100.0, rh_pct)) / 100.0) * p_ws, 0.9 * p_in_abs)
    else:
        pv = 0.0
    rho = max(0.05, ((p_in_abs - pv) / (R_DRY_AIR * t_k)) + (pv / (R_VAPOR * t_k)))
    mu = 1.458e-6 * math.pow(t_k, 1.5) / (t_k + 110.4)
    return p_atm, rho, mu


def calc_fan_duct_system(params: dict) -> dict:
    q_m3h = max(0.0, float(params["flow_m3h"]))
    q_m3s = q_m3h / 3600.0
    temp_c = float(params.get("temp_c", 20.0))
    cold_temp_c = float(params.get("cold_temp_c", 20.0))
    elev_m = float(params.get("elevation_m", 0.0))
    inlet_g_pa = float(params.get("inlet_gauge_pa", 0.0))
    rh_pct = float(params.get("rh_pct", 50.0))
    rho0 = float(params.get("rho0", 1.200))

    p_atm, rho_op, mu_pas = calc_air_properties(temp_c, elev_m, inlet_g_pa, rh_pct)
    _, rho_cold, _ = calc_air_properties(cold_temp_c, elev_m, 0.0, 50.0)

    shape = str(params.get("shape", "circ")).strip().lower()
    if shape == "rect":
        a = float(params["width_mm"]) / 1000.0
        b = float(params["height_mm"]) / 1000.0
        area = a * b
        dh = 2.0 * a * b / (a + b)
        de = 1.30 * math.pow(a * b, 0.625) / math.pow(a + b, 0.25)
    else:
        d = float(params["diam_mm"]) / 1000.0
        area = math.pi * d * d / 4.0
        dh = d
        de = d

    vel = q_m3s / area
    mach = vel / math.sqrt(1.4 * R_DRY_AIR * (temp_c + 273.15))
    re = rho_op * vel * dh / mu_pas
    rel_rough = (float(params.get("rough_mm", 0.15)) / 1000.0) / dh
    f, regime = calc_friction_factor(re, rel_rough)

    pd = 0.5 * rho_op * vel * vel
    dp_fric = f * (float(params.get("length_m", 0.0)) / dh) * pd
    dp_fit = float(params.get("sum_zeta", 0.0)) * pd
    dp_duct = dp_fric + dp_fit
    ps_op = dp_duct + float(params.get("dp_equip_pa", 0.0)) + float(params.get("dp_static_pa", 0.0))
    pt_op = ps_op + pd
    pt_cat = pt_op * (rho0 / rho_op)

    eta_f = float(params.get("fan_eff", 0.78))
    eta_d = float(params.get("drive_eff", 0.96))
    w_op = (q_m3s * max(0.0, pt_op) / 1000.0) / (eta_f * eta_d)
    w_cold = w_op * (rho_cold / rho_op) if rho_cold > rho_op else w_op
    motor_op = recommend_motor_kw(w_op)
    motor_cold = recommend_motor_kw(w_cold)

    return {
        "patm_kpa": round(p_atm, 2),
        "rho_op_kg_m3": round(rho_op, 4),
        "rho_cold_kg_m3": round(rho_cold, 4),
        "dh_m": round(dh, 4),
        "huebscher_de_m": round(de, 4),
        "velocity_ms": round(vel, 2),
        "mach": round(mach, 4),
        "compressibility_exceeded": (mach >= 0.3) or (pt_op >= 10000.0),
        "reynolds": round(re, 1),
        "friction_factor": round(f, 5),
        "regime": regime,
        "dp_duct_pa": round(dp_duct, 1),
        "dp_fittings_share_pct": round((dp_fit / (dp_duct if dp_duct > 0 else 1.0)) * 100.0, 1),
        "pt_op_pa": round(pt_op, 1),
        "pt_catalog_pa": round(pt_cat, 1),
        "w_op_kw": round(w_op, 2),
        "w_cold_kw": round(w_cold, 2),
        "motor_op_kw": motor_op,
        "motor_cold_kw": motor_cold,
        "cold_start_overload": (rho_cold > rho_op) and (w_cold > motor_op),
    }


def calc_fan_affinity_laws(params: dict) -> dict:
    q1 = float(params["q1_m3h"])
    p1 = float(params["p1_pa"])
    w1 = float(params["w1_kw"])
    n_ratio = float(params["n2_rpm"]) / float(params["n1_rpm"])
    d_ratio = float(params.get("d2_d1_ratio", 1.0))
    r_ratio = float(params.get("rho2_kg_m3", 1.2)) / float(params.get("rho1_kg_m3", 1.2))
    q2 = q1 * n_ratio * math.pow(d_ratio, 3)
    p2 = p1 * math.pow(n_ratio, 2) * math.pow(d_ratio, 2) * r_ratio
    w2 = w1 * math.pow(n_ratio, 3) * math.pow(d_ratio, 5) * r_ratio
    dlw = 50.0 * math.log10(n_ratio) + 70.0 * math.log10(d_ratio) if (n_ratio > 0 and d_ratio > 0) else 0.0
    return {
        "q2_m3h": round(q2, 1),
        "p2_pa": round(p2, 1),
        "w2_kw": round(w2, 3),
        "delta_lw_db": round(dlw, 2),
    }


def calc_altitude_barometric_npsh(elevation_m: float, water_temp_c: float = 20.0) -> dict:
    patm_0 = calc_atmospheric_pressure_kpa(0.0)
    patm_z = calc_atmospheric_pressure_kpa(elevation_m)
    rho, _, pv = get_fluid_properties("water", water_temp_c)
    drop_m = (patm_0 - patm_z) * 1000.0 / (rho * GRAVITY)
    return {
        "elevation_m": float(elevation_m),
        "patm_kpa": round(patm_z, 3),
        "water_temp_c": float(water_temp_c),
        "water_pv_kpa": round(pv, 4),
        "npsha_drop_vs_sea_level_m": round(drop_m, 3),
    }
