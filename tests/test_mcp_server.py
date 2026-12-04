"""End-to-end stdio JSON-RPC MCP test for flowcalc-mcp."""

import json
import os
import subprocess
import sys

PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def call_mcp(requests):
    payload = "\n".join(json.dumps(r) for r in requests) + "\n"
    proc = subprocess.run(
        [sys.executable, "-m", "flowcalc_mcp.server"],
        input=payload,
        text=True,
        capture_output=True,
        cwd=PKG_DIR,
        timeout=15,
    )
    assert proc.returncode == 0, f"Server exited {proc.returncode}: {proc.stderr}"
    return [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]


def main():
    reqs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "calc_pipe_pump_system", "arguments": {"flow_m3h": 50, "suc_id_mm": 100, "suc_len_m": 100, "dis_id_mm": 102.26, "dis_len_m": 100}},
        },
        {
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {"name": "calc_fan_duct_system", "arguments": {"flow_m3h": 36000, "temp_c": 200, "inlet_gauge_pa": -1500, "rh_pct": 0, "diam_mm": 800, "length_m": 35, "rough_mm": 0.045, "sum_zeta": 4.8, "dp_equip_pa": 1800, "fan_eff": 0.76, "drive_eff": 0.96}},
        },
        {
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "calc_fan_affinity_laws", "arguments": {"q1_m3h": 10000, "p1_pa": 1000, "w1_kw": 5.0, "n1_rpm": 1450, "n2_rpm": 1740}},
        },
        {
            "jsonrpc": "2.0", "id": 6, "method": "tools/call",
            "params": {"name": "calc_altitude_barometric_npsh", "arguments": {"elevation_m": 2000, "water_temp_c": 20}},
        },
        {
            "jsonrpc": "2.0", "id": 7, "method": "tools/call",
            "params": {"name": "calc_pipe_pump_system", "arguments": {"flow_m3h": 50, "temp_c": 110, "suc_id_mm": 100, "suc_len_m": 10, "dis_id_mm": 100, "dis_len_m": 50}},
        },
    ]
    resps = {r["id"]: r for r in call_mcp(reqs)}
    assert resps[1]["result"]["serverInfo"]["name"] == "flowcalc-mcp"
    assert len(resps[2]["result"]["tools"]) == 4

    pipe = json.loads(resps[3]["result"]["content"][0]["text"])
    assert abs(pipe["suction"]["friction_factor"] - 0.018798) < 1e-5, pipe

    fan = json.loads(resps[4]["result"]["content"][0]["text"])
    assert fan["cold_start_overload"] is True and abs(fan["rho_op_kg_m3"] - 0.7350) < 1e-3, fan

    aff = json.loads(resps[5]["result"]["content"][0]["text"])
    assert aff["q2_m3h"] == 12000.0 and aff["p2_pa"] == 1440.0 and aff["w2_kw"] == 8.64, aff

    alt = json.loads(resps[6]["result"]["content"][0]["text"])
    assert abs(alt["patm_kpa"] - 79.495) < 0.01 and abs(alt["npsha_drop_vs_sea_level_m"] - 2.230) < 0.01, alt

    assert resps[7]["result"].get("isError") is True, "Expected error for 110C water!"
    print("MCP TEST PASS | Handshake, 4 tools, all benchmark assertions, and 110C guard verified.")


if __name__ == "__main__":
    main()
