# Panasonic Smart China

![Panasonic Smart China](custom_components/panasonic_smart_china/brand/logo.png)

Home Assistant custom integration for mainland China **Panasonic Smart** ("松下智能家电") appliances via `app.psmartcloud.com`.

> Renamed from `Panasonic Smart China ERV` (`dkong5ssss/panasonic_smart_china_erv`) in `v2.0.0`. The integration domain (`panasonic_smart_china`) and all existing entity `unique_id`s are unchanged — existing users can upgrade directly through HACS without reconfiguring.

## 2.2.0

New: scoped laundry controls (0600/32, 0610/29), AirconWH-2022-02, Fridge-11, experimental TB30KL1 and a split AC preset action with an optional dashboard card. Selecting an active mode can power on the AC. See the [upgrade guide](https://github.com/dkong5ssss/panasonic_smart_china/blob/main/docs/2.2.md) before migrating from the separate Laundry integration. New controls need hardware feedback.

## Supported Categories

- **ERV / Fresh Air (`0800`, `0850`)**: `SmallERV`, `smallErvSec`, `MidERV`, `MidERV Dehumid`, `DCERV-03`, `NEWDCERV`, `LD5C`, `LD5C-X`, `LD6C`, `CABINET`, `ERV` (`ERV-01`), plus dynamic probing for unrecognized ERV models.
- **Bathroom Heaters / YUBA (`0820`)**: `FV-RB20VL1` / `FV-JDBQVL2` (`light`, run mode & timer `select`, fault/timer `sensor`) and `FV-54BA1C` (including 24h ventilation, sterilization, smart auto).
- **Air Purifiers (`0810`, `0830`)**: `F-PXP60C` / `F-63C8PX`, `F-VXR110C` / `F-113C8VX` (fan, modes, humidification, switches, PM2.5/humidity/filter sensors), plus experimental `0830` (`NeedsAP`) support.
- **Humidifiers (`0840`)**: `FE-Z16C` (`humidifier`, fan gear `select`, switches, humidity/water/filter sensors).
- **Air Conditioners (`0900`)**: Ducted / central AC (`CZ-RD501DW2`, `ACDev*InfoAW`) and 2024 `AirconCommon` split room AC (`ACDevSetStatusNewProtocol`) with full `climate`, swing/scene `select`, auxiliary `switch`, `binary_sensor`, and `sensor` entities.
- **Refrigerators (`0100`)**: `W472` / `Fridge-42` / `Fridge-43` / `Fridge-55` / `NR-W461BF-TC` (`FDevGetStatusInfo` / `FDevSetStatusInfo`) with zone temperature `sensor` & `number`, compartment mode `select`, quick-freeze/cool/nanoe/ice `switch`, and door/alarm `binary_sensor`.
- **Washers, Dryers & Dosing Knobs (`0600`, `0610`, `0630`)**: `WDevGetStatusInfoBD158` / `WDevSetStatusInfoCommon` and `WDevGetKnobStatus` / `WDevSetKnobStatus` (`sensor`, `binary_sensor`, `switch`, `button`, `select`).

## Key Features

- One Home Assistant config entry per Panasonic account; all bound appliances share a single cloud session with automatic re-login self-healing.
- Category-first 3-tier protocol detection (`category` -> `devSubTypeId` -> `statusAll` signature), preventing cross-category misdetection.
- Field-specific protocol sentinel filtering (`127`, `255`, `65535`).
- Redacted multi-category diagnostic scripts under `tools/`.

## Installation

Install through HACS, restart Home Assistant, then add **Panasonic Smart China** from **Settings > Devices & Services**.

## Notes

- China-only integration intended for the mainland China Panasonic Smart app (`app.psmartcloud.com`), not Comfort Cloud.
- Unofficial community integration; not affiliated with Panasonic.
