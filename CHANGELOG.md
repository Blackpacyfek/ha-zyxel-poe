# Changelog

## 0.5.1 — GS1200 v3 fork

Based on upstream v0.5 (`77ecf1600ccbc0fb7332375134c3edee308d686c`). The v3 changes in the supplied code are dated 2026-12-03.

- Added a v3-specific HTTPS coordinator and cookie-based login. Configured the cipher required by the switch for this integration's connection.
- Added parsing for switch information, link status, link speed and PoE state and wattage, without executing switch-provided JavaScript.
- PoE changes target selected ports, carry forward other port settings and verify the resulting state. LED Eco is hidden for v3.
- Updated Home Assistant platform loading and unloading, client cleanup, and the link sensor name.
- Retained integration domain and entity identifiers; added fork metadata and installation instructions for HACS and manual setup. This build does not retain v2 compatibility.
