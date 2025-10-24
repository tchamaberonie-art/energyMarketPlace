import serial
import time

# ----------------------------------------
#  CONFIGURATION
# ----------------------------------------
# Change this to match your system:
#   Windows  → "COM4"
#   Linux    → "/dev/ttyUSB0"
#   macOS    → "/dev/tty.wchusbserial1410"
PORT = "/dev/tty.usbserial-AD0JZ9TA"
BAUD = 9600
PHONE = "+27743327916"      # Replace with your full phone number (+countrycode)
MESSAGE = "Test message from SIM900 via Python "

# ----------------------------------------
#  INITIALIZE SERIAL CONNECTION
# ----------------------------------------
try:
    gsm = serial.Serial(PORT, BAUD, timeout=5)
    time.sleep(2)
    print(f"[OK] Connected to GSM module on {PORT} @ {BAUD} baud.\n")
except Exception as e:
    print(f"[X] Could not open serial port: {e}")
    exit()

def send_cmd(cmd, wait=1.0):
    """Helper to send AT command and read response"""
    gsm.write((cmd + "\r").encode())
    time.sleep(wait)
    resp = gsm.read_all().decode(errors="ignore")
    print(f"→ {cmd}\n← {resp}\n")
    return resp

# ----------------------------------------
#  TEST SEQUENCE
# ----------------------------------------
print("[1] Checking modem response...")
send_cmd("AT")

print("[2] Checking SIM signal quality...")
send_cmd("AT+CSQ")

print("[3] Checking SIM registration on network...")
send_cmd("AT+CREG?")

print("[4] Setting SMS text mode...")
send_cmd("AT+CMGF=1")

# OPTIONAL: set SMSC if required by your carrier (uncomment and edit)
# send_cmd('AT+CSCA="+2781191"')  # Vodacom South Africa example

print(f"[5] Sending message to {PHONE}...")
gsm.write(f'AT+CMGS="{PHONE}"\r'.encode())
time.sleep(1)
gsm.write(MESSAGE.encode() + b"\r")
time.sleep(1)
gsm.write(bytes([26]))  # Ctrl+Z to send
time.sleep(5)
resp = gsm.read_all().decode(errors="ignore")
print("←", resp)

print("\n Test complete! Check your phone for the message.")
gsm.close()
