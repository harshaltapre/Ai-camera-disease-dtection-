import serial
port = serial.Serial("COM27", 115200, timeout=1)
print("Port opened")
port.close()
