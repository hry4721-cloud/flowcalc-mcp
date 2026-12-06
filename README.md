# FlowCalc MCP Server (`flowcalc-mcp`)

<!-- mcp-name: io.github.hry4721-cloud/flowcalc-mcp -->

Zero-hallucination deterministic MCP Server for **Darcy-Weisbach pipe pressure drop, pump TDH/NPSHa, and industrial fan/duct sizing**.

Instead of letting an LLM guess steam tables, friction factors, or cold-start fan power, `flowcalc-mcp` executes auditable Python physics validated against **14/14 engineering benchmark groups**.

## Exposed MCP Tools
1. `calc_pipe_pump_system` — Haaland + Newton-Raphson Colebrook-White `f`, suction strainer `ΔP` deduction from NPSHa, altitude `Patm`, IEC motor sizing.
2. `calc_fan_duct_system` — Psychrometric/high-temp air density, circular & rectangular Huebscher `De`, vendor density conversion, cold-start motor overload check.
3. `calc_fan_affinity_laws` — Flow, pressure, shaft power, and `ΔLw` scaling for RPM, diameter, and density changes.
4. `calc_altitude_barometric_npsh` — Site barometric pressure `Patm` and water NPSHa drop vs sea level.

## Quick Setup (Zero External Dependencies, Python >= 3.10)

```json
{
  "mcpServers": {
    "flowcalc": {
      "command": "python",
      "args": ["-m", "flowcalc_mcp.server"],
      "cwd": "/path/to/flowcalc-mcp"
    }
  }
}
```

## Free Web Calculators & Reference Tables
- **Pipe & Pump Calculator**: https://flowcalc-6wt.pages.dev/
- **Fan & Duct Calculator**: https://flowcalc-6wt.pages.dev/fan
- **Reference Tables (EN / DE / JA / ES)**: https://flowcalc-6wt.pages.dev/ref/en/

## Audit-Ready Zero-Macro Excel Calculation Sheets (Pro)
Need unlocked, printable zero-macro Excel workbooks for engineering submittals and 6-case comparison?
- **Complete Flow + Fan Bundle ($29 · Save $9)**: https://hrythrive.gumroad.com/l/sxkfe

---

Provided as-is under the [MIT License](LICENSE).
