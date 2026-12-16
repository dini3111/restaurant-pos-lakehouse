import argparse
import csv
import datetime
import json
import os
import random

OUTPUT_DIR = "sample_data"
STATE_FILE = os.path.join(OUTPUT_DIR, "generator_state.json")
COMPANY_NO = 1
INITIAL_STORES = 1100

DIVISIONS = {
    5: "GrillHouse",
    25: "Trattoria",
}

CITIES = [
    ("Dallas", "TX"), ("Austin", "TX"), ("Houston", "TX"),
    ("Chicago", "IL"), ("Tampa", "FL"), ("Orlando", "FL"),
    ("Atlanta", "GA"), ("Phoenix", "AZ"), ("Denver", "CO"),
]

INITIAL_MENU = [
    (5, "Classic Burger", "Entree", 14.50),
    (5, "BBQ Ribs", "Entree", 22.00),
    (5, "Loaded Fries", "Appetizer", 8.50),
    (5, "Chicken Wings", "Appetizer", 12.00),
    (5, "Craft Soda", "Beverage", 3.50),
    (5, "Grilled Ribeye", "Entree", 28.00),
    (25, "Margherita Pizza", "Entree", 16.00),
    (25, "Chicken Alfredo Pasta", "Entree", 19.50),
    (25, "Mozzarella Sticks", "Appetizer", 9.00),
    (25, "Tiramisu", "Dessert", 8.00),
    (25, "Espresso", "Beverage", 4.00),
    (25, "Lasagna Classica", "Entree", 21.00),
]


def write_csv(folder: str, filename: str, rows: list[dict]) -> None:
    dir_path = os.path.join(OUTPUT_DIR, folder)
    os.makedirs(dir_path, exist_ok=True)
    filepath = os.path.join(dir_path, filename)
    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def create_store_record(store_num: int, open_date: str) -> dict:
    # ~75% GrillHouse (Div 5), ~25% Trattoria (Div 25)
    div_no = 5 if store_num % 4 != 0 else 25
    city, state = random.choice(CITIES)
    return {
        "company_no": COMPANY_NO,
        "division_no": div_no,
        "organization_no": f"C{store_num:04d}",
        "brand": DIVISIONS[div_no],
        "city": city,
        "state": state,
        "open_date": open_date,
    }


def generate_transactions(
    stores: list[dict],
    menu_items: list[dict],
    start_check_id: int,
    start_check_item_id: int,
    num_checks: int,
    business_dt: str,
) -> tuple[list[dict], list[dict], int, int]:
    checks = []
    check_items = []
    check_item_id = start_check_item_id
    payment_types = ["cash", "credit_card", "debit_card", "mobile_payment"]

    menu_by_div = {
        5: [m for m in menu_items if m["division_no"] == 5],
        25: [m for m in menu_items if m["division_no"] == 25],
    }

    for check_id in range(start_check_id, start_check_id + num_checks):
        store = random.choice(stores)
        div_no = store["division_no"]
        selected_items = random.sample(menu_by_div[div_no], k=random.randint(1, 3))

        check_total = 0.0
        for item in selected_items:
            qty = random.randint(1, 3)
            unit_price = item["price"]
            check_total += qty * unit_price

            check_items.append({
                "check_item_id": check_item_id,
                "check_id": check_id,
                "item_id": item["item_id"],
                "quantity": qty,
                "unit_price": f"{unit_price:.2f}",
                "business_dt": business_dt,
            })
            check_item_id += 1

        checks.append({
            "company_no": COMPANY_NO,
            "division_no": div_no,
            "organization_no": store["organization_no"],
            "business_dt": business_dt,
            "check_id": check_id,
            "total_amount": f"{check_total:.2f}",
            "paid_via": random.choice(payment_types),
        })

    # Inject 4 intentional dirty-data records for Silver DQ testing
    next_id = start_check_id + num_checks

    # 1. Exact duplicate check_id
    checks.append(checks[0].copy())

    # 2. Missing organization_no
    bad_store = checks[1].copy()
    bad_store["check_id"] = next_id
    bad_store["organization_no"] = ""
    checks.append(bad_store)

    # 3. Negative total_amount
    neg_check = checks[2].copy()
    neg_check["check_id"] = next_id + 1
    neg_check["total_amount"] = "-45.50"
    checks.append(neg_check)

    # 4. Late-arriving check (2 days prior)
    dt_obj = datetime.datetime.strptime(business_dt, "%Y%m%d")
    late_dt = (dt_obj - datetime.timedelta(days=2)).strftime("%Y%m%d")
    late_check = checks[3].copy()
    late_check["check_id"] = next_id + 2
    late_check["business_dt"] = late_dt
    checks.append(late_check)

    return checks, check_items, next_id + 3, check_item_id


