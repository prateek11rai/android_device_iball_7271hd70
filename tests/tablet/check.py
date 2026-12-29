#!/usr/bin/env python3
"""Test bed: checks the hardware of a tablet that runs this port, over USB, in about a minute.

  check.py                     every check
  check.py video radio         only checks with these words in their name
  check.py --group chip        only what any tablet with this chip has (MT6582, MT8312), or --group tablet
  check.py --one-at-a-time     nothing in parallel: slower, for exact speeds
  check.py --list              names and what each one does
  check.py --report FILE       also write the table as Markdown (FILE.md) or JSON (FILE.json)

Checks that share a piece of hardware run one after the other, the others at the same time. Every check has a time
limit. It ends with 1 if one failed. SKIP means something is missing, a memory card for example, and says what.

It needs the port's `adb root`. It changes brightness, Bluetooth and the screen for a moment and puts them back,
plays a tone, and records four seconds with the back camera, which it deletes. No calls, SMS or mobile data.
"""
import argparse
import json
import math
import re
import statistics
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOM = "/data/local/tmp/check"
CAMERA = "/sdcard/DCIM/Camera"
VIDEO = "OMX.MTK.VIDEO"


class Skip(Exception):
    """Something this check needs is not there."""


@dataclass(frozen=True)
class Check:
    name: str
    group: str
    lane: str
    run: Callable[[], str]
    about: str


@dataclass(frozen=True)
class Result:
    check: Check
    state: str
    detail: str
    seconds: float


CHECKS: list[Check] = []


def check(name: str, group: str, lane: str) -> Callable[[Callable[[], str]], Callable[[], str]]:
    """Register a check. It returns what it measured, raises AssertionError to fail and Skip to be skipped."""
    def add(run: Callable[[], str]) -> Callable[[], str]:
        CHECKS.append(Check(name, group, lane, run, (run.__doc__ or "").strip()))
        return run
    return add


def shell(command: str, seconds: int = 20) -> str:
    """Run a command on the tablet. The limit holds there too, so nothing is left running."""
    quoted = command.replace("'", "'\\''")
    try:
        done = subprocess.run(["adb", "shell", f"cd {ROOM} 2>/dev/null; timeout {seconds} sh -c '{quoted}'"],
                              capture_output=True, stdin=subprocess.DEVNULL, timeout=seconds + 10)
    except subprocess.TimeoutExpired as error:
        raise AssertionError(f"no answer in {seconds} seconds") from error
    if done.returncode in (124, 143):
        raise AssertionError(f"not finished after {seconds} seconds")
    return done.stdout.decode(errors="replace").replace("\r", "")


def full_build_only() -> None:
    if shell("getprop ro.iball.build").strip() == "slim":
        raise Skip("not in the small build")


def number(pattern: str, text: str) -> float:
    found = re.search(pattern, text, re.M)
    assert found, f"no answer to read: {text.strip()[-120:] or 'nothing'}"
    return float(found.group(1))


def wait_for(command: str, seconds: int) -> bool:
    """Until the command succeeds on the tablet."""
    return "yes" in shell(f"i=0; while [ $i -lt {seconds * 2} ]; do {command} && echo yes && break; sleep 0.5; i=$((i+1)); done",
                          seconds + 10)


# Picture lane: the video hardware, the memory bridge behind it and the cameras.

def decode(clip: str, codec: str) -> tuple[int, float, list[int]]:
    """Pictures, pictures a second, and the brightness of 8 x 8 fields of some pictures."""
    out = shell(f"./video {clip} {codec}", 25)
    fields = [int(value) for line in re.findall(r"^picture \d+:(.*)$", out, re.M) for value in line.split()]
    return int(number(r": (\d+) pictures", out)), number(r"pictures, ([\d.]+) a second", out), fields


def compare(clip: str, chip: str, software: str, allowed: int) -> str:
    pictures, speed, fields = decode(clip, f"{VIDEO}.DECODER.{chip}")
    expected, slow, reference = decode(clip, f"OMX.google.{software}.decoder")
    assert pictures == expected > 0, f"{pictures} of {expected} pictures"
    assert fields and len(fields) == len(reference), "no pictures to compare"
    off = max(abs(a - b) for a, b in zip(fields, reference))
    assert off <= allowed, f"brightness differs from the software decoder's by {off} of 255"
    assert speed >= 30, f"only {speed} pictures a second"
    return f"{pictures} pictures, {speed:.0f} a second (in software {slow:.0f}), brightness differs by {off} of 255"


@check("video: H.264 decoder", "chip", "picture")
def h264() -> str:
    """Decodes 1280x720 with the chip and in software, and compares the pictures."""
    return compare("h264-1280x720.mp4", "AVC", "h264", 0)


