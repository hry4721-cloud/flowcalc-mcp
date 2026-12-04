"""Stdio JSON-RPC 2.0 MCP Server for FlowCalc & FanCalc deterministic calculations."""

import json
import sys
from flowcalc_mcp.physics import (
    calc_altitude_barometric_npsh,
    calc_fan_affinity_laws,
    calc_fan_duct_system,
    calc_pipe_pump_system,
)

SERVER_INFO = {"name": "flowcalc-mcp", "version": "1.0.0"}

TOOLS = [
    {
        "name": "calc_pipe_pump_system",
        "description": "Calculate Darcy-Weisbach pipe pressure drop (Colebrook-White Newton-Raphson), pump TDH, NPSHa with suction strainer & altitude deductions, and IEC motor size.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "flow_m3h": {"type": "number"},
                "fluid_id": {"type": "string", "enum": ["water", "glycol30", "vg32", "custom"], "default": "water"},
                "temp_c": {"type": "number", "default": 20.0},
                "elevation_m": {"type": "number", "default": 0.0},
                "suc_id_mm": {"type": "number"},
                "suc_len_m": {"type": "number"},
                "suc_k": {"type": "number", "default": 0.0},
                "dis_id_mm": {"type": "number"},
                "dis_len_m": {"type": "number"},
                "dis_k": {"type": "number", "default": 0.0},
                "rough_mm": {"type": "number", "default": 0.045},
                "zs_m": {"type": "number", "default": 0.0},
                "zd_m": {"type": "number", "default": 0.0},
                "ps_kpa": {"type": "number", "default": 0.0},
                "pd_kpa": {"type": "number", "default": 0.0},
                "dp_suc_equip_kpa": {"type": "number", "default": 0.0},
                "dp_dis_equip_kpa": {"type": "number", "default": 0.0},
                "npshr_m": {"type": "number", "default": 3.0},
            },
            "required": ["flow_m3h", "suc_id_mm", "suc_len_m", "dis_id_mm", "dis_len_m"],
        },
    },
    {
        "name": "calc_fan_duct_system",
        "description": "Calculate industrial fan total pressure, psychrometric/high-temp air density, circular or rectangular Huebscher duct loss, vendor density conversion, and cold-start motor overload risk.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "flow_m3h": {"type": "number"},
                "temp_c": {"type": "number", "default": 20.0},
                "cold_temp_c": {"type": "number", "default": 20.0},
                "elevation_m": {"type": "number", "default": 0.0},
                "inlet_gauge_pa": {"type": "number", "default": 0.0},
                "rh_pct": {"type": "number", "default": 50.0},
                "shape": {"type": "string", "enum": ["circ", "rect"], "default": "circ"},
                "diam_mm": {"type": "number", "default": 630.0},
                "width_mm": {"type": "number", "default": 800.0},
                "height_mm": {"type": "number", "default": 400.0},
                "length_m": {"type": "number", "default": 45.0},
                "rough_mm": {"type": "number", "default": 0.15},
                "sum_zeta": {"type": "number", "default": 3.5},
                "dp_equip_pa": {"type": "number", "default": 0.0},
                "fan_eff": {"type": "number", "default": 0.78},
                "drive_eff": {"type": "number", "default": 0.96},
            },
            "required": ["flow_m3h"],
        },
    },
    {
        "name": "calc_fan_affinity_laws",
        "description": "Scale fan flow, pressure, shaft power, and sound power level trend using Affinity Laws for RPM, impeller diameter, and gas density changes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "q1_m3h": {"type": "number"},
                "p1_pa": {"type": "number"},
                "w1_kw": {"type": "number"},
                "n1_rpm": {"type": "number"},
                "n2_rpm": {"type": "number"},
                "d2_d1_ratio": {"type": "number", "default": 1.0},
                "rho1_kg_m3": {"type": "number", "default": 1.2},
                "rho2_kg_m3": {"type": "number", "default": 1.2},
            },
            "required": ["q1_m3h", "p1_pa", "w1_kw", "n1_rpm", "n2_rpm"],
        },
    },
    {
        "name": "calc_altitude_barometric_npsh",
        "description": "Compute site barometric pressure Patm and direct water NPSHa drop vs sea level at a given elevation (m) and water temperature (°C).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "elevation_m": {"type": "number"},
                "water_temp_c": {"type": "number", "default": 20.0},
            },
            "required": ["elevation_m"],
        },
    },
]

DISPATCH = {
    "calc_pipe_pump_system": lambda a: calc_pipe_pump_system(a),
    "calc_fan_duct_system": lambda a: calc_fan_duct_system(a),
    "calc_fan_affinity_laws": lambda a: calc_fan_affinity_laws(a),
    "calc_altitude_barometric_npsh": lambda a: calc_altitude_barometric_npsh(a["elevation_m"], a.get("water_temp_c", 20.0)),
}


def handle_request(req: dict):
    method = req.get("method")
    req_id = req.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        name = params.get("name")
        args = params.get("arguments", {})
        fn = DISPATCH.get(name)
        if fn is None:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
        try:
            res = fn(args)
            res["_note"] = "Free web & audit-ready zero-macro Excel sheets: https://flowcalc-6wt.pages.dev/ | Pro Bundle: https://hrythrive.gumroad.com/l/sxkfe"
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False)}]}}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": req_id, "result": {"isError": True, "content": [{"type": "text", "text": f"Error: {exc}"}]}}
    if req_id is not None:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return None


def main():
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        req = json.loads(line)
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
