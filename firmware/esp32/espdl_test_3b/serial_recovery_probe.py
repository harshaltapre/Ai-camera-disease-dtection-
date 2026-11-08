#!/usr/bin/env python3
"""COM27 / ESP32-S3 recovery probe.

Runs the four non-invasive checks in a single pass so a physical-recovery attempt
can be judged objectively instead of by eye:

  phase 1  idle listen            - does the running app print anything at all?
  phase 2  normal reset (EN)      - ROM + bootloader banner expected at 115200
  phase 3  boot-mode (GPIO0 low)  - ROM download stub expected ("Connecting..." replies)
  phase 4  ROM sync attempt       - does the download protocol answer at all?

It never writes to flash and never resets the board into a new program. Exit code
0 = the board produced bytes (recoverable from software), 1 = fully silent.

Usage:
    python serial_recovery_probe.py                 # COM27 @ 115200
    python serial_recovery_probe.py COM27 9600      # explicit port/baud
    python serial_recovery_probe.py COM27 115200 probe.log
"""

import sys
import time

import serial
import serial.tools.list_ports

DEFAULT_PORT = "COM27"
DEFAULT_BAUD = 115200


def list_ports():
    return [(p.device, p.description, p.hwid) for p in serial.tools.list_ports.comports()]


def drain(ser, seconds):
    """Collect every byte that arrives during the window."""
    end = time.time() + seconds
    buf = bytearray()
    while time.time() < end:
        waiting = ser.in_waiting
        if waiting:
            buf += ser.read(waiting)
        else:
            time.sleep(0.05)
            buf += ser.read(4096)
    return bytes(buf)


def normal_reset(ser):
    """Pulse EN so the chip reboots into the running app (GPIO0 left alone)."""
    ser.dtr = False
    ser.rts = True      # EN asserted (reset)
    time.sleep(0.2)
    ser.rts = False     # EN released -> boots
    time.sleep(0.1)
    ser.rts = False


def boot_mode_reset(ser):
    """Enter the ROM download stub, using esptool's exact _download_mode ordering.

    Order matters on the classic two-transistor auto-reset circuit: GPIO0 is only
    sampled while EN is held low, so EN must be asserted BEFORE GPIO0 is pulled low.
    Toggling GPIO0 first (the obvious sequence) leaves the chip booting the app and
    looks exactly like a dead board.
    """
    ser.dtr = False     # GPIO0 released high first
    ser.rts = True      # EN low -> chip held in reset
    time.sleep(0.1)
    ser.dtr = True      # GPIO0 low, only meaningful now that EN is held
    time.sleep(0.05)
    ser.rts = False     # release EN -> chip latches GPIO0=0 and enters the downloader
    time.sleep(0.05)
    ser.dtr = False     # GPIO0 released; the boot mode is already latched


def normal_reset_from_bootloader(ser):
    """esptool's _hard_reset: leave download mode and boot the app."""
    ser.dtr = False
    ser.rts = True
    time.sleep(0.1)
    ser.rts = False
    time.sleep(0.1)
    ser.rts = False


def main():
    port = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PORT
    baud = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_BAUD
    log = sys.argv[3] if len(sys.argv) > 3 else "serial_recovery_probe.log"

    print("visible serial ports:")
    for device, description, hwid in list_ports():
        print(f"  {device}  {description}  {hwid}")
    print()

    total = 0
    try:
        ser = serial.Serial(port, baud, timeout=0.2)
    except Exception as exc:
        print(f"FATAL: cannot open {port}: {type(exc).__name__}: {exc}")
        print("       -> Windows-level problem (driver or port busy), not a board problem.")
        sys.exit(2)

    print(f"opened {port} @ {baud}  DTR={ser.dtr} RTS={ser.rts}")
    ser.reset_input_buffer()

    # pyserial asserts DTR/RTS on open; on the auto-reset circuit that can pin the
    # chip in reset or boot mode, so release both before listening for the app banner.
    ser.dtr = False
    ser.rts = False

    phases = [
        ("phase1_idle", lambda: None, 3.0),
        ("phase2_normal_reset", lambda: normal_reset(ser), 6.0),
        ("phase3_boot_mode", lambda: boot_mode_reset(ser), 4.0),
    ]

    captured = {}
    for name, action, window in phases:
        action()
        data = drain(ser, window)
        captured[name] = data
        total += len(data)
        preview = data[:120].decode("utf-8", "replace").replace("\r", "").replace("\n", " | ")
        print(f"{name:<20} bytes={len(data):>6}  first120={preview!r}")

    # phase 4: speak ROM bootloader protocol (esptool does this itself when it can)
    # Download mode must be re-entered with the EN-before-GPIO0 ordering above; the
    # chip stays in the stub afterwards, so the sync frames can actually be answered.
    boot_mode_reset(ser)
    ser.reset_input_buffer()
    phase4 = bytearray()
    for attempt in range(4):
        ser.write(b"\xc0\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
                  b"\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00")
        time.sleep(0.25)
        reply = drain(ser, 0.6)
        total += len(reply)
        phase4 += reply
        print(f"phase4_rom_sync_{attempt}  bytes={len(reply)}")
        if reply:
            break

    # Leave download mode and reboot into the app so the board is not stranded in
    # the bootloader after the probe.
    ser.dtr = False
    normal_reset(ser)
    time.sleep(0.5)
    captured["phase4_rom_sync"] = phase4
    ser.close()

    with open(log, "wb") as f:
        for name, data in captured.items():
            f.write(f"===== {name} ({len(data)} bytes) =====\n".encode())
            f.write(data)
            f.write(b"\n")

    print(f"\nlog written to {log}")
    if total > 0:
        print(f"VERDICT: board produced {total} bytes - serial path is alive; run the full")
        print("         capture (capture_serial.py) and proceed to Gate A.")
        sys.exit(0)

    # total == 0. Phrase the conclusion around what each phase can actually prove.
    print("VERDICT: 0 bytes across all four phases.")
    print("  phase1 idle silence is EXPECTED even on a healthy board - test_main.cpp")
    print("  finishes its summary block and then loops on vTaskDelay forever, so a chip")
    print("  that booted minutes ago emits nothing until it is reset again.")
    print("  The load-bearing result is phases 2-4: the DTR/RTS auto-reset pulses produced")
    print("  neither the ROM+bootloader banner nor a download-mode reply.")
    print("  That leaves two indistinguishable causes from software alone:")
    print("    A. EN/GPIO0 are not reachable through this bridge (reset lines unwired /")
    print("       wrong socket / adapter without DTR-RTS) - chip may be perfectly healthy.")
    print("    B. the ESP32-S3 is unpowered or faulty.")
    print("  DECISIVE TEST: press the on-board RST button by hand while capture_serial.py")
    print("  --no-reset listens. Banner appears -> cause A, use manual reset from now on.")
    print("  Nothing at all -> cause B, hardware.")
    sys.exit(1)


if __name__ == "__main__":
    main()
