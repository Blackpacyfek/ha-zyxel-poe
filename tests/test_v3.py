"""Exercise the pure parser and payload functions without Home Assistant."""
import ast
import json
from pathlib import Path
import re
import unittest

source = Path(__file__).resolve().parents[1] / "custom_components/zyxel_switch_poe/v3.py"
tree = ast.parse(source.read_text())
exports = {"_quoted", "_number", "parse_system", "port_payload"}
body = [n for n in tree.body if
        (isinstance(n, ast.FunctionDef) and n.name in exports)
        or (isinstance(n, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "SPEEDS" for t in n.targets))]
scope = {"json": json, "re": re}
exec(compile(ast.Module(body=body, type_ignores=[]), str(source), "exec"), scope)

SYSTEM = '''
modelStr: ["GS1200-8HPv3"], sysnameStr: ["test-switch"],
macStr: ["02:00:00:00:00:01"], firmwareStr: ["V1.00(ACPV.5)C0"],
system_uptime: ["42"], portMaxNum: 8, max_poe_port: 4,
var portStatus = "1,0,0,0,0,0,0,0&3,0,0,0,0,0,0,0";
var poe_state = "x;1,0,1,1;0,0,35,0,0,0;0,0,0,0,0,0;0,0,0,0,0,0;0,0,0,0,0,0";
'''
PORT = '''
Max_Port: 8, max_poe_port: 4, pw_ctrl: [1,0,1,1],
portState: 255, portFlctl: 17,
var portSpeed = [3,0,0,0,0,0,0,0];
'''


class V3Test(unittest.TestCase):
    def test_read_link_and_power(self):
        info, ports = scope["parse_system"](SYSTEM)
        self.assertEqual(info["model"], "GS1200-8HPv3")
        self.assertEqual((ports[0]["speed"], ports[0]["power"]), ("1G", 2.3))
        self.assertFalse(ports[7]["is_poe_port"])

    def test_reject_wrong_model(self):
        with self.assertRaises(ValueError):
            scope["parse_system"](SYSTEM.replace("8HPv3", "8HPv2"))

    def test_only_selected_poe_bit_changes(self):
        payload = scope["port_payload"](PORT, {1: "on"})
        self.assertEqual(payload["g_port_map_poe"], 2)
        self.assertEqual(payload["g_port_poe"], 15)
        self.assertEqual(payload["g_port_map"], 0)
        self.assertEqual(payload["g_port_state"], 255)
        self.assertEqual(payload["g_port_flwcl"], 17)
        self.assertEqual(payload["g_port_speed0"], "3")

    def test_noop_and_invalid_target(self):
        self.assertEqual(scope["port_payload"](PORT, {0: "on"})["g_port_map_poe"], 0)
        with self.assertRaises(ValueError):
            scope["port_payload"](PORT, {7: "off"})