@check("video: MPEG-4 decoder", "chip", "picture")
def mpeg4() -> str:
    """The same with 640x480."""
    return compare("mpeg4-640x480.mp4", "MPEG4", "mpeg4", 3)


@check("video: H.263 decoder", "chip", "picture")
def h263() -> str:
    """The same with 352x288."""
    return compare("h263-352x288.3gp", "H263", "h263", 3)


@check("video: H.264 encoder", "chip", "picture")
def encoder() -> str:
    """Encodes 90 made-up pictures of 1280x720."""
    out = shell(f"./video encode 1280 720 {VIDEO}.ENCODER.AVC out.h264; rm -f out.h264")
    pictures, speed = int(number(r": (\d+) of 90", out)), number(r"([\d.]+) a second", out)
    assert pictures == 90 and speed >= 24, f"{pictures} of 90 pictures, {speed} a second"
    return f"90 of 90 pictures, {speed:.0f} a second"


@check("video: screen recording", "chip", "picture")
def screen_recording() -> str:
    """Records the screen while it changes, and decodes the file."""
    said = shell("(sleep 1; input swipe 500 5 500 500 300; sleep 0.3; input keyevent BACK) > /dev/null 2>&1 & "
                 "screenrecord --time-limit 4 screen.mp4 2>&1; echo ended $?; wait", 15)
    assert "ended 0" in said, said.strip()
    pictures, _, _ = decode("screen.mp4", f"{VIDEO}.DECODER.AVC")
    assert pictures >= 5, f"only {pictures} pictures"
    return f"{pictures} pictures in 4 seconds"


@check("cameras: chips", "tablet", "picture")
def camera_chips() -> str:
    """Restarts the camera service. It asks every camera chip for its number, and the kernel logs the answers."""
    old = shell("pidof cameraserver").strip()
    # The log's own clock: /proc/uptime runs ahead of it once the tablet has slept.
    since = float(re.findall(r"^\[ *([\d.]+)\]", shell("echo check > /dev/kmsg; dmesg | tail -n 3"), re.M)[-1])
    shell("stop cameraserver; start cameraserver")
    assert wait_for("dumpsys media.camera | grep -q 'Number of camera'", 15), "the camera service doesn't start"
    chips: dict[str, str] = {}
    asked = ("", "")
    for line in shell("dmesg | grep kd_sensorlist").splitlines():
        stamp = re.search(r"\[ *([\d.]+)\]", line)
        if not stamp or float(stamp.group(1)) < since:
            continue
        if driver := re.search(r"kdSetDriver\] :\[0\]\[1\]\[(\d)\]\[(\w+?)(?:mipi)?(?:yuv)?\]", line):
            asked = ("back" if driver.group(1) == "1" else "front", driver.group(2).upper())
        elif "Sensor found ID" in line:
            chips[asked[0]] = asked[1]
    count = int(number(r"Number of camera devices: (\d+)", shell("dumpsys media.camera")))
    assert old != shell("pidof cameraserver").strip(), "the camera service didn't restart"
    assert len(chips) == 2 == count, f"chips {chips or 'none'}, Android lists {count} cameras"
    return f"back {chips['back']}, front {chips['front']}"


@check("cameras: back camera video", "tablet", "picture")
def camera_video() -> str:
    """Records 4 seconds in the camera app, decodes the file with the chip and deletes it."""
    app = "org.lineageos.snap"
    before = set(shell(f"ls {CAMERA} 2>/dev/null").split())
    shell(f"am force-stop {app}; am start -a android.media.action.VIDEO_CAMERA -p {app}")
    try:
        button = None
        for _ in range(4):
            time.sleep(2)
            screen = shell("uiautomator dump ui.xml >/dev/null 2>&1; cat ui.xml; rm -f ui.xml", 15)
            button = re.search(r'shutter_button"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', screen)
            if button:
                break
        if not button:
            raise Skip("open the camera app once and answer its questions")
        left, top, right, bottom = map(int, button.groups())
        tap = f"input tap {(left + right) // 2} {(top + bottom) // 2}"
        shell(f"{tap}; sleep 4; {tap}; sleep 2")
    finally:
        shell(f"am force-stop {app}")
        new = sorted(set(shell(f"ls {CAMERA} 2>/dev/null").split()) - before)
        results = []
        for name in new:
            results.append(decode(f"{CAMERA}/{name}", f"{VIDEO}.DECODER.AVC") if name.endswith(".mp4") else (0, 0.0, []))
            shell(f"rm -f '{CAMERA}/{name}'")
    assert len(results) == 1, f"{len(results)} files instead of one"
    pictures, _, fields = results[0]
    assert pictures >= 10, f"only {pictures} pictures"
    assert max(fields) > 0, "all black"
    return f"{pictures} pictures, brightness {min(fields)} to {max(fields)} of 255 (few pictures in the dark are normal)"


