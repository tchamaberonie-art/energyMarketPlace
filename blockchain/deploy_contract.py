from web3 import Web3
import json
from pathlib import Path

# -----------------------------
# Connect to Ganache
# -----------------------------
GANACHE_URL = "http://127.0.0.1:7545"  # Ganache RPC
web3 = Web3(Web3.HTTPProvider(GANACHE_URL))

if not web3.is_connected():
    raise Exception("[X] Web3 not connected to Ganache!")

# -----------------------------
# Load deployer account
# -----------------------------
DEPLOYER = "0xd65Ca777931Dd8BA330B7262648D83Ea720D6486"         
PRIVATE_KEY = "0xe9d3c96a9a1ebaf8d33a5ac993cf61eb53a954ed911ebef7ee85543026ef4c37"   # copy from Ganache (key icon)

# -----------------------------
# Load ABI + Bytecode
# -----------------------------
CONTRACT_PATH = Path(__file__).resolve().parents[1] / "contracts" / "EnergyMarketplace_abi.json"
with open(CONTRACT_PATH) as f:
    contract_json = json.load(f)
    abi = contract_json["abi"]
    bytecode = contract_json["bytecode"]
    EnergyMarketplace = web3.eth.contract(abi=abi, bytecode=bytecode)

# -----------------------------
# Deploy Contract
# -----------------------------
contract = web3.eth.contract(abi=abi, bytecode=bytecode)
nonce = web3.eth.get_transaction_count(DEPLOYER)

tx = contract.constructor().build_transaction({
    "from": DEPLOYER,
    "nonce": nonce,
    "gas": 3000000,
    "gasPrice": web3.to_wei("20", "gwei"),
})

signed_tx = web3.eth.account.sign_transaction(tx, PRIVATE_KEY)
tx_hash = web3.eth.send_raw_transaction(signed_tx.raw_transaction)

print(" Deploying... TX Hash:", tx_hash.hex())
receipt = web3.eth.wait_for_transaction_receipt(tx_hash)

print("[SUCCESS] Contract deployed at:", receipt.contractAddress)

# Save contract address
DEPLOYED_FILE = Path(__file__).resolve().parents[1] / "contracts" / "deployed_address.json"
with open(DEPLOYED_FILE, "w") as f:
    json.dump({"address": receipt.contractAddress}, f, indent=4)
