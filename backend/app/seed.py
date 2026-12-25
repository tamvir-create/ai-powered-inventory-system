"""Seed script: creates the three pilot users and the four pilot materials.

Run once (safe to run again):
    .venv\\Scripts\\python.exe -m app.seed

Passwords come from .env (SEED_*_PASSWORD). This script does not create stock
transactions, because only approved transactions may change stock.
"""

import psycopg

from app.core.config import settings
from app.core.security import hash_password
from app.database.connection import conninfo

USERS = [
    ("System Administrator", settings.seed_admin_username, "ADMIN", settings.seed_admin_password),
    ("Inventory Manager", settings.seed_manager_username, "INVENTORY_MANAGER", settings.seed_manager_password),
    ("Inventory Officer", settings.seed_officer_username, "INVENTORY_OFFICER", settings.seed_officer_password),
]

ITEMS = [
    ("FAB-001", "Woven Fabric - Main Trouser Fabric", "WOVEN_FABRIC", "Meter", 100, "Indigo Blue",
     "Main trouser fabric"),
    ("THR-001", "Sewing Thread", "SEWING_THREAD", "Cone", 5, None, "Stitching thread"),
    ("BTN-001", "Pants Button", "BUTTON", "Piece", 200, None, "Trouser front button"),
    ("ZIP-001", "Pants Zipper", "ZIPPER", "Piece", 100, None, "Trouser fly zipper"),
]


def main() -> None:
    with psycopg.connect(conninfo(), autocommit=True) as conn:
        for full_name, username, role, password in USERS:
            if not password:
                print(f"[skip] Password for {username} is empty in .env")
                continue
            exists = conn.execute(
                "SELECT 1 FROM app_users WHERE username = %s", (username,)
            ).fetchone()
            if exists:
                print(f"[exists] user {username} ({role})")
                continue
            conn.execute(
                """
                INSERT INTO app_users (full_name, username, email, password_hash, role)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (full_name, username, f"{username}@factory.local", hash_password(password), role),
            )
            print(f"[created] user {username} ({role})")

        for code, name, category, unit, minimum, colour, description in ITEMS:
            exists = conn.execute(
                "SELECT 1 FROM inventory_items WHERE item_code = %s", (code,)
            ).fetchone()
            if exists:
                print(f"[exists] item {code}")
                continue
            conn.execute(
                """
                INSERT INTO inventory_items
                    (item_code, item_name, category, unit, minimum_stock, colour, description)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (code, name, category, unit, minimum, colour, description),
            )
            print(f"[created] item {code} - {name}")

    print("Seed complete. Usernames and passwords are in .env (SEED_* variables).")


if __name__ == "__main__":
    main()