# Sound lane: whatever makes or records a noise.

@check("sound: speaker and microphone", "chip", "sound")
def sound() -> str:
    """Plays a tone and records it at the same time."""
    out = shell("./sound")
    tones = [int(value) for value in re.findall(r": tone (\d+),", out)]
    assert len(tones) >= 10, out.strip()[-120:] or "no recording"
    quiet, loud = max(tones[0], tones[-1]), max(tones)
    assert loud > 10000 and loud > 100 * (quiet + 1), f"tone {loud}, without it {quiet}"
    return f"tone {loud}, without it {quiet}"


@check("radio: FM receiver", "chip", "sound")
def fm() -> str:
    """Turns the receiver on and tunes to every channel. Hearing a station needs headphones, the antenna."""
    line = shell("./fm", 30).strip().splitlines()[-1]
    assert line.startswith("PASS"), line
    return line.removeprefix("PASS").strip()


def motion() -> list[tuple[float, float, float]]:
    text = shell("dumpsys sensorservice")
    part = text.partition("accelerometer: last")[2].partition("\n0x")[0]
    rows = re.findall(r"wall=[^)]*\) (-?[\d.]+), (-?[\d.]+), (-?[\d.]+),", part)[-25:]
    return [(float(x), float(y), float(z)) for x, y, z in rows]


def spread(rows: list[tuple[float, float, float]]) -> float:
    total = 0.0
    for axis in zip(*rows):
        middle = sum(axis) / len(axis)
        total += sum((value - middle) ** 2 for value in axis) / len(axis)
    return math.sqrt(total)


def shaking() -> float:
    """How much more the readings move while the motor runs."""
    time.sleep(1.8)
    quiet = spread(motion())
    shell("echo 1900 > /sys/class/timed_output/vibrator/enable; sleep 1.8")
    return spread(motion()) / max(quiet, 0.02)


@check("motion: sensor and vibration", "tablet", "sound")
def vibration() -> str:
    """Measures gravity, then runs the motor and looks for the shaking."""
    auto = shell("settings get system accelerometer_rotation").strip()
    try:
        if auto != "1":  # without automatic turning nothing listens to the sensor
            shell("input keyevent WAKEUP; settings put system accelerometer_rotation 1; sleep 3")
        return gravity_and_shaking()
    finally:
        shell(f"settings put system accelerometer_rotation {auto}")


def gravity_and_shaking() -> str:
    still = motion()
    assert len(still) >= 10, "Android gets no readings"
    gravity = sum(math.dist((0, 0, 0), row) for row in still) / len(still)
    assert 8.5 < gravity < 11, f"gravity {gravity:.1f} m/s2"
    ratio, limit = shaking(), 3.0
    if ratio <= limit:  # a tablet that stands upright shakes less
        ratio, limit = statistics.median(shaking() for _ in range(3)), 2.0
    assert ratio > limit, f"no shaking felt: only {ratio:.1f} times the readings at rest (hold the tablet still)"
    return f"gravity {gravity:.1f} m/s2, the motor shakes it {ratio:.0f} times above rest"


@check("motion: compass", "tablet", "sound")
def compass() -> str:
    """Reads the compass chip. Whether north is right needs a turn next to another compass."""
    full_build_only()
    out = shell("./sensors 2", 10)
    sensor = re.search(r"^(\d): .*type 2$", out, re.M)
    assert sensor, "Android's sensor library doesn't list it"
    values = int(number(rf"^{sensor.group(1)}: (\d+) values", out))
    fields = [math.hypot(float(x), float(y)) for x, y in re.findall(rf"^{sensor.group(1)}: +(-?[\d.]+) +(-?[\d.]+) ", out, re.M)]
    assert values >= 10 and fields and max(fields) > 1, f"{values} readings"
    return f"{values} readings in 2 seconds, field {fields[-1]:.0f} uT"


# Radio lanes: the chip next to the processor has Wi-Fi, Bluetooth, GPS and FM in one and has to serve them together.

