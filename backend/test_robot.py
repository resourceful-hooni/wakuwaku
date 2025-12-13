import serial
import time
import sys
import glob

def list_serial_ports():
    """Lists serial port names on macOS"""
    if sys.platform.startswith('darwin'):
        ports = glob.glob('/dev/tty.*')
    else:
        ports = []
    return ports

def test_connection(port, baud=115200):
    print(f"🔌 Connecting to {port} at {baud} baud...")
    try:
        ser = serial.Serial(port, baud, timeout=2)
        time.sleep(2) # Wait for ESP32 reset
        print("✅ Serial port opened successfully.")
        
        # Send a test command
        print("📤 Sending 'HAPPY' command...")
        ser.write(b"HAPPY\n")
        
        # Read response if any
        print("📥 Waiting for response...")
        start = time.time()
        while time.time() - start < 3:
            if ser.in_waiting:
                line = ser.readline().decode().strip()
                print(f"   Received: {line}")
        
        print("📤 Sending 'STOP' command...")
        ser.write(b"STOP\n")
        ser.close()
        print("✅ Test finished.")
        return True
    except serial.SerialException as e:
        print(f"❌ Connection failed: {e}")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    print("=== ESP32 Connection Test ===")
    
    # 1. List ports
    ports = list_serial_ports()
    print(f"🔎 Found ports: {ports}")
    
    # 2. Try configured port
    target_port = '/dev/tty.usbserial-1420' # Default in app.py
    
    if len(sys.argv) > 1:
        target_port = sys.argv[1]
    
    print(f"\nTarget port: {target_port}")
    if target_port not in ports:
        print(f"⚠️ Warning: {target_port} not found in listed ports.")
    
    print("Proceeding with test...")
    test_connection(target_port)
