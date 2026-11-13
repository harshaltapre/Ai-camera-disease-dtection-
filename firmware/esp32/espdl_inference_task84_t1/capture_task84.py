import serial
import time
import sys

LOG_FILE = r"firmware/esp32/espdl_inference_task84_t1/task84_hardware_validation.log"

print("Connecting to COM27 at 115200 baud...")
try:
    ser = serial.Serial("COM27", 115200, timeout=1)
except Exception as e:
    print(f"Failed to open COM27: {e}")
    sys.exit(1)

# Reset board via DTR/RTS to catch full boot log cleanly from byte 0
ser.setDTR(False)
ser.setRTS(True)
time.sleep(0.1)
ser.setRTS(False)
time.sleep(0.1)

print("Capturing serial output for 35 seconds...")
lines = []
t_start = time.time()
with open(LOG_FILE, "w", encoding="utf-8") as f:
    while time.time() - t_start < 35:
        line = ser.readline()
        if line:
            text = line.decode("utf-8", errors="replace").rstrip()
            print(text)
            f.write(text + "\n")
            f.flush()

ser.close()
print(f"\nCapture complete. Log saved to {LOG_FILE}")