@check("radio: Wi-Fi", "chip", "wifi")
def wifi() -> str:
    """Looks for networks."""
    on = "Wi-Fi is enabled" in shell("dumpsys wifi")
    if not on:
        shell("svc wifi enable; sleep 4")
    try:
        found: list[float] = []
        for _ in range(4):
            found = [float(level) for level in re.findall(r"signal: (-[\d.]+)", shell("iw wlan0 scan"))]
            if found:
                break
            time.sleep(2)
    finally:
        if not on:
            shell("svc wifi disable")
    if not found:
        raise Skip("the chip searches but there is no 2.4 GHz network" if shell("ls /sys/class/net/wlan0/phy80211")
                   else "no wlan0")
    return f"{len(found)} networks, strongest {max(found):.0f} dBm"


@check("radio: Bluetooth", "chip", "bluetooth")
def bluetooth() -> str:
    """Turns it on and, if it was off, off again."""
    state = "dumpsys bluetooth_manager | grep -q 'state: {}'"
    was_on = "state: ON" in shell("dumpsys bluetooth_manager")
    if was_on:
        shell("svc bluetooth disable")
        assert wait_for(state.format("OFF"), 10), "doesn't turn off"
    start = time.monotonic()
    shell("svc bluetooth enable")
    try:
        assert wait_for(state.format("ON"), 15), "doesn't turn on"
        seconds = time.monotonic() - start
        crashed = int(number(r"crashed (\d+) times", shell("dumpsys bluetooth_manager")))
        assert not crashed, f"crashed {crashed} times"
    finally:
        if not was_on:
            shell("svc bluetooth disable")
    return f"on after {seconds:.1f} seconds"


@check("radio: GPS receiver", "chip", "gps")
def gps() -> str:
    """Starts the receiver and reads its reports. A position needs a view of the sky."""
    full_build_only()
    out = shell("./gps 5", 20)
    # SELinux lets the receiver's program answer only Android, so this one never hears that it stopped.
    lines = len(re.findall(r"^\$", out, re.M))
    assert lines >= 10, f"{lines} lines"
    seen = max([int(count) for count in re.findall(r"^\$G.GSV,\d+,\d+,(\d+)", out, re.M)] or [0])
    return f"{lines} lines in 5 seconds, {seen} satellites"


@check("radio: 3G mobile data, played", "chip", "modem")
def mobile_data() -> str:
    """Connects, is refused and is cut off, with a program that plays the modem. Nothing reaches the SIM or the network."""
    if "UP" in shell("ip link show ccmni0").partition("<")[2].partition(">")[0].split(","):
        raise Skip("mobile data is in use")
    out = shell("./ril_data all", 40)
    connected = "setup: status 0, cid 1, active 2, IP ccmni0, address 192.0.2.10, dns 198.51.100.1 198.51.100.2, gateway 0.0.0.0\nccmni0: up, 192.0.2.10"
    assert connected in out, "no connection"
    assert "end: error 0\nccmni0: down, 0.0.0.0" in out, "it doesn't end"
    assert "setup: status 33," in out, "the network's refusal gets lost"
    assert "news: no connection\nccmni0: down" in out, "a cut goes unnoticed"
    refused = shell("./ril_data signal", 20)
    assert "setup: error 6" in refused and ">" not in refused, "--signal-only lets data through"
    return "connects, ends, reports a refusal and a cut; --signal-only refuses it"


@check("radio: 3G modem and signal", "chip", "modem")
def modem() -> str:
    """Asks Android what the modem reports. It sends nothing."""
    if shell("getprop init.svc.ril-daemon").strip() != "running":
        raise Skip("3G is not set up, see docs/installing.md")
    assert "md1:2" in shell("cat /sys/kernel/ccci/boot"), "the modem didn't start"
    sim = shell("getprop gsm.sim.state").strip().split(",")[0]
    if sim in ("", "ABSENT", "UNKNOWN"):
        raise Skip(f"SIM card: {sim.lower() or 'no answer'}")
    if shell("settings get global airplane_mode_on").strip() == "1":
        raise Skip("airplane mode is on")
    for _ in range(20):  # after a restart the modem needs a while
        level = int(number(r"mSignalStrength=SignalStrength: (\d+)", shell("dumpsys telephony.registry")))
        if level != 99:
            break
        time.sleep(2)
    assert level != 99, f"SIM {sim.lower()}, but no signal"
    return f"SIM {sim.lower()}, signal {2 * level - 113} dBm"


# Quiet lane: what doesn't disturb the others.

@check("processor", "chip", "quiet")
def processor() -> str:
    """Counts the cores and reads speed and temperatures."""
    cores = shell("cat /sys/devices/system/cpu/present").strip()
    speed = int(number(r"(\d+)", shell("cat /sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq"))) // 1000
    heat = int(number(r"(\d+)", shell("for z in /sys/class/thermal/thermal_zone*; do "
                                      "grep -q mtktscpu $z/type && cat $z/temp; done"))) / 1000
    assert 10 < heat < 90, f"{heat} degrees"
    return f"cores {cores}, {speed} MHz, {heat:.0f} degrees"


