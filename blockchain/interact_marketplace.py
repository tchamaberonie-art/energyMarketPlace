import tkinter as tk
from tkinter import ttk, messagebox
import json
from pathlib import Path
from datetime import datetime
from web3 import Web3
import serial # Added for GSM serial communication
import time    # Added for delays between AT commands

# -----------------------------
# GSM SIM900 Serial Setup
# -----------------------------
#  Update this port depending on your operating system:
# macOS/Linux example: '/dev/ttyUSB0' or '/dev/tty.wchusbserial1410'
# Windows example: 'COM4'
gsm = serial.Serial('/dev/tty.usbserial-AD0JZ9TA', baudrate=9600, timeout=5)
time.sleep(2)  # Wait for module to initialize

SAVE_HISTORY = False  

# -----------------------------
# Web3 + File Setup
# -----------------------------
GANACHE_URL = "http://127.0.0.1:7545"
web3 = Web3(Web3.HTTPProvider(GANACHE_URL))
if not web3.is_connected():
    raise Exception("[X] Web3 not connected to Ganache!")

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
CONTRACTS_DIR = BASE_DIR / "contracts"
RECEIPT_DIR = BASE_DIR / "receipt"
RECEIPT_DIR.mkdir(exist_ok=True)

EXPORT_FILE = DATA_DIR / "exported_energy.json"
DEPLOYED_PATH = CONTRACTS_DIR / "deployed_address.json"
ABI_PATH = CONTRACTS_DIR / "EnergyMarketplace_abi.json"

# -----------------------------
# Load Smart Contract
# -----------------------------
with open(DEPLOYED_PATH) as f:
    contract_address = json.load(f)["address"]
with open(ABI_PATH) as f:
    abi = json.load(f)["abi"]
contract = web3.eth.contract(address=contract_address, abi=abi)

# -----------------------------
# Accounts
# -----------------------------
SELLER = web3.eth.accounts[0]
BUYER = web3.eth.accounts[1]
SELLER_KEY = "0xe9d3c96a9a1ebaf8d33a5ac993cf61eb53a954ed911ebef7ee85543026ef4c37"
BUYER_KEY = "0x19a68529ff088c79cd10881216bed8b9606938de3316e95238ee73260e5372d9"

# -----------------------------
# Tariff Function
# -----------------------------
def get_tariff(season, hour):
    if season == "Winter":
        if 7 <= hour < 10 or 18 <= hour < 20:
            return "Peak", 4.50
        elif 6 <= hour < 22:
            return "Standard", 1.80
        else:
            return "Off-Peak", 1.00
    else:
        if 7 <= hour < 10 or 18 <= hour < 20:
            return "Peak", 2.00
        elif 6 <= hour < 22:
            return "Standard", 1.20
        else:
            return "Off-Peak", 0.80

# -----------------------------
# Helpers
# -----------------------------
TOKEN_FILE = DATA_DIR / "token_data.json"

def load_exported_tokens():
    if TOKEN_FILE.exists():
        with open(TOKEN_FILE) as f:
            data = json.load(f)
            return int(data.get("tokens", 0)), data.get("export_mwh", 0)
    return 0, 0

def send_tx(account, private_key, fn):
    nonce = web3.eth.get_transaction_count(account)
    tx = fn.build_transaction({
        "from": account,
        "nonce": nonce,
        "gas": 3000000,
        "gasPrice": web3.to_wei("20", "gwei"),
    })
    signed = web3.eth.account.sign_transaction(tx, private_key)
    tx_hash = web3.eth.send_raw_transaction(signed.raw_transaction)
    return web3.eth.wait_for_transaction_receipt(tx_hash)

