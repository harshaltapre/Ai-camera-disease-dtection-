import serial
import time
import re
import json
import os

def capture_live_frames(port="COM27", baud=115200, max_frames=10, timeout_s=30, condition_label="non_leaf_dark"):
    """Capture live frames from running ESP32-S3 firmware without resetting."""
    print(f"Connecting to {port} at {baud} baud (condition: {condition_label})...")
    s = serial.Serial()
    s.port = port
    s.baudrate = baud
    s.timeout = 0.5
    s.dtr = False
    s.rts = False
    s.open()
    
    t0 = time.time()
    frames = []
    cur_frame = None
    lines = []
    
    while time.time() - t0 < timeout_s and len(frames) < max_frames:
        raw = s.readline()
        if not raw:
            continue
        txt = raw.decode("utf-8", errors="replace").rstrip()
        lines.append(txt)
        
        m_hdr = re.search(r"COTTON LEAF DETECTION SYSTEM \[Live Frame #(\d+)\]", txt)
        if m_hdr:
            if cur_frame is not None and cur_frame.get("frame_num") is not None:
                frames.append(cur_frame)
                print(f"[{len(frames)}/{max_frames}] Frame #{cur_frame['frame_num']}: leaf={cur_frame.get('leaf_detected')} "
                      f"reason={cur_frame.get('reject_reason')} pred={cur_frame.get('predicted_class')} "
                      f"margin={cur_frame.get('margin_dequant')}")
                if len(frames) >= max_frames:
                    cur_frame = None
                    break
            cur_frame = {
                "condition": condition_label,
                "frame_num": int(m_hdr.group(1)),
                "leaf_detected": None,
                "reject_reason": None,
                "chloro": None,
                "center_chloro": None,
                "foliage": None,
                "center_foliage": None,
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
                
            m_st = re.search(r"Prediction Status\s*:\s*(\S+)\s*\(raw_int8=(-?\d+),\s*dequant_logit=(-?[\d.]+),\s*top1_top2_margin=(-?[\d.]+)\)", txt)
            if m_st:
                cur_frame["status"] = m_st.group(1)
                cur_frame["top1_int8"] = int(m_st.group(2))
                cur_frame["top1_dequant"] = float(m_st.group(3))
                cur_frame["margin_dequant"] = float(m_st.group(4))
                
            m_cls = re.search(r"Class Outputs\s*:\s*\[0\] Alternaria=(-?\d+).*\[1\] Bacterial=(-?\d+).*\[2\] Fusarium=(-?\d+).*\[3\] Healthy=(-?\d+).*\[4\] Verticillium=(-?\d+)", txt)
            if m_cls:
                cur_frame["logits_int8"] = [int(m_cls.group(k)) for k in range(1, 6)]
                
            m_t = re.search(r"Inference Time\s*:\s*([\d.]+)\s*ms\s*\(Capture:\s*([\d.]+)\s*ms,\s*Preprocess:\s*([\d.]+)\s*ms\)", txt)
            if m_t:
                cur_frame["inference_ms"] = float(m_t.group(1))
                cur_frame["capture_ms"] = float(m_t.group(2))
                cur_frame["preprocess_ms"] = float(m_t.group(3))
                
            m_t_no = re.search(r"Timings\s*:\s*Capture=([\d.]+)\s*ms\s*\|\s*Preprocess=([\d.]+)\s*ms", txt)
            if m_t_no:
                cur_frame["capture_ms"] = float(m_t_no.group(1))
                cur_frame["preprocess_ms"] = float(m_t_no.group(2))
                
            m_mem = re.search(r"Memory\s*:\s*internal=(\d+)\s*B.*psram=(\d+)\s*B", txt)
            if m_mem:
                cur_frame["internal_ram"] = int(m_mem.group(1))
                cur_frame["psram"] = int(m_mem.group(2))
                
    if cur_frame is not None and cur_frame.get("frame_num") is not None and len(frames) < max_frames:
        frames.append(cur_frame)
        
    s.close()
    return frames, lines

if __name__ == "__main__":
    frames, lines = capture_live_frames(max_frames=5, timeout_s=15, condition_label="baseline_resting")
    print(f"\nCaptured {len(frames)} frames successfully.")
