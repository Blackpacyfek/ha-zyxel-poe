# Validation

The original user confirmed the integration worked on a GS1200-8HPv3 with firmware V1.00(ACPV.5)C0. This is a user-reported installation result, not a new end-to-end hardware test for this release. The exact Home Assistant version, individual port results and GS1200-5HPv3 compatibility are not confirmed.

Offline: Python syntax compilation, JSON parsing, and tests of the v3 parser and PoE change payload with synthetic switch responses. No Home Assistant instance or switch was contacted by these tests.

Run the offline checks from the repository root:

```sh
python3 -m compileall -q custom_components
python3 -m unittest discover -s tests -v
```
