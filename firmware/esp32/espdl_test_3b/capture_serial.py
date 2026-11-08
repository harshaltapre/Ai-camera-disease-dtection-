#!/usr/bin/env python3
"""Capture an isolated test-firmware serial run from the ESP32-S3.

By default toggles DTR/RTS to hard-reset the board through the CH343 USB-UART
bridge, then records all output for a fixed window to a log file.

With --no-reset the port is opened, DTR/RTS are released, and the script only
listens. Use that mode to test a manual RST-button press: if the software reset
produced nothing but a hand press shows the boot banner, the auto-reset lines are
the problem and the chip is healthy.

Usage: python capture_serial.py [seconds] [COM_port] [log_file] [--no-reset]
"""
import sys
import time

import serial

ARGS = [a for a in sys.argv[1:] if a != "--no-reset"]
NO_RESET = "--no-reset" in sys.argv[1:]

CAPTURE_SECONDS = float(ARGS[0]) if len(ARGS) > 0 else 45.0
PORT = ARGS[1] if len(ARGS) > 1 else "COM27"
BAUD = 115200
LOG = ARGS[2] if len(ARGS) > 2 else "serial_capture_task3d2.log"


def reset_board(ser):
    # Classic esptool reset: pull EN low via RTS while DTR controls boot mode.
    ser.setDTR(False)
    ser.setRTS(True)   # EN=LOW (reset asserted)
    time.sleep(0.1)
    ser.setRTS(False)  # EN=HIGH (release reset) -> board boots


def main():
    ser = serial.Serial()
    ser.port = PORT
    ser.baudrate = BAUD
    ser.timeout = 0.2
    ser.open()
    # pyserial asserts DTR+RTS on open; RTS alone can pin EN low and hold the chip
    # in reset for the whole window, so always release before listening.
    ser.setDTR(False)
    ser.setRTS(False)
    ser.reset_input_buffer()
    if NO_RESET:
        print(f"[capture] --no-reset: listening on {PORT} only - press the board RST button",
              file=sys.stderr)
    else:
        reset_board(ser)

    start = time.time()
    chunks = []
    with open(LOG, "wb") as f:
        while time.time() - start < CAPTURE_SECONDS:
            data = ser.read(4096)
            if data:
                f.write(data)
                f.flush()
                try:
                    sys.stdout.write(data.decode("utf-8", "replace"))
                    sys.stdout.flush()
                except Exception:
                    pass
    ser.close()
    print(f"\n[capture] wrote {LOG} over {CAPTURE_SECONDS:.0f}s", file=sys.stderr)


if __name__ == "__main__":
    main()
