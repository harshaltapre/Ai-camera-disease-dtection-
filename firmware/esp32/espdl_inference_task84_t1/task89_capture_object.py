#!/usr/bin/env python3
"""
Task 89: Physical Negative-Object and Genuine Leaf Capture Script for ESP32-S3 (COM27)
Captures live frames for a specified test object without resetting or reflashing the board.
"""

import argparse
import json
import os
import re
import sys
import time
import serial

def main():
    parser = argparse.ArgumentParser(description="Task 89 Live Capture Tool")
    parser.add_argument("--object", required=True, choices=["green_paper", "human_palm", "wooden_surface", "healthy_leaf"],
                        help="Target object being tested")
    parser.add_argument("--count", type=int, default=20, help="Number of consecutive frames to capture")
    parser.add_argument("--port", default="COM27", help="Serial port")
    parser.add_argument("--baud", type=int, default=115200, help="Serial baudrate")
    parser.add_argument("--timeout-sec", type=float, default=60.0, help="Total capture timeout in seconds")
    parser.add_argument("--min-luma", type=float, default=0.0, help="Warn if luma is below this value")
    args = parser.parse_args()

    base_dir = os.path.dirname(os.path.abspath(__file__))
    log_path = os.path.join(base_dir, f"task89_{args.object}_{args.count}frames.log")
    json_path = os.path.join(base_dir, f"task89_{args.object}_{args.count}frames.json")

    print(f"=== Task 89 Live Capture: {args.object.upper()} ({args.count} frames) ===")
    print(f"Connecting to {args.port} at {args.baud} baud (DTR/RTS disabled to prevent reset)...")
    
    s = serial.Serial()
    s.port = args.port
    s.baudrate = args.baud
    s.timeout = 0.5
    s.dtr = False
    s.rts = False
    s.open()

    print(f"Connection open. Monitoring live telemetry. Target: {args.count} frames...")
    sys.stdout.flush()

    t0 = time.time()
    frames = []
    cur_frame = None

    with open(log_path, "w", encoding="utf-8") as log_f:
        while time.time() - t0 < args.timeout_sec and len(frames) < args.count:
            raw = s.readline()
            if not raw:
                continue
            txt = raw.decode("utf-8", errors="replace").rstrip()
            log_f.write(txt + "\n")
            log_f.flush()

            m_hdr = re.search(r"COTTON LEAF DETECTION SYSTEM \[Live Frame #(\d+)\]", txt)
            if m_hdr:
                if cur_frame is not None and cur_frame.get("frame_num") is not None:
                    frames.append(cur_frame)
                    fn = cur_frame['frame_num']
                    det = cur_frame['leaf_detected']
                    c = cur_frame.get('chloro', 0.0)
                    fo = cur_frame.get('foliage', 0.0)
                    gr = cur_frame.get('grad', 0.0)
                    lu = cur_frame.get('luma', 0.0)
                    rej = cur_frame.get('reject_reason')
                    pred = cur_frame.get('predicted_class')
                    margin = cur_frame.get('margin_dequant')

                    if det:
                        print(f"[{len(frames):02d}/{args.count}] Frame #{fn}: LEAF ACCEPTED -> PRED={pred} (margin={margin:.2f}) [c={c:.1f}% fo={fo:.1f}% gr={gr:.2f} lu={lu:.1f}]")
                    else:
                        print(f"[{len(frames):02d}/{args.count}] Frame #{fn}: REJECTED -> {rej} [c={c:.1f}% fo={fo:.1f}% gr={gr:.2f} lu={lu:.1f}]")
                    sys.stdout.flush()

                    if len(frames) >= args.count:
                        cur_frame = None
                        break

                cur_frame = {
                    "frame_num": int(m_hdr.group(1)),
                    "object_target": args.object,
                    "leaf_detected": None,
                    "reject_reason": None,
                    "chloro": None,
                    "foliage": None,
                    "grad": None,
                    "luma": None,
                    "predicted_class": None,
                    "status": None,
                    "top1_int8": None,
                    "top1_dequant": None,
                    "margin_dequant": None,
                    "logits_int8": None,
                    "capture_ms": None,
                    "preprocess_ms": None,
                    "inference_ms": None,
                    "internal_ram": None,
                    "psram": None,
                }
                continue

            if cur_frame is not None:
                if txt.startswith("NO LEAF DETECTED"):
                    cur_frame["leaf_detected"] = False
                elif txt.startswith("LEAF DETECTED"):
                    cur_frame["leaf_detected"] = True
                    m_g = re.search(r"chloro=([\d.]+)%, foliage=([\d.]+)%, grad=([\d.]+), luma=([\d.]+)", txt)
                    if m_g:
                        cur_frame["chloro"] = float(m_g.group(1))
                        cur_frame["foliage"] = float(m_g.group(2))
                        cur_frame["grad"] = float(m_g.group(3))
                        cur_frame["luma"] = float(m_g.group(4))

                m_gate = re.search(r"Gate Metrics\s*:\s*reason=(\S+)\s*\|\s*chloro=([\d.]+)%.*foliage=([\d.]+)%.*grad=([\d.]+)\s*\|\s*luma=([\d.]+)", txt)
                if m_gate:
                    cur_frame["reject_reason"] = m_gate.group(1)
                    cur_frame["chloro"] = float(m_gate.group(2))
                    cur_frame["foliage"] = float(m_gate.group(3))
                    cur_frame["grad"] = float(m_gate.group(4))
                    cur_frame["luma"] = float(m_gate.group(5))

                m_pred = re.search(r"Predicted Disease\s*:\s*(\S+)", txt)
                if m_pred:
                    cur_frame["predicted_class"] = m_pred.group(1)

                m_stat = re.search(r"Prediction Status\s*:\s*(\S+)\s*\(raw_int8=(-?\d+),\s*dequant_logit=([\d.-]+),\s*top1_top2_margin=([\d.-]+)\)", txt)
                if m_stat:
                    cur_frame["status"] = m_stat.group(1)
                    cur_frame["top1_int8"] = int(m_stat.group(2))
                    cur_frame["top1_dequant"] = float(m_stat.group(3))
                    cur_frame["margin_dequant"] = float(m_stat.group(4))

                m_outs = re.search(r"Class Outputs\s*:\s*\[0\] Alternaria=(-?\d+).*?\[1\] Bacterial=(-?\d+).*?\[2\] Fusarium=(-?\d+).*?\[3\] Healthy=(-?\d+).*?\[4\] Verticillium=(-?\d+)", txt)
                if m_outs:
                    cur_frame["logits_int8"] = [int(m_outs.group(i)) for i in range(1, 6)]

                m_inf = re.search(r"Inference Time\s*:\s*([\d.]+)\s*ms\s*\(Capture:\s*([\d.]+)\s*ms,\s*Preprocess:\s*([\d.]+)\s*ms\)", txt)
                if m_inf:
                    cur_frame["inference_ms"] = float(m_inf.group(1))
                    cur_frame["capture_ms"] = float(m_inf.group(2))
                    cur_frame["preprocess_ms"] = float(m_inf.group(3))

                m_mem = re.search(r"Memory\s*:\s*internal=(\d+)\s*B.*?psram=(\d+)\s*B", txt)
                if m_mem:
                    cur_frame["internal_ram"] = int(m_mem.group(1))
                    cur_frame["psram"] = int(m_mem.group(2))

    s.close()

    print(f"\nCapture complete: {len(frames)}/{args.count} frames recorded.")
    with open(json_path, "w", encoding="utf-8") as json_f:
        json.dump(frames, json_f, indent=2)

    print(f"Log saved to: {log_path}")
    print(f"Structured JSON saved to: {json_path}")

    # Summary
    det_count = sum(1 for f in frames if f.get('leaf_detected') is True)
    reasons = {}
    for f in frames:
        r = f.get('reject_reason') or ('ACCEPTED' if f.get('leaf_detected') else 'UNKNOWN')
        reasons[r] = reasons.get(r, 0) + 1
    
    print(f"Accepted: {det_count}/{len(frames)}")
    print(f"Gate reasons: {reasons}")

if __name__ == "__main__":
    main()
