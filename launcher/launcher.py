import tkinter as tk
from tkinter import ttk, messagebox
import subprocess
import sys
from pathlib import Path
from datetime import datetime
from PIL import Image, ImageTk   # allows JPG/PNG logo resizing

# -----------------------------
# Paths to your scripts
# -----------------------------
BASE_DIR = Path("/Users/user/Desktop/research_project")
ENERGY_GEN = BASE_DIR / "energy_generation" / "main.py"
MARKETPLACE = BASE_DIR / "blockchain" / "interact_marketplace.py"

# -----------------------------
# Global process handles
# -----------------------------
gen_proc = None
market_proc = None

# -----------------------------
# Helpers
# -----------------------------
def log_message(msg):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_box.insert(tk.END, f"{now} | {msg}\n")
    log_box.see(tk.END)

def update_datetime():
    """Auto-update current date and time in entry fields."""
    now = datetime.now()
    date1.delete(0, tk.END)
    date1.insert(0, now.strftime("%Y-%m-%d"))
    date2.delete(0, tk.END)
    date2.insert(0, now.strftime("%H:%M:%S"))
    root.after(1000, update_datetime)

def update_status():
    """Update process status indicators (green/red)."""
    if gen_proc and gen_proc.poll() is None:
        energy_status.config(text="● Running", foreground="green")
    else:
        energy_status.config(text="● Stopped", foreground="red")

    if market_proc and market_proc.poll() is None:
        market_status.config(text="● Running", foreground="green")
    else:
        market_status.config(text="● Stopped", foreground="red")

    root.after(1000, update_status)

def launch_apps():
    global gen_proc, market_proc
    try:
        log_message("Launching Energy Simulation + Marketplace...")

        if test_combo.get() in ["Simulation Only", "Both"]:
            gen_proc = subprocess.Popen([sys.executable, str(ENERGY_GEN)])
            log_message(f"Energy Generation started (PID: {gen_proc.pid})")

        if test_combo.get() in ["Marketplace Only", "Both"]:
            market_proc = subprocess.Popen([sys.executable, str(MARKETPLACE)])
            log_message(f"Marketplace started (PID: {market_proc.pid})")

    except Exception as e:
        messagebox.showerror("Launch Error", str(e))
        log_message(f"Failed to launch: {e}")

def stop_apps():
    global gen_proc, market_proc
    if gen_proc:
        gen_proc.terminate()
        log_message("Energy Generation stopped.")
        gen_proc = None
    if market_proc:
        market_proc.terminate()
        log_message("Marketplace stopped.")
        market_proc = None

# -----------------------------
# Tkinter Layout
# -----------------------------
root = tk.Tk()
root.title("⚡ Energy Market Launcher Dashboard")
root.geometry("900x680")

# -----------------------------
# Logos Section
# -----------------------------
logo_frame = ttk.Frame(root)
logo_frame.pack(pady=(10, 5), fill="x")

try:
    # Left Logo (e.g., Milkor / Institution)
    left_logo_path = BASE_DIR / "launcher" / "logo_left.png"
    left_img = Image.open(left_logo_path)
    left_img = left_img.resize((120, 120))  # resize if needed
    left_logo = ImageTk.PhotoImage(left_img)
    left_label = tk.Label(logo_frame, image=left_logo)
    left_label.pack(side="left", padx=30)

    # Right Logo (e.g., Project or Partner)
    right_logo_path = BASE_DIR / "launcher" / "logo_right.png"
    right_img = Image.open(right_logo_path)
    right_img = right_img.resize((120, 120))
    right_logo = ImageTk.PhotoImage(right_img)
    right_label = tk.Label(logo_frame, image=right_logo)
    right_label.pack(side="right", padx=30)

except Exception as e:
    print(f" One or both logos failed to load: {e}")

# -----------------------------
# Header Text
# -----------------------------
header = tk.Label(root, text="Energy Market Launcher Dashboard",
                  font=("Arial", 22, "bold"), fg="white")
header.pack(pady=(0, 15))

# -----------------------------
# Controls Frame
# -----------------------------
controls = ttk.Frame(root)
controls.pack(fill="x", padx=10, pady=5)

# Select test combo
ttk.Label(controls, text="Select Mode:").grid(row=0, column=0, padx=5, sticky="w")
test_combo = ttk.Combobox(controls, values=["Simulation Only", "Marketplace Only", "Both"], state="readonly")
test_combo.set("Both")
test_combo.grid(row=0, column=1, padx=5)

# Date + Time (auto-populated)
ttk.Label(controls, text="Date:").grid(row=0, column=2, padx=5, sticky="w")
date1 = ttk.Entry(controls, width=12)
date1.grid(row=0, column=3, padx=5)

ttk.Label(controls, text="Time:").grid(row=0, column=4, padx=5, sticky="w")
date2 = ttk.Entry(controls, width=12)
date2.grid(row=0, column=5, padx=5)

# Launch + Stop buttons
ttk.Button(controls, text="Launch", command=launch_apps).grid(row=0, column=6, padx=10)
ttk.Button(controls, text="Stop", command=stop_apps).grid(row=0, column=7, padx=10)

# -----------------------------
# Status Indicators
# -----------------------------
status_frame = ttk.LabelFrame(root, text="Application Status")
status_frame.pack(fill="x", padx=10, pady=10)

ttk.Label(status_frame, text="Energy Generation:").grid(row=0, column=0, padx=5, sticky="w")
energy_status = ttk.Label(status_frame, text="● Stopped", foreground="red")
energy_status.grid(row=0, column=1, padx=5, sticky="w")

ttk.Label(status_frame, text="Marketplace:").grid(row=1, column=0, padx=5, sticky="w")
market_status = ttk.Label(status_frame, text="● Stopped", foreground="red")
market_status.grid(row=1, column=1, padx=5, sticky="w")

# -----------------------------
# Log Box
# -----------------------------
log_frame = ttk.LabelFrame(root, text="System Log")
log_frame.pack(fill="both", expand=True, padx=10, pady=10)
log_box = tk.Text(log_frame, wrap="word", font=("Courier", 10))
log_box.pack(fill="both", expand=True)

# -----------------------------
# Start auto-updating date, time, and status
# -----------------------------
update_datetime()
update_status()

root.mainloop()
