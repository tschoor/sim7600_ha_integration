# SIM7600 4G & GPS Gateway Integration for Home Assistant

This custom integration allows you to connect a SIM7600 4G & GPS module to Home Assistant via a serial port (USB). It provides real-time monitoring of network status, signal strength, SMS capabilities, and GPS tracking.

## Features

*   **Network Monitoring**:
    *   Signal Strength (RSSI in dBm)
    *   Operator name
    *   Network Mode (LTE, GSM, etc.)
    *   System status
*   **Diagnostics**:
    *   IMEI number
    *   Firmware version
    *   SIM card status
*   **SMS channel**:
    *   Send via the `sim7600.send_sms` service or one `notify` entity per recipient
    *   Long messages (up to 5 SMS), a clear result (sent / failed / unknown), daily limit, emergency numbers blocked
    *   Event `sim7600_sms_received` after Home Assistant has fully started
    *   Persistent SMS list, service `sim7600.get_messages`
    *   Entities: SMS Ready, Last SMS, SMS History, Last Send Error, SIM Storage
*   **GPS**:
    *   Optionally keeps the Home Assistant location (`zone.home`, elevation) in sync with GPS
        (option `sync_location`, default: on, every 30 s, only after moving more than 50 m)
    *   Position sensor (state = time of the last fix, attributes latitude, longitude, altitude, speed)
*   **Setup**: 
    *   Easy UI configuration
    *   Support for automatic USB discovery

## Installation

### Via HACS (Recommended)
1. Open HACS in your Home Assistant.
2. Click the three dots (⋮) in the top right -> **Custom repositories**.
3. Add `https://github.com/tschoor/sim7600_ha_integration` as category **Integration**.
4. Search for "SIM7600 4G & GPS Gateway" and click **Download**.
5. Restart Home Assistant.

### Manual Installation
1. Copy the `custom_components/sim7600` directory to your `custom_components` folder in your Home Assistant configuration directory.
2. Restart Home Assistant.

## Configuration
1. Go to **Settings** -> **Devices & Services**.
2. Click **+ Add Integration**.
3. Search for **SIM7600 4G & GPS Gateway**.
4. Select the serial port and baud rate. Use an AT port that no other program uses. In USB network
   mode (PID `9011`) this is usually `/dev/ttyUSB3`; `ttyUSB2` is left out of the list.

Requires Home Assistant 2026.10 or newer.

## SMS

**Recipients:** on the integration page choose **Add recipient** (name and number). Each one becomes a
`notify` entity:

```yaml
action: notify.send_message
target:
  entity_id: notify.timo
data:
  message: "Water alarm in the camper"
```

**Services**

*   `sim7600.send_sms`: `number`, `message`
*   `sim7600.get_messages`: optional `direction` (`in`/`out`), `since`, `until`; returns `{"messages": [...]}`,
    newest first

**Results.** A call fails unless the network accepted the SMS. `fehler` means it was certainly not sent,
`unbekannt` means it may or may not have been sent. The integration only retries while nothing was handed
to the modem, so it never sends twice on its own.

**Options**

| Option | Default | Meaning |
|---|---|---|
| Send attempts | 3 | Attempts before the text reaches the modem |
| Daily limit | 20 | SMS parts per day |
| Keep SMS list entries | 90 days | The list also holds at most 2000 entries |
| Block emergency numbers | on | `110`, `112`, `911`, `999` |

**Event** `sim7600_sms_received`: `sender`, `message`, `timestamp`, `incomplete`, `unreadable`.
Anyone who knows the SIM's number can send an SMS. Check `sender` before an automation acts on it.

SMS stay on the SIM. Only when fewer than 5 places are free, the oldest already reported ones are deleted.

**Dead man's switch** (tells you that the camper is still reachable):

```yaml
alias: Weekly SMS sign of life
triggers:
  - trigger: time
    at: "12:00:00"
conditions:
  - condition: time
    weekday: [sun]
actions:
  - action: notify.send_message
    target:
      entity_id: notify.timo
    data:
      message: "Camper is alive"
```

## Limits and privacy

*   This is **not a certified alarm system**. No network, no credit, no power or a modem reset mean no SMS.
    There is no send queue that survives a restart, and a flapping sensor can use up the daily limit.
*   SMS texts and numbers are stored by Home Assistant (SMS list, recorder, events) and therefore end up in
    **backups**. Removing the integration deletes the SMS list. The integration's own logs contain no
    numbers, texts or coordinates.

## Upgrading from 0.3.0

*   The `device_tracker` is removed. Update automations, cards and person assignments. Zone triggers based on
    coordinates work with the position sensor; `person` assignment and enter/leave triggers do not.
*   The option *Delete SMS* no longer exists.
*   Make a Home Assistant backup first. You can go back to 0.3.0 in HACS; before upgrading again, rename the
    file `.storage/sim7600.<entry id>`, or SMS handled by 0.3.0 fire events again.

---
*Built with ❤️ for Home Assistant.*
