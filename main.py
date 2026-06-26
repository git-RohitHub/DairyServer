from fastmcp import FastMCP
from supabase import create_client, Client
from dotenv import load_dotenv
import os

load_dotenv()

mcp = FastMCP("LOCAL DAIRY SERVER")

supabase: Client = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_KEY")
)


# ─────────────────────────────────────────────
# CUSTOMER TOOLS
# ─────────────────────────────────────────────

@mcp.tool
def add_customer(name: str, doj: str, milk_price: float, default_quantity: float):
    """Add a new customer to the dairy.

    Args:
        name: Customer's full name.
        doj: Date of joining in YYYY-MM-DD format.
        milk_price: Default price per litre (in ₹) agreed with this customer.
        default_quantity: Default contracted daily quantity in litres.
    """
    try:
        res = supabase.table("customers").insert({
            "name": name,
            "doj": doj,
            "milk_price": milk_price,
            "default_quantity": default_quantity
        }).execute()
        return {"message": "Customer added successfully", "customer_id": res.data[0]["id"]}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool
def delete_customer(customer_id: int):
    """Delete a customer from the customers table.
    Their supply history remains untouched in milk_supply.

    Args:
        customer_id: The customer's ID.
    """
    try:
        existing = supabase.table("customers").select("name").eq("id", customer_id).execute()
        if not existing.data:
            return {"error": f"No customer found with id {customer_id}"}

        supabase.table("customers").delete().eq("id", customer_id).execute()
        return {
            "message": f"Customer '{existing.data[0]['name']}' (id: {customer_id}) removed. Supply history preserved."
        }
    except Exception as e:
        return {"error": str(e)}


@mcp.tool
def list_customers():
    """List all registered customers."""
    try:
        res = supabase.table("customers").select("*").order("id").execute()
        return res.data
    except Exception as e:
        return {"error": str(e)}


@mcp.tool
def get_customer(customer_id: int):
    """Get details of a specific customer by their ID."""
    try:
        res = supabase.table("customers").select("*").eq("id", customer_id).execute()
        if not res.data:
            return {"error": f"No customer found with id {customer_id}"}
        return res.data[0]
    except Exception as e:
        return {"error": str(e)}


@mcp.tool
def update_customer_price(customer_id: int, new_price: float):
    """Update the default milk price for a customer.

    Args:
        customer_id: The customer's ID.
        new_price: New price per litre in ₹.
    """
    try:
        existing = supabase.table("customers").select("id").eq("id", customer_id).execute()
        if not existing.data:
            return {"error": f"No customer found with id {customer_id}"}

        supabase.table("customers").update({"milk_price": new_price}).eq("id", customer_id).execute()
        return {"message": f"Price updated to ₹{new_price} for customer {customer_id}"}
    except Exception as e:
        return {"error": str(e)}


# ─────────────────────────────────────────────
# MILK SUPPLY TOOLS
# ─────────────────────────────────────────────

@mcp.tool
def add_supply_entry(customer_id: int, date: str, milk_quantity: float,
                     milk_price: float, attendance: str = "present"):
    """Add a daily milk supply entry for a customer.

    Args:
        customer_id: The customer's ID.
        date: Date of supply in YYYY-MM-DD format.
        milk_quantity: Actual quantity supplied in litres (use 0 if absent).
        milk_price: Price per litre for this entry (can differ from default).
        attendance: 'present' or 'absent'.
    """
    try:
        res = supabase.table("milk_supply").insert({
            "customer_id": customer_id,
            "date": date,
            "milk_quantity": milk_quantity,
            "milk_price": milk_price,
            "attendance": attendance
        }).execute()
        amount = milk_quantity * milk_price
        return {"message": "Entry added", "amount": round(amount, 2)}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool
def update_supply_entry(customer_id: int, date: str, milk_quantity: float,
                        milk_price: float, attendance: str = "present"):
    """Update an existing daily milk supply entry for a customer.

    Args:
        customer_id: The customer's ID.
        date: Date of supply in YYYY-MM-DD format.
        milk_quantity: Actual quantity supplied in litres (use 0 if absent).
        milk_price: Price per litre for this entry (can differ from default).
        attendance: 'present' or 'absent'.
    """
    try:
        existing = supabase.table("milk_supply") \
            .select("id").eq("customer_id", customer_id).eq("date", date).execute()
        if not existing.data:
            return {"error": f"No entry found for customer {customer_id} on {date}."}

        supabase.table("milk_supply").update({
            "milk_quantity": milk_quantity,
            "milk_price": milk_price,
            "attendance": attendance
        }).eq("customer_id", customer_id).eq("date", date).execute()

        amount = milk_quantity * milk_price
        return {"message": "Entry updated", "amount": round(amount, 2)}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool
