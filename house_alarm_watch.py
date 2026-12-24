#!/usr/bin/env python3
"""House alarm -> Telegram.

Polls the ESP on the alarm panel's Bell output every second.
ON  -> Telegram straight away + camera stills if a camera is set up: ~10 s before, now, ~10 s after.
OFF -> Telegram saying how long it ran. ESP silent for 3 min -> Telegram once, again when back.
ALERT ONLY: it reads the ESP and the camera, never controls anything.
Stills from before are kept in memory only (about 30 s), never saved.
Settings: /etc/house-alarm.conf, see house-alarm.conf.example.
"""
import collections, csv, json, os, sys, threading, time
import requests

OFFLINE_AFTER = 180  # seconds


def read_conf(path):
    c = {}
    try:
        for line in open(path):
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                c[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return c


CONF = read_conf(os.environ.get("HOUSE_ALARM_CONF", "/etc/house-alarm.conf"))
need = [k for k in ("TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID", "ESP_URL") if not CONF.get(k)]
if need:
    sys.exit("Missing from the settings file: " + ", ".join(need))
TG = CONF
ESP = CONF["ESP_URL"]
CAM = CONF.get("CAMERA_URL", "")  # optional: no address = no pictures
HISTORY = CONF.get("HISTORY_FILE", "/var/lib/house-alarm/alarm-history.csv")
DESK = CONF.get("DESK_TEST") == "1"
TAG = "🧪 DESK TEST (not the real alarm)\n" if DESK else ""


def log(m):
    print(time.strftime("%F %T"), m, flush=True)


def telegram(method, data, photo=None, tries=6):
    url = f"https://api.telegram.org/bot{TG['TELEGRAM_TOKEN']}/{method}"
    for n in range(tries):
        try:
            files = {"photo": ("still.jpg", photo, "image/jpeg")} if photo else None
            r = requests.post(url, data={"chat_id": TG["TELEGRAM_CHAT_ID"], **data}, files=files, timeout=20)
            if r.status_code == 200:
                return True
            err = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            err = type(e).__name__  # never log the text: it holds the bot token
        log(f"{method} failed ({err}), try {n + 1}/{tries}")
        time.sleep(min(5 * (n + 1), 30))
    return False


def bg(fn, *a):
    threading.Thread(target=fn, args=a, daemon=True).start()


def text(m):
    ok = telegram("sendMessage", {"text": TAG + m})
    log(f"telegram {'sent' if ok else 'NOT SENT'}: {m.splitlines()[0]}")


def still():
    try:
        r = requests.get(CAM, timeout=5)
        if r.status_code == 200 and r.content[:2] == b"\xff\xd8":
            return r.content
    except requests.RequestException:
        pass
    return None


ring = collections.deque(maxlen=10)  # (time, jpg), one every 3 s


def camera_loop():
    while True:
        j = still()
        if j:
            ring.append((time.time(), j))
        time.sleep(3)


def pictures(t0, before):
    def send(label, item):
        if item:
            at = time.strftime("%H:%M:%S", time.localtime(item[0]))
            ok = telegram("sendPhoto", {"caption": f"{TAG}Camera, {label} ({at})"}, item[1])
        else:
            ok = telegram("sendMessage", {"text": f"{TAG}No camera picture ({label})"})
        log(f"picture {label}: {'sent' if ok else 'NOT SENT'}{'' if item else ' (no still)'}")
    j = still()
    now = (time.time(), j) if j else None
    send("as it went off", now)
    send("just before", before)
    time.sleep(max(0, t0 + 10 - time.time()))
    j = still()
    send("10 seconds after", (time.time(), j) if j else None)


def history(event, secs=""):
    try:
        new = not os.path.exists(HISTORY)
        with open(HISTORY, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["time", "event", "seconds", "desk_test"])
            w.writerow([time.strftime("%F %T"), event, secs, int(DESK)])
    except OSError as e:
        log(f"history not written: {e}")


def howlong(s):
    s = int(s)
    return f"{s // 60} min {s % 60} s" if s >= 60 else f"{s} s"


def poll():
    try:
        return json.loads(requests.get(ESP, timeout=4).content)["state"] == "ON"
    except (requests.RequestException, ValueError, KeyError):
        return None


def main():
    if CAM:
        bg(camera_loop)
    on, since, seen, offline = False, 0, time.time(), False
    log(f"started, desk_test={DESK}")
    while True:
        s, now = poll(), time.time()
        if s is None:
            if not offline and now - seen > OFFLINE_AFTER:
                offline = True
                history("ESP offline")
                bg(text, "⚠️ Alarm watcher has gone quiet. The box by the panel isn't answering "
                         "(no power or no Wi-Fi), so I can't tell you if the alarm goes off.")
        else:
            if offline:
                history("ESP back", int(now - seen))
                bg(text, f"✅ Alarm watcher is back after {howlong(now - seen)}.")
            seen, offline = now, False
            if s and not on:
                on, since = True, now
                old = [x for x in list(ring) if x[0] <= now - 8]
                history("ALARM ON")
                bg(text, f"🚨 HOUSE ALARM GOING OFF 🚨\n{time.strftime('%H:%M:%S')}.{' Pictures coming.' if CAM else ''}")
                if CAM:
                    bg(pictures, now, old[-1] if old else None)
            elif on and not s:
                on = False
                history("ALARM OFF", int(now - since))
                bg(text, f"🔕 Alarm has stopped. It ran for {howlong(now - since)}.")
        time.sleep(1)


if __name__ == "__main__":
    main()
