"""GS1200 HP v3 HTTPS protocol, based on the device's own web forms."""

import asyncio
import json
import logging
import re

import aiohttp
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from . import ZyxelCoordinator

_LOGGER = logging.getLogger(__name__)
SPEEDS = ("Automatic", "10M", "100M", "1G", "2.5G")


def _quoted(text, name, array=False):
    tail = r'\s*:\s*\[\s*("(?:[^"\\]|\\.)*")\s*\]' if array else r'\s*=\s*("(?:[^"\\]|\\.)*")\s*;'
    match = re.search(r"\b" + re.escape(name) + tail, text)
    if not match:
        raise ValueError(f"Missing v3 field: {name}")
    return json.loads(match[1])


def _number(text, name):
    match = re.search(r"\b" + re.escape(name) + r"\s*[:=]\s*(\d+)", text)
    if not match:
        raise ValueError(f"Missing v3 field: {name}")
    return int(match[1])


def parse_system(text):
    """Parse only known fields; never execute JavaScript from the switch."""
    model = _quoted(text, "modelStr", True)
    if model not in ("GS1200-5HPv3", "GS1200-8HPv3"):
        raise ValueError(f"Unsupported switch model: {model}")
    info = {
        "model": model,
        "name": _quoted(text, "sysnameStr", True),
        "mac": _quoted(text, "macStr", True),
        "sw_version": _quoted(text, "firmwareStr", True).strip(),
        "sys_uptime": int(_quoted(text, "system_uptime", True)),
    }
    count = _number(text, "portMaxNum")
    poe_count = _number(text, "max_poe_port")
    groups = _quoted(text, "portStatus").split("&")
    links = [int(x) for x in groups[0].split(",") if x]
    speeds = [int(x) for x in groups[1].split(",") if x]
    poe = _quoted(text, "poe_state").split(";")
    controls = [int(x) for x in poe[1].split(",") if x]
    if count not in (5, 8) or poe_count != 4 or len(links) != count or len(speeds) != count or len(controls) != poe_count:
        raise ValueError("Incomplete v3 port data")
    ports = {}
    for i in range(count):
        if links[i] not in (0, 1) or not 0 <= speeds[i] < len(SPEEDS):
            raise ValueError("Invalid link data")
        port = {"link_state": "on" if links[i] else "off", "speed": SPEEDS[speeds[i]] if links[i] else "", "is_poe_port": i < poe_count}
        if i < poe_count:
            values = [int(x) for x in poe[i + 2].split(",")]
            if len(values) < 6 or controls[i] not in (0, 1):
                raise ValueError("Invalid PoE data")
            # Firmware's data2float: integer part in high bits, tenths in low nibble.
            encoded = values[2]
            if encoded < 0 or encoded & 15 > 9:
                raise ValueError("Invalid PoE power encoding")
            port.update(state="on" if controls[i] else "off", power=(encoded >> 4) + (encoded & 15) / 10)
        ports[i] = port
    return info, ports


def port_payload(text, desired):
    """Change only selected PoE bits; preserve Ethernet and other PoE ports."""
    count = _number(text, "Max_Port")
    poe_count = _number(text, "max_poe_port")
    controls_match = re.search(r"\bpw_ctrl\s*:\s*\[([^]]+)\]", text)
    if not controls_match:
        raise ValueError("Missing configured PoE states")
    controls = [int(x.strip()) for x in controls_match[1].split(",") if x.strip()]
    if len(controls) != poe_count or any(x not in (0, 1) for x in controls):
        raise ValueError("Invalid configured PoE states")
    current = sum(value << i for i, value in enumerate(controls))
    target = current
    changed = 0
    for port, state in desired.items():
        if not 0 <= port < poe_count or state not in ("on", "off"):
            raise ValueError("Invalid PoE target")
        bit = 1 << port
        target = (target | bit) if state == "on" else (target & ~bit)
        changed |= (current ^ target) & bit
    speeds = re.search(r"\bvar\s+portSpeed\s*=\s*\[([^]]+)\]", text)
    if not speeds:
        raise ValueError("Missing configured port speeds")
    values = [x.strip().strip("'\"") for x in speeds[1].split(",") if x.strip()]
    if len(values) != count or any(not x.isdigit() for x in values):
        raise ValueError("Invalid configured port speeds")
    data = {"g_port_map": 0, "g_port_map_poe": changed, "g_port_state": _number(text, "portState"), "g_port_flwcl": _number(text, "portFlctl"), "g_port_poe": target}
    data.update({f"g_port_speed{i}": value for i, value in enumerate(values)})
    return data