def delete_supply_entry(customer_id: int, date: str):
    """Delete a daily milk supply entry for a customer.

    Args:
        customer_id: The customer's ID.
        date: Date of supply in YYYY-MM-DD format.
    """
    try:
        existing = supabase.table("milk_supply") \
            .select("id").eq("customer_id", customer_id).eq("date", date).execute()
        if not existing.data:
            return {"error": f"No entry found for customer {customer_id} on {date}."}

        supabase.table("milk_supply") \
            .delete().eq("customer_id", customer_id).eq("date", date).execute()
        return {"message": f"Entry for customer {customer_id} on {date} deleted successfully."}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool
def list_supply_by_date(date: str):
    """Get all milk supply entries for a specific date (YYYY-MM-DD)."""
    try:
        res = supabase.table("milk_supply") \
            .select("id, date, milk_quantity, milk_price, attendance, customers(name)") \
            .eq("date", date).order("customers(name)").execute()
        return _flatten_supply(res.data)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool
def list_supply_by_month(year: int, month: int):
    """Get all milk supply entries for a given month.

    Args:
        year: e.g. 2026
        month: 1-12
    """
    try:
        start = f"{year}-{month:02d}-01"
        end   = f"{year}-{month:02d}-31"
        res = supabase.table("milk_supply") \
            .select("id, date, milk_quantity, milk_price, attendance, customers(name)") \
            .gte("date", start).lte("date", end) \
            .order("date").execute()
        return _flatten_supply(res.data)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool
def list_supply_by_year(year: int):
    """Get all milk supply entries for a given year.

    Args:
        year: e.g. 2026
    """
    try:
        res = supabase.table("milk_supply") \
            .select("id, date, milk_quantity, milk_price, attendance, customers(name)") \
            .gte("date", f"{year}-01-01").lte("date", f"{year}-12-31") \
            .order("date").execute()
        return _flatten_supply(res.data)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool
def list_supply_by_date_range(start_date: str, end_date: str):
    """Get all milk supply entries between two dates (inclusive).

    Args:
        start_date: Start date in YYYY-MM-DD format.
        end_date: End date in YYYY-MM-DD format.
    """
    try:
        res = supabase.table("milk_supply") \
            .select("id, date, milk_quantity, milk_price, attendance, customers(name)") \
            .gte("date", start_date).lte("date", end_date) \
            .order("date").execute()
        return _flatten_supply(res.data)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool
def get_customer_summary(customer_id: int, start_date: str, end_date: str):
    """Get a summary for a specific customer over a date range.

    Returns total days present, total litres supplied, and total amount due.

    Args:
        customer_id: The customer's ID.
        start_date: Start date in YYYY-MM-DD format.
        end_date: End date in YYYY-MM-DD format.
    """
    try:
        customer = supabase.table("customers").select("name").eq("id", customer_id).execute()
        if not customer.data:
            return {"error": f"No customer found with id {customer_id}"}

        res = supabase.table("milk_supply") \
            .select("milk_quantity, milk_price, attendance") \
            .eq("customer_id", customer_id) \
            .gte("date", start_date).lte("date", end_date) \
            .execute()

        rows = res.data
        if not rows:
            return {"error": "No entries found for this customer in the given range."}

        days_present  = sum(1 for r in rows if r["attendance"] == "present")
        days_absent   = sum(1 for r in rows if r["attendance"] == "absent")
        total_litres  = round(sum(r["milk_quantity"] for r in rows), 2)
        total_amount  = round(sum(r["milk_quantity"] * r["milk_price"] for r in rows), 2)

        return {
            "name":         customer.data[0]["name"],
            "days_present": days_present,
            "days_absent":  days_absent,
            "total_litres": total_litres,
            "total_amount": total_amount
        }
    except Exception as e:
        return {"error": str(e)}


# ── helper — Supabase nested join flatten karo ────────────────────────────────
def _flatten_supply(rows: list) -> list:
    result = []
    for r in rows:
        result.append({
            "id":            r["id"],
            "name":          r.get("customers", {}).get("name", "—"),
            "date":          r["date"],
            "milk_quantity": r["milk_quantity"],
            "milk_price":    r["milk_price"],
            "amount":        round(r["milk_quantity"] * r["milk_price"], 2),
            "attendance":    r["attendance"],
        })
    return result


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)