@check("graphics", "chip", "quiet")
def graphics() -> str:
    """Asks what draws the screen, and which refresh rate Android believes in: a wrong one spoils all movement."""
    text = shell("dumpsys SurfaceFlinger")
    line = re.search(r"GLES: (.*)", text)
    assert line and "Mali" in line.group(1), line.group(1) if line else "no answer"
    rate = number(r"refresh-rate +: ([\d.]+) fps", text)
    assert 50 < rate < 70, f"refresh rate {rate:.0f}"
    return f"{line.group(1)}, {rate:.0f} pictures a second"


@check("storage", "chip", "quiet")
def storage() -> str:
    """Copies 32 MB from the system area to the apps area, reads the copy back from the chip and compares."""
    source = shell("ls -S /system/app/*/*.apk").split()[0]
    now = "cut -d\" \" -f1 /proc/uptime"
    cold = "echo 3 > /proc/sys/vm/drop_caches"
    out = shell(f"dd if={source} of=/dev/null bs=1048576 count=32 2>/dev/null; sync; {now}; "
                f"dd if={source} of=copy bs=1048576 count=32 2>/dev/null; sync; {now}; {cold}; {now}; md5sum < copy; {now}; "
                f"dd if={source} bs=1048576 count=32 2>/dev/null | md5sum; rm -f copy", 40).split()
    assert len(out) == 8, " ".join(out)[-120:]
    assert out[3] == out[6], "the copy differs"
    writing, reading = float(out[1]) - float(out[0]), float(out[5]) - float(out[2])
    return f"copy is equal, writes {33.6 / writing:.0f} MB/s, reads {33.6 / reading:.0f} MB/s"


@check("shared files", "chip", "quiet")
def shared_files() -> str:
    """Creates, overwrites, extends, renames and removes a file where apps share theirs."""
    file = "/sdcard/port-check.txt"
    out = shell(f"rm -f {file}; echo first-and-longer > {file}; echo second > {file}; echo third >> {file}; "
                f"mv {file} {file}.new; cat {file}.new; rm {file}.new; ls {file}* 2>/dev/null", 15).split()
    assert out == ["second", "third"], f"overwriting or renaming fails: {' '.join(out)[-120:]}"
    return "create, overwrite, extend, rename, remove"


@check("memory", "chip", "quiet")
def memory() -> str:
    """Reads the size, and whether compressed swap is on."""
    total = int(number(r"MemTotal: +(\d+)", shell("cat /proc/meminfo"))) // 1024
    swap = int(number(r"zram0 +\S+\s+(\d+)", shell("cat /proc/swaps"))) // 1024
    return f"{total} MB, compressed swap {swap} MB"


@check("clock", "chip", "quiet")
def clock() -> str:
    """Compares the clock chip with Android's time."""
    chip, android = map(int, shell("cat /sys/class/rtc/rtc0/since_epoch; date +%s").split())
    assert abs(chip - android) <= 5, f"{abs(chip - android)} seconds apart"
    return f"{abs(chip - android)} seconds apart"


@check("battery", "chip", "quiet")
def battery() -> str:
    """Reads level, voltage and temperature."""
    out = shell("dumpsys battery")
    level, voltage, heat = number(r"level: (\d+)", out), number(r"^  voltage: (\d+)", out), number(r"temperature: (-?\d+)", out) / 10
    # It is a 4.20 V battery: above that, charging harms it.
    assert 0 <= level <= 100 and 3000 < voltage <= 4250 and 0 < heat < 60, f"{level:.0f} %, {voltage:.0f} mV, {heat} degrees"
    return f"{level:.0f} %, {voltage / 1000:.2f} V, {heat:.0f} degrees"


@check("input devices", "tablet", "quiet")
def inputs() -> str:
    """Looks for the drivers of touch screen and keys. Whether a finger arrives needs a finger."""
    names = re.findall(r'Name="([^"]*)"', shell("cat /proc/bus/input/devices"))
    missing = {"mtk-tpd": "touch screen", "mtk-kpd": "keys", "ACCDET": "headphone keys"}.keys() - set(names)
    assert not missing, f"missing: {', '.join(sorted(missing))}"
    return "touch screen, keys, headphone keys"


@check("memory card", "tablet", "quiet")
def card() -> str:
    """Reads 16 MB from the card, if there is one. Never writes."""
    if "mmcblk1" not in shell("ls /dev/block"):
        raise Skip("no card in the slot")
    speed = number(r"\((\d+) bytes/sec\)", shell("dd if=/dev/block/mmcblk1 of=/dev/null bs=1048576 count=16 2>&1"))
    return f"reads {speed / 1e6:.0f} MB/s"


