# Changelog

## 0.3.0

### Added
- The Home Assistant location follows the GPS position (options `sync_location`,
  default on, and `location_interval`, default 30 s). Updated only after moving more than 50 m.

## 0.2.0

### Fixed
- A vanished serial port no longer busy-loops and freezes Home Assistant; the port is reopened.
- A late response can no longer shift all following answers.
- Multi-line, Unicode and "OK" SMS are read completely (PDU mode).
- `send_sms` can no longer inject AT commands and reports failures.
- Command echo is ignored; GNSS speed is converted from knots to km/h.
- GPS is switched on again after a modem reset.
- Options dialog and USB discovery work with current Home Assistant.

### Changed
- Received SMS are **no longer deleted** by default (new option `delete_sms`).
- New event `sim7600_sms_received`.
- The setup dialog stores stable `by-id` paths where available and checks that the port answers.
