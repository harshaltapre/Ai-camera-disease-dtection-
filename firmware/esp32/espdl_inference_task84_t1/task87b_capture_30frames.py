import serial
import time
import re
import json
import sys

LOG_PATH = r"firmware/esp32/espdl_inference_task84_t1/task87_healthy_leaf_30frames.log"
JSON_PATH = r"firmware/esp32/espdl_inference_task84_t1/task87_healthy_leaf_30frames.json"

print(f"Connecting to COM27 at 115200 baud without reset for Task 87 Validation...")
s = serial.Serial()
s.port = "COM27"
s.baudrate = 115200
s.timeout = 0.5
s.dtr = False
s.rts = False
s.open()

print("Beginning 30-frame live capture with contrasting perimeter backing...")
sys.stdout.flush()

t0 = time.time()
frames = []
cur_frame = None

with open(LOG_PATH, "w", encoding="utf-8") as log_f:
    while time.time() - t0 < 120.0 and len(frames) < 30:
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
                is_leaf = cur_frame.get('leaf_detected')
                pred = cur_frame.get('predicted_class')
                margin = cur_frame.get('margin_dequant')
                int8_logits = cur_frame.get('logits_int8')
                chloro = cur_frame.get('chloro')
                grad = cur_frame.get('grad')
                luma = cur_frame.get('luma')
                status = cur_frame.get('status')
                
                if is_leaf:
                    print(f"[{len(frames):02d}/30] Frame #{cur_frame['frame_num']}: LEAF DETECTED -> "
                          f"PRED={pred} margin={margin:.4f} int8={int8_logits} (chloro={chloro}%, grad={grad}, luma={luma})")
                else:
                    print(f"[{len(frames):02d}/30] Frame #{cur_frame['frame_num']}: NO LEAF DETECTED -> "
                          f"reason={cur_frame.get('reject_reason')} (chloro={chloro}%, grad={grad}, luma={luma})")
                sys.stdout.flush()
                
                if len(frames) >= 30:
                    cur_frame = None
                    break
                    
            cur_frame = {
                "frame_num": int(m_hdr.group(1)),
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

if cur_frame is not None and cur_frame.get("frame_num") is not None and len(frames) < 30:
    frames.append(cur_frame)

s.close()

with open(JSON_PATH, "w", encoding="utf-8") as jf:
    json.dump(frames, jf, indent=2)

print(f"\nTask 87 validation capture complete: {len(frames)} frames recorded in {time.time() - t0:.1f}s.")
print(f"Log saved to: {LOG_PATH}")
print(f"Parsed JSON saved to: {JSON_PATH}")
