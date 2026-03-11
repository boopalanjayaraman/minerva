"""
Generate a hardware device API key and its bcrypt hash.

Run once per device:
    python scripts/create_device_key.py

Copy the raw key into the hardware device's config.py.
Copy the hash into DEVICE_API_KEY_HASH in backend/.env.
"""
import secrets
import bcrypt


def main() -> None:
    raw_key = secrets.token_hex(32)
    key_hash = bcrypt.hashpw(raw_key.encode(), bcrypt.gensalt()).decode()

    print("\n=== Minerva Device Key Generator ===\n")
    print(f"Raw API key  (put in hardware config.py):\n  {raw_key}\n")
    print(f"Bcrypt hash  (put in backend/.env as DEVICE_API_KEY_HASH):\n  {key_hash}\n")
    print("Keep the raw key secret. Only the hash goes into version control (via .env).")


if __name__ == "__main__":
    main()
