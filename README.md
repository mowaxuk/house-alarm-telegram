# The house alarm that sends a Telegram

**Get a Telegram message when your alarm goes off, with pictures from your CCTV if you have it set up.**

It works with a conventional 12 V alarm panel, using an ESP8266 and an optocoupler. The panel isn't replaced and works exactly as before.

![The ESP8266 monitor showing HOUSE ALARM OK](pics/finished-board.jpg)

**[Read the full build guide (PDF)](the-house-alarm-that-sends-a-telegram.pdf)** for the circuit diagram, design figures, test results and step-by-step instructions.

**Status:** the full chain has passed bench testing with a 12 V supply in place of the panel. It has not been connected to a live panel yet.

> **Safety:** alarm panels contain mains voltage. Isolate the mains and disconnect the battery before opening one. If you're not competent to do that safely, use an alarm engineer or electrician. If your alarm is rented, monitored, under contract or relied on by an insurer, check with them first.

## How it works

```
ALARM PANEL            OPTOCOUPLER             ESP8266          SERVER             PHONE
+12V  ------------->   INPUT +
Bell  ------------->   INPUT -   ~ light ~>    D7   --Wi-Fi-->  adds stills  -->   Telegram
(siren stays connected)
```

The panel and the ESP8266 are electrically separate. The monitor only listens: it cannot set, unset or silence the alarm.

## Parts

- ESP8266 board with a built-in 128x64 OLED (ideaspark). Another ESP8266 works if you remove the display section.
- PC817 optocoupler board, 3.6 to 24 V DC input
- Always-on USB supply for the ESP8266
- Always-on Linux machine with Python 3 and `requests`
- Optional: a camera or NVR that serves a live JPEG, such as Frigate
- Multimeter and a 12 V DC supply for bench testing

## Wiring

| Optocoupler board | Connects to |
|---|---|
| VCC | ESP8266 **3V** (never VIN, which is 5 V) |
| GND | ESP8266 **G** |
| OUT | ESP8266 **D7** (GPIO13) |
| INPUT + | Panel **+12V** (siren terminals) |
| INPUT - | Panel **Bell** |

![ESP8266 connections](pics/esp-pins.jpg)

## Bench test

Test with a 12 V supply before connecting to an alarm. Lock the meter to DC volts, because automatic meters can switch to resistance near 0 V.

| Measurement | Limit | Measured |
|---|---|---|
| VCC to GND | 3.2 to 3.4 V | 3.283 V |
| OUT to GND, no input (quiet) | above 2.5 V | 3.187 V |
| OUT to GND, 12 V on INPUT (alarm) | below 0.5 V | 0.048 V |

## Software setup

1. Create a Telegram bot with @BotFather and note its token and your chat ID.
2. Copy `secrets.yaml.example` to `secrets.yaml`, fill it in, and install `house-alarm.yaml` on the board with [ESPHome](https://esphome.io).
3. Copy `house_alarm_watch.py` to `/opt/house-alarm/`.
4. Copy `house-alarm.conf.example` to `/etc/house-alarm.conf` and fill it in. Leave `CAMERA_URL` empty if you have no camera.
5. Set `User=` in `house-alarm.service`, copy it to `/etc/systemd/system/`, then run `sudo systemctl enable --now house-alarm`.
6. Apply 12 V to INPUT and confirm the message arrives.
7. Once it's connected to the panel and tested, set `DESK_TEST=0` and restart the service.

## Connecting to the panel

![Siren terminals on the alarm panel](pics/alarm-panel.jpg)

![Panel +12V to INPUT +, Bell to INPUT -](pics/panel-wiring.jpg)

This suits a panel whose Bell output is a **switched negative**: it is pulled to 0 V when the alarm sounds. Panels differ, so check your installation manual first. The guide covers the expected readings and other output types.

## Planned next

- Flash smart lights while the alarm is sounding. **Not built yet.**

## Limitations

- It needs mains power, Wi-Fi and internet. It adds to an alarm system and doesn't replace professional monitoring.
- It reports that the alarm is sounding, not which sensor caused it.
- The ESP8266 status page has no password, so keep it on a private network.

## Licence

MIT
