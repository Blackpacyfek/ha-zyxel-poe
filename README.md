# Zyxel GS1200 v3 PoE for Home Assistant

A local integration for Zyxel GS1200 HP **v3** switches, forked from [firepinn/ha-zyxel-poe](https://github.com/firepinn/ha-zyxel-poe) v0.5. It reads Ethernet link status and speed, reports port PoE power, and switches PoE independently of Ethernet. It does not configure VLANs or expose LED Eco mode. This fork uses the v3 protocol; do not install it for a v2 switch.

## Install via HACS

1. In Home Assistant, open **HACS → ⋮ → Custom repositories**.
2. Add `https://github.com/Blackpacyfek/ha-zyxel-poe` with category **Integration**.
3. Download **Zyxel GS1200 v3 PoE** and restart Home Assistant.
4. Open **Settings → Devices & services → Add integration**. Search for **Zyxel GS1200 v3 PoE** and add the switch using its LAN IP address or hostname (no scheme or port) and web administrator password.

This is a custom repository, not a listing in the default HACS catalog. If the original integration is installed, back up your Home Assistant configuration and replace it rather than installing both: they use the same domain, `zyxel_switch_poe`.

## Manual install

Download the repository ZIP from **Code → Download ZIP**. Copy `custom_components/zyxel_switch_poe` to your Home Assistant `config/custom_components/` directory, restart Home Assistant and add the integration as above.

## Compatibility and security

- **GS1200-8HPv3, V1.00(ACPV.5)C0:** the user confirmed the integration was working on their installation. The exact Home Assistant version and a port-by-port hardware test record were not supplied.
- **GS1200-5HPv3:** recognized by the parser, but not verified on hardware. Other models and firmware builds are unverified.
- **HTTPS only:** the switch uses a legacy TLS cipher, scoped to this integration. The current build does not verify the switch certificate. Use only on a trusted or isolated management LAN; do not expose the switch management interface to the internet.
- See [CHANGELOG.md](CHANGELOG.md) for what changed and [TESTING.md](TESTING.md) for the scope of validation.

Original project and license notices preserved. Distributed under [GPL v2](LICENSE).