# -----------------------------
# GSM SMS Sending Function (SIM900)
# ----------------------------
def send_sms_receipt(buyer_phone):
    try:
        # --- Normalize number to international format ---
        if not buyer_phone.startswith("+"):
            buyer_phone = "+27" + buyer_phone.lstrip("0")

        latest_file = RECEIPT_DIR / "latest_receipt.txt"
        if not latest_file.exists():
            print("[X] No receipt found.")
            return

        with open(latest_file, "r") as f:
            receipt_text = f.read().strip()

        def send_at(cmd, wait=1.5):
            gsm.reset_input_buffer()
            gsm.write((cmd + "\r").encode())
            time.sleep(wait)
            resp = gsm.read_all().decode(errors="ignore")
            print(f"→ {cmd}\n← {resp.strip()}")
            return resp

        # --- Initialize modem ---
        send_at("AT")
        send_at("ATE0")          # disable echo
        send_at("AT+CMEE=2")     # verbose errors
        send_at("AT+CMGF=1")     # text mode

        # --- Clean and prepare message for GSM ---
        safe_text = receipt_text.replace("\n", " ").replace("\r", " ")
        safe_text = ''.join(ch if 32 <= ord(ch) <= 126 else ' ' for ch in safe_text)
        safe_text = safe_text.strip()
        if len(safe_text) > 150:
            safe_text = safe_text[:150] + "..."
        print(f"[INFO] SMS content ({len(safe_text)} chars): {safe_text}")

        # --- Helper to actually send the text ---
        def do_send(msg_text):
            gsm.write(f'AT+CMGS="{buyer_phone}"\r'.encode())
            time.sleep(2)
            prompt = gsm.read_all().decode(errors="ignore")
            if ">" not in prompt:
                print(f"[X] No '>' prompt, got: {prompt}")
                return False

            print(f"[OK] Modem ready, sending to {buyer_phone}...")
            gsm.write(msg_text.encode('ascii', errors='ignore'))
            time.sleep(0.5)
            gsm.write(b"\x1A")  # Ctrl+Z
            gsm.flush()
            print("[OK] Ctrl+Z sent, waiting for modem confirmation...")

            t_end = time.time() + 20
            reply = b""
            while time.time() < t_end:
                chunk = gsm.read_all()
                if chunk:
                    reply += chunk
                if b"OK" in reply or b"ERROR" in reply:
                    break
                time.sleep(1)

            resp = reply.decode(errors="ignore").strip()
            print("←", resp)
            if "+CMGS" in resp and "OK" in resp:
                print(f"[success] SMS delivered successfully to {buyer_phone}")
                return True
            print(f"[X] GSM reported error or no +CMGS: {resp}")
            return False

        # --- Attempt send, retry once if needed ---
        success = do_send(safe_text)
        if not success:
            print("[!] Retrying once after 5 s...")
            time.sleep(5)
            do_send(safe_text)

    except Exception as e:
        print(f"[X] SIM900 Error: {e}")


# -----------------------------
# Save Receipt
# -----------------------------
def save_receipt(buyer_number, amount, cost_zar, tx_hash=None):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    receipt_text = (
        f"Energy Purchase Receipt\n"
        f"Date: {now}\n"
        f"Buyer Phone: {buyer_number}\n"
        f"Energy Bought: {amount} kWh\n"
        f"Cost: R{cost_zar:.2f}\n"
        f"Transaction Hash: {tx_hash if tx_hash else 'N/A'}\n"
        f"Status: Successful\n"
    )
    if SAVE_HISTORY:
        file_name = f"receipt_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        receipt_file = RECEIPT_DIR / file_name
    else:
        receipt_file = RECEIPT_DIR / "latest_receipt.txt"
    with open(receipt_file, "w") as f:
        f.write(receipt_text)

# -----------------------------
# GUI Functions
# -----------------------------
def sync_seller():
    exported_tokens, export_mwh = load_exported_tokens()
    current_balance = contract.functions.getBalance(SELLER).call()

    if exported_tokens > 0 and current_balance != exported_tokens:
        send_tx(SELLER, SELLER_KEY, contract.functions.setEnergy(SELLER, exported_tokens))
        log(f"[SUCCESS] Seller synced: {exported_tokens} tokens ({export_mwh:.2f} MWh)")
    else:
        log("[X] No new energy to sync or already up-to-date.")
    
    update_balances()

