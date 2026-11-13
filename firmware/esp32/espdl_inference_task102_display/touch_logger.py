import serial
import time
import sys

LOG_FILE = "touch_events.log"
PORT = 'COM13'

print(f"Opening {PORT} at 115200 baud, logging to {LOG_FILE}...", flush=True)
try:
    with serial.Serial(PORT, 115200, timeout=1) as ser, open(LOG_FILE, "a", encoding="utf-8") as f:
        ser.setDTR(False)
        ser.setRTS(False)
        f.write(f"\n=======================================================\n")
        f.write(f"--- 5-POINT CALIBRATION SESSION STARTED AT {time.ctime()} ---\n")
        f.write(f"=======================================================\n")
        f.flush()
        print("Logger active. Streaming COM27 output...", flush=True)
        while True:
            line = ser.readline()
            if line:
                decoded = line.decode('utf-8', errors='replace').rstrip()
                if decoded:
                    print(decoded, flush=True)
                    f.write(decoded + "\n")
                    f.flush()
except KeyboardInterrupt:
    print("Stopped by user.", flush=True)
except Exception as e:
    print("Error:", e, flush=True)
