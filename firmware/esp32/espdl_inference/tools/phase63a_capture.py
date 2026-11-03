#!/usr/bin/env python3
"""Reset the ESP32-S3 on a serial port and capture boot output to a file."""

import argparse
import sys
import time

import serial


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default="COM27")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--out", default="phase63a_serial.log")
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument("--marker", default="Phase 6.3A COMPLETE")
    args = parser.parse_args()

    ser = serial.Serial(args.port, args.baud, timeout=0.2)
    try:
        # Normal boot: IO0 high via DTR, pulse EN low via RTS.
        ser.setDTR(False)
        ser.setRTS(True)
        time.sleep(0.15)
        ser.reset_input_buffer()
        ser.setRTS(False)

        marker = args.marker.encode()
        captured = bytearray()
        deadline = time.time() + args.timeout
        while time.time() < deadline:
            chunk = ser.read(8192)
            if chunk:
                captured.extend(chunk)
                sys.stdout.buffer.write(chunk)
                sys.stdout.buffer.flush()
                if marker in captured:
                    break
        else:
            print("\n[capture] timeout waiting for marker", file=sys.stderr)
    finally:
        ser.close()

    with open(args.out, "wb") as handle:
        handle.write(captured)

    print(f"\n[capture] wrote {len(captured)} bytes to {args.out}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