def buy_energy():
    try:
        phone = buyer_phone.get()
        amount = int(buyer_tokens.get())
        if not phone:
            messagebox.showerror("Input Error", "Enter phone number")
            return

        seller_tokens = contract.functions.energyBalance(SELLER).call()
        if amount > seller_tokens:
            messagebox.showerror("Error", f"Not enough energy. Seller has {seller_tokens} tokens.")
            return

        season = "Winter"
        hour = datetime.now().hour
        tariff_type, price = get_tariff(season, hour)
        cost_zar = amount * price

        receipt = send_tx(BUYER, BUYER_KEY, contract.functions.buyEnergy(SELLER, amount))
        log(f"[SUCCESS] Buyer {phone} bought {amount} kWh ({tariff_type}) → R{cost_zar:.2f}")

        save_receipt(phone, amount, cost_zar, receipt.transactionHash.hex())
        send_sms_receipt(phone)  #  Now uses GSM SIM900 instead of Africa's Talking
        update_balances()
    except Exception as e:
        messagebox.showerror("Transaction Error", str(e))
        log(f"[X] Transaction failed: {e}")

def update_balances():
    seller_tokens = contract.functions.energyBalance(SELLER).call()
    buyer_tokens_bal = contract.functions.energyBalance(BUYER).call()
    exported_tokens, export_mwh = load_exported_tokens()

    seller_balance_label.config(text=f"Seller: {seller_tokens} tokens ({export_mwh:.2f} MWh exported)")
    buyer_balance_label.config(text=f"Buyer: {buyer_tokens_bal} tokens")

    # Battery Progress (0–100%)
    max_tokens = max(exported_tokens, 1)
    percent = int((seller_tokens / max_tokens) * 100)
    battery_bar["value"] = percent
    battery_label.config(text=f"Battery: {percent}% ({seller_tokens}/{max_tokens} kWh)")

def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_box.insert(tk.END, f"{ts} | {msg}\n")
    log_box.see(tk.END)

# -----------------------------
# Tkinter Layout
# -----------------------------
root = tk.Tk()
root.title("Energy Marketplace Dashboard")

# Seller Panel
seller_frame = ttk.LabelFrame(root, text="Seller Panel")
seller_frame.pack(fill="x", padx=10, pady=5)
seller_balance_label = ttk.Label(seller_frame, text="Seller: 0 tokens")
seller_balance_label.pack(side="left", padx=5)
ttk.Button(seller_frame, text="Sync Seller", command=sync_seller).pack(side="right", padx=5)

# Buyer Panel
buyer_frame = ttk.LabelFrame(root, text="Buyer Panel")
buyer_frame.pack(fill="x", padx=10, pady=5)
ttk.Label(buyer_frame, text="Phone:").pack(side="left", padx=5)
buyer_phone = tk.StringVar()
ttk.Entry(buyer_frame, textvariable=buyer_phone, width=15).pack(side="left", padx=5)
ttk.Label(buyer_frame, text="Tokens:").pack(side="left", padx=5)
buyer_tokens = tk.StringVar()
ttk.Entry(buyer_frame, textvariable=buyer_tokens, width=10).pack(side="left", padx=5)
ttk.Button(buyer_frame, text="Buy Energy", command=buy_energy).pack(side="right", padx=5)

# Battery
battery_frame = ttk.LabelFrame(root, text="Seller Battery")
battery_frame.pack(fill="x", padx=10, pady=5)
battery_bar = ttk.Progressbar(battery_frame, orient="horizontal", length=300, mode="determinate")
battery_bar.pack(side="left", padx=5, pady=5)
battery_label = ttk.Label(battery_frame, text="Battery: 0%")
battery_label.pack(side="left", padx=5)

# Balances
buyer_balance_label = ttk.Label(root, text="Buyer: 0 tokens")
buyer_balance_label.pack(padx=10, pady=5)

# Log Box
log_frame = ttk.LabelFrame(root, text="Transaction Log")
log_frame.pack(fill="both", expand=True, padx=10, pady=5)
log_box = tk.Text(log_frame, height=12, wrap="word")
log_box.pack(fill="both", expand=True)

update_balances()
root.mainloop()