@check("headphone socket", "tablet", "quiet")
def headphones() -> str:
    """Reads whether a plug is seen."""
    if shell("cat /sys/class/switch/h2w/state").strip() == "0":
        raise Skip("nothing plugged in")
    return "plug seen"


# Last: these need the tablet for themselves.

@check("screen and backlight", "tablet", "last")
def screen() -> str:
    """Checks the size, changes the brightness, turns the screen off and on."""
    assert "1024x600" in shell("wm size"), shell("wm size").strip()
    light = "cat /sys/class/leds/lcd-backlight/brightness"
    mode, value = shell("settings get system screen_brightness_mode; settings get system screen_brightness").split()
    levels = []
    try:
        shell("input keyevent WAKEUP; settings put system screen_brightness_mode 0")
        for level in (20, 200):
            shell(f"settings put system screen_brightness {level}; sleep 1.5")
            levels.append(int(shell(light)))
        shell("input keyevent SLEEP")
        assert wait_for(f"[ $({light}) = 0 ]", 5), "the light stays on"
        shell("input keyevent WAKEUP")
        assert wait_for(f"[ $({light}) != 0 ]", 5), "the light doesn't come back"
    finally:
        shell(f"input keyevent WAKEUP; settings put system screen_brightness {value}; "
              f"settings put system screen_brightness_mode {mode}")
    assert levels[0] < levels[1], f"backlight {levels[0]} and {levels[1]}"
    return f"1024x600, backlight {levels[0]} to {levels[1]}, off and on"


@check("home screen after a turn", "tablet", "last")
def home() -> str:
    """Turns the picture twice; the launcher has to finish loading, otherwise it ignores every long press."""
    launcher = "org.lineageos.trebuchet/com.android.launcher3.searchlauncher.SearchLauncher"
    auto, turned = shell("settings get system accelerometer_rotation; settings get system user_rotation").split()
    try:
        shell("input keyevent WAKEUP; wm dismiss-keyguard; input keyevent HOME; settings put system accelerometer_rotation 0")
        for turn in (0, 3):
            shell(f"settings put system user_rotation {turn}; sleep 2")
            assert wait_for(f"dumpsys activity {launcher} | grep -q mWorkspaceLoading=false", 8), "still loading: is its first page empty?"
    finally:
        shell(f"settings put system user_rotation {turned if turned.isdigit() else 0}; settings put system accelerometer_rotation {auto}")
    return "loads again after each turn"


def screen_text() -> str:
    return shell("uiautomator dump bar.xml > /dev/null 2>&1; cat bar.xml; rm -f bar.xml")


def pictures_shown() -> int:
    return int(number(r"ovl_timeline-3_pt active.*?(\d+)\s*$", shell("cat /sys/kernel/debug/sync")))


@check("system bar", "tablet", "last")
def system_bar() -> str:
    """Opens the edit screen of the quick settings, then ends the bar's process: it has to come back, and the picture has to go on."""
    bar, server = shell("pidof com.android.systemui").strip(), shell("pidof system_server").strip()
    try:
        shell("input keyevent WAKEUP; wm dismiss-keyguard; input keyevent HOME; cmd statusbar expand-settings; sleep 2")
        pencil = re.search(r'content-desc="Edit order of settings\."[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', screen_text())
        if not pencil:
            raise Skip("no edit button found: is the tablet in English?")
        left, top, right, bottom = map(int, pencil.groups())
        shell(f"input tap {(left + right) // 2} {(top + bottom) // 2}; sleep 2")
        assert shell("pidof com.android.systemui").strip() == bar, "the edit screen crashes"
        assert "Drag to add tiles" in screen_text(), "the edit screen doesn't open"
        shell(f"kill -9 {bar}")
        assert wait_for(f"pidof com.android.systemui | grep -qvw {bar}", 15), "the bar doesn't come back"
        shell("sleep 2; wm dismiss-keyguard; sleep 1")
        before = pictures_shown()
        shell("for i in 1 2; do cmd statusbar expand-settings; sleep 1; cmd statusbar collapse; sleep 1; done")
        drawn = pictures_shown() - before
    finally:
        shell("cmd statusbar collapse; input keyevent HOME")
    assert drawn > 5, f"{drawn} new pictures: the picture stands still after the bar's end: hwcomposer.mt6582.so"
    assert shell("pidof system_server").strip() == server, "Android restarted"
    return f"edit screen opens; back after its end, {drawn} new pictures"