def run_full_load(business_dt: str, num_checks: int) -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    stores = [
        create_store_record(i, f"202{random.randint(0, 4)}-0{random.randint(1, 9)}-15")
        for i in range(1, INITIAL_STORES + 1)
    ]
    menu_items = [
        {
            "item_id": idx,
            "division_no": div_no,
            "item_name": name,
            "category": cat,
            "price": price,
            "effective_dt": business_dt,
        }
        for idx, (div_no, name, cat, price) in enumerate(INITIAL_MENU, start=1)
    ]

    checks, check_items, next_check_id, next_item_id = generate_transactions(
        stores, menu_items, 1, 1, num_checks, business_dt
    )

    write_csv("stores", f"stores_{business_dt}.csv", stores)
    write_csv("menu_items", f"menu_items_{business_dt}.csv", menu_items)
    write_csv("pos_checks", f"pos_checks_{business_dt}.csv", checks)
    write_csv("pos_check_items", f"pos_check_items_{business_dt}.csv", check_items)

    state = {
        "next_store_num": INITIAL_STORES + 1,
        "next_check_id": next_check_id,
        "next_check_item_id": next_item_id,
        "stores": stores,
        "menu_items": menu_items,
    }
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)

    print(
        f"[FULL LOAD] business_dt={business_dt} | "
        f"stores={len(stores)} | menu={len(menu_items)} | "
        f"checks={len(checks)} (next_check_id={next_check_id}) | "
        f"check_items={len(check_items)}"
    )


def run_incremental_load(business_dt: str, num_checks: int) -> None:
    if not os.path.exists(STATE_FILE):
        raise FileNotFoundError("No state file found. Run --mode full first.")

    with open(STATE_FILE, "r") as f:
        state = json.load(f)

    stores = state["stores"]
    menu_items = state["menu_items"]
    next_store_num = state["next_store_num"]

    # Simulate 2 new store openings (SCD Type 2 / Insert)
    new_stores = [
        create_store_record(next_store_num, business_dt),
        create_store_record(next_store_num + 1, business_dt),
    ]
    stores.extend(new_stores)

    # Simulate price increase (+1.00) on 2 menu items (SCD Type 2 / Update)
    updated_menu = []
    for item in menu_items[:2]:
        item["price"] = round(item["price"] + 1.00, 2)
        item["effective_dt"] = business_dt
        updated_menu.append(item)

    checks, check_items, next_check_id, next_item_id = generate_transactions(
        stores,
        menu_items,
        state["next_check_id"],
        state["next_check_item_id"],
        num_checks,
        business_dt,
    )

    write_csv("stores", f"stores_{business_dt}.csv", new_stores)
    write_csv("menu_items", f"menu_items_{business_dt}.csv", updated_menu)
    write_csv("pos_checks", f"pos_checks_{business_dt}.csv", checks)
    write_csv("pos_check_items", f"pos_check_items_{business_dt}.csv", check_items)

    state["next_store_num"] = next_store_num + 2
    state["next_check_id"] = next_check_id
    state["next_check_item_id"] = next_item_id
    state["stores"] = stores
    state["menu_items"] = menu_items

    with open(STATE_FILE, "w") as f:
        json.dump(state, f)

    print(
        f"[INCREMENTAL] business_dt={business_dt} | "
        f"new_stores={len(new_stores)} | menu_updates={len(updated_menu)} | "
        f"checks={len(checks)} (next_check_id={next_check_id}) | "
        f"check_items={len(check_items)}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Restaurant POS Data Generator")
    parser.add_argument("--mode", choices=["full", "incremental"], required=True)
    parser.add_argument("--date", default=datetime.datetime.now().strftime("%Y%m%d"))
    parser.add_argument("--checks", type=int, default=5000)
    args = parser.parse_args()

    if args.mode == "full":
        run_full_load(args.date, args.checks)
    else:
        run_incremental_load(args.date, args.checks)