class ZyxelV3Coordinator(ZyxelCoordinator):
    """Reuse entity identifiers and TLS settings, with the v3 device protocol."""

    supports_led_eco = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._io_lock = asyncio.Lock()
        self._pending_poe = {}

    async def _request(self, method, path, data=None):
        url = f"https://{self.host}:443/{path}"
        try:
            async with self._client.request(method, url, data=data, timeout=aiohttp.ClientTimeout(total=10), ssl=self._ssl_context) as response:
                if response.status != 200:
                    raise UpdateFailed(f"Switch returned HTTP {response.status} for {path}")
                return await response.text()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise UpdateFailed(f"Switch connection failed for {path}: {err}") from err

    async def _login(self):
        if any(c.key == "Cookies" for c in self._client.cookie_jar):
            return
        await self._request("GET", "zlogin.html")
        text = await self._request("POST", "logon.cgi", {"password": self._password})
        if re.search(r"\bvar\s+allow\s*=\s*1\s*;", text) and any(c.key == "Cookies" for c in self._client.cookie_jar):
            return
        if re.search(r'errType\s*=\s*["\']1["\']', text):
            raise ConfigEntryAuthFailed("Switch rejected the password")
        raise UpdateFailed("Switch rejected login; another web session may be active")

    async def _read_system(self):
        text = await self._request("GET", "zSystem.html")
        try:
            return parse_system(text)
        except (ValueError, IndexError, KeyError) as err:
            if re.search(r"\bvar\s+allow\s*=\s*0\s*;", text) or 'action="logon.cgi"' in text:
                self._client.cookie_jar.clear()
                raise UpdateFailed("Switch web session expired") from err
            raise UpdateFailed(f"Cannot parse v3 switch data: {err}") from err

    async def _async_setup(self):
        # The first refresh below obtains all device information in one request.
        return

    async def _async_update_data(self):
        async with self._io_lock:
            for attempt in range(2):
                try:
                    await self._login()
                    info, ports = await self._read_system()
                    self.device_info = info
                    self.ports = ports
                    return {"device_info": info, "ports": ports}
                except UpdateFailed:
                    if attempt:
                        raise
                    await asyncio.sleep(1)

    def set_port_state(self, port, state):
        if port not in self.ports or not self.ports[port].get("is_poe_port"):
            raise ValueError("Not a PoE port")
        self._pending_poe[port] = state

    async def change_state(self):
        async with self._io_lock:
            desired = dict(self._pending_poe)
            self._pending_poe.clear()
            if not desired:
                return
            await self._login()
            page = await self._request("GET", "zPort.html")
            try:
                data = port_payload(page, desired)
            except ValueError as err:
                raise UpdateFailed(f"Cannot read port configuration: {err}") from err
            if data["g_port_map_poe"]:
                await self._request("POST", "zport_setting.cgi", data)
            info, ports = await self._read_system()
            if any(ports[i]["state"] != value for i, value in desired.items()):
                raise UpdateFailed("Switch did not confirm the requested PoE state")
            self.device_info, self.ports = info, ports

    async def logout(self):
        if any(c.key == "Cookies" for c in self._client.cookie_jar):
            try:
                await self._request("POST", "zlogout.cgi", "")
            except UpdateFailed:
                _LOGGER.debug("Switch logout failed")
            finally:
                self._client.cookie_jar.clear()