@check("lock screen: direction", "tablet", "last")
def lock_screen() -> str:
    """With automatic turning off, the lock screen has to keep the chosen direction, not the screen's own wide one."""
    auto, turned = shell("settings get system accelerometer_rotation; settings get system user_rotation").split()
    try:
        shell("input keyevent WAKEUP; settings put system accelerometer_rotation 0; settings put system user_rotation 3; sleep 1")
        shell("input keyevent POWER; sleep 2; input keyevent WAKEUP; sleep 2")
        state = shell("dumpsys window")
        if "isStatusBarKeyguard=true" not in state:
            raise Skip("no lock screen: it is off, or a cable keeps the tablet open")
        turn = int(number(r"mCurrentRotation=(\d)", state))
    finally:
        shell(f"wm dismiss-keyguard; settings put system user_rotation {turned if turned.isdigit() else 0}; settings put system accelerometer_rotation {auto}")
    assert turn == 3, f"direction {turn} instead of 3: lockscreen.rot_override in build.prop"
    return "upright, like the rest"


SERVER = ""
CRASHES: set[str] = set()
TOMBSTONES = "ls -l /data/tombstones | sed 1d"


@check("protection: SELinux", "chip", "last")
def protection() -> str:
    """SELinux has to block, not only report, and none of the added services may run without limits."""
    state = shell("getenforce").strip()
    assert state == "Enforcing", f"SELinux is {state.lower()}"
    free = [line.split()[-1] for line in shell("ps -A -o LABEL,PPID,NAME").splitlines() if line.startswith("u:r:su:s0") and line.split()[1] == "1"]
    assert set(free) <= {"adbd"}, f"without limits: {', '.join(free)}"
    return "blocks; no service runs without limits"


@check("deep sleep", "chip", "last")
def deep_sleep() -> str:
    """Lets the kernel sleep, woken by a timer. A connected cable keeps the tablet awake, so this asks for it directly."""
    switches = "/sys/module/mt_sleep/parameters"
    if "yes" not in shell(f"[ -e {switches}/slp_now ] && echo yes"):
        raise Skip("this kernel can't sleep with a cable connected; pull it out, press the power key and wait a minute")
    # /proc/uptime counts the time asleep, the timers' clock doesn't. A radio chip that is sending refuses for a moment,
    # and one that receives ends the sleep early. USB is off after a forced sleep: cmode connects it again.
    clock = "now() { set -- $(cut -d. -f1 /proc/uptime) $(grep -m1 now.at /proc/timer_list); echo $(($1 - $4 / 1000000000)); }"
    script = (f"{clock}; old=$(now); input keyevent SLEEP; sleep 4; echo 5 > {switches}/slp_pwake_time; "
              f"for i in 1 2 3 4 5 6; do echo 1 > {switches}/slp_now; sleep 1; [ $(($(now) - old)) -ge 8 ] && break; done; "
              f"echo $(($(now) - old)) > slept; echo -1 > {switches}/slp_pwake_time; "
              "cd /sys/devices/platform/mt_usb; echo 0 > cmode; sleep 1; echo 1 > cmode; input keyevent WAKEUP; wm dismiss-keyguard")
    boot = shell("cat /proc/sys/kernel/random/boot_id")
    shell(f"rm -f slept; nohup setsid sh -c '{script}' > /dev/null 2>&1 &")
    time.sleep(24)
    slept = ""
    for _ in range(6):
        try:
            slept = shell("cat slept", 8).strip()
        except AssertionError:
            pass
        if slept:
            break
        subprocess.run(["adb", "kill-server"], capture_output=True, timeout=15)
        time.sleep(6)
    assert shell("cat /proc/sys/kernel/random/boot_id") == boot, "the tablet restarted; /proc/last_kmsg says why"
    assert slept, "no answer after the sleep"
    assert int(slept) >= 8, f"only {slept} seconds in six tries: /sys/kernel/debug/suspend_stats and dmesg say why"
    return f"{slept} seconds, and awake again"


@check("system stays up", "chip", "last")
def stays_up() -> str:
    """Looks for restarts, crashes and kernel errors since the checks began."""
    assert shell("getprop sys.boot_completed").strip() == "1", "Android has not finished starting"
    assert shell("pidof system_server").strip() == SERVER, "Android restarted during the checks"
    new = set(shell(TOMBSTONES).splitlines()) - CRASHES
    names = [re.sub(r".*>>> (.*) <<<.*", r"\1", shell(f"grep -m1 -E '>>>|failed to dump' /data/tombstones/{line.split()[-1]}").strip())
             for line in new]
    names += re.findall(r"Fatal signal .*, pid \d+ \((.*)\)", shell("logcat -d -b crash -t 5")) if new else []
    assert not new, f"crashed: {', '.join(sorted(set(names)))}"
    errors = int(shell("dmesg | grep -cE 'Oops|BUG:|Unable to handle|Internal error|Call trace'"))
    assert not errors, f"{errors} errors in the kernel's log"
    return f"no crash, no kernel error, up {float(shell('cat /proc/uptime').split()[0]) / 60:.0f} minutes"


BY_HAND = """Not checked here, because it needs a person: a finger on the touch screen, the power and volume keys, sound in
headphones and an FM station, a turn with the compass, a USB stick with an OTG cable, Bluetooth pairing, a GPS position
outdoors, copying a file over MTP, calls, SMS and mobile data."""


def run(item: Check) -> Result:
    start = time.monotonic()
    try:
        state, detail = "PASS", item.run()
    except Skip as reason:
        state, detail = "SKIP", str(reason)
    except (AssertionError, ValueError, IndexError) as error:
        state, detail = "FAIL", str(error)
    return Result(item, state, detail, time.monotonic() - start)


def run_all(items: list[Check], together: bool) -> list[Result]:
    results: list[Result] = []
    said = threading.Lock()

    def lane(mine: list[Check]) -> None:
        for item in mine:
            result = run(item)
            with said:
                results.append(result)
                print(f"{result.state}  {item.name:31} {result.detail}  ({result.seconds:.0f} s)", flush=True)

    first = [item for item in items if item.lane != "last"]
    if together:
        names = dict.fromkeys(item.lane for item in first)
        threads = [threading.Thread(target=lane, args=([item for item in first if item.lane == name],)) for name in names]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    else:
        lane(first)
    lane([item for item in items if item.lane == "last"])
    return sorted(results, key=lambda result: items.index(result.check))


def write_report(path: Path, results: list[Result]) -> None:
    build = shell("getprop ro.build.version.release; uname -r").split()
    if path.suffix == ".json":
        rows = [{"check": r.check.name, "group": r.check.group, "state": r.state, "detail": r.detail,
                 "seconds": round(r.seconds, 1)} for r in results]
        path.write_text(json.dumps({"android": build[0], "kernel": build[1], "checks": rows}, indent=2) + "\n")
        return
    icons = {"PASS": "✅", "FAIL": "❌", "SKIP": "⚪"}
    lines = [f"Android {build[0]}, kernel {build[1]}", "", "| Check | Belongs to | State | Measured |", "|---|---|---|---|"]
    lines += [f"| {r.check.name} | {r.check.group} | {icons[r.state]} | {r.detail} |" for r in results]
    path.write_text("\n".join([*lines, "", BY_HAND, ""]))


def main() -> int:
    global SERVER, CRASHES
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("words", nargs="*")
    parser.add_argument("--group", choices=("chip", "tablet"))
    parser.add_argument("--one-at-a-time", action="store_true")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--report", type=Path)
    options = parser.parse_args()
    items = [item for item in CHECKS if options.group in (None, item.group)
             and (not options.words or any(word.lower() in item.name.lower() for word in options.words))]
    if options.list or not items:
        for item in items or CHECKS:
            print(f"{item.group:7} {item.name:31} {item.about}")
        return 0 if items else 2

    start = time.monotonic()
    subprocess.run(["adb", "root"], capture_output=True, timeout=30)
    subprocess.run(["adb", "wait-for-device"], timeout=30)
    if not shell("id").startswith("uid=0"):
        sys.exit("No root access. Is the tablet connected, is USB debugging on, and does it run this port?")
    shell(f"mkdir -p {ROOM}")
    subprocess.run(["adb", "push", f"{HERE}/bin/.", f"{HERE}/clips/.", ROOM], check=True, capture_output=True, timeout=60)
    awake = shell("settings get global stay_on_while_plugged_in").strip()
    shell(f"chmod 755 {ROOM}/*; svc power stayon usb; input keyevent WAKEUP; wm dismiss-keyguard")
    SERVER = shell("pidof system_server").strip()
    CRASHES = set(shell(TOMBSTONES).splitlines())
    try:
        results = run_all(items, not options.one_at_a_time)
        if options.report:
            write_report(options.report, results)
    finally:
        shell(f"settings put global stay_on_while_plugged_in {awake}; rm -rf {ROOM}")
    count = {state: sum(r.state == state for r in results) for state in ("PASS", "FAIL", "SKIP")}
    print(f"\n{count['PASS']} passed, {count['FAIL']} failed, {count['SKIP']} skipped in {time.monotonic() - start:.0f} seconds")
    if not options.words:
        print(f"\n{BY_HAND}")
    return 1 if count["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
