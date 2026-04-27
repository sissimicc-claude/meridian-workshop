from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from pydantic import BaseModel
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders

app = FastAPI(title="Factory Inventory Management System")

QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    if not month or month == 'all':
        return items
    if month.startswith('Q'):
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        return [item for item in items if month in item.get('order_date', '')]
    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    filtered = items
    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]
    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]
    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]
    return filtered

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    has_purchase_order: Optional[bool] = False

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

class CreatePurchaseOrderRequest(BaseModel):
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    notes: Optional[str] = None

@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(warehouse: Optional[str] = None, category: Optional[str] = None):
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None, category: Optional[str] = None,
    status: Optional[str] = None, month: Optional[str] = None
):
    return filter_by_month(apply_filters(orders, warehouse, category, status), month)

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog():
    result = []
    for item in backlog_items:
        item_dict = dict(item)
        item_dict["has_purchase_order"] = any(po["backlog_item_id"] == item["id"] for po in purchase_orders)
        result.append(item_dict)
    return result

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None, category: Optional[str] = None,
    status: Optional[str] = None, month: Optional[str] = None
):
    filtered_inventory = apply_filters(inventory_items, warehouse, category)
    filtered_orders = filter_by_month(apply_filters(orders, warehouse, category, status), month)
    return {
        "total_inventory_value": round(sum(i["quantity_on_hand"] * i["unit_cost"] for i in filtered_inventory), 2),
        "low_stock_items": len([i for i in filtered_inventory if i["quantity_on_hand"] <= i["reorder_point"]]),
        "pending_orders": len([o for o in filtered_orders if o["status"] in ["Processing", "Backordered"]]),
        "total_backlog_items": len(backlog_items),
        "total_orders_value": sum(o["total_value"] for o in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    return recent_transactions

@app.get("/api/reports/quarterly")
def get_quarterly_reports(
    warehouse: Optional[str] = None, category: Optional[str] = None,
    status: Optional[str] = None, month: Optional[str] = None
):
    filtered = filter_by_month(apply_filters(orders, warehouse, category, status), month)
    quarters = {}
    for order in filtered:
        od = order.get('order_date', '')
        if   '2025-01' in od or '2025-02' in od or '2025-03' in od: q = 'Q1-2025'
        elif '2025-04' in od or '2025-05' in od or '2025-06' in od: q = 'Q2-2025'
        elif '2025-07' in od or '2025-08' in od or '2025-09' in od: q = 'Q3-2025'
        elif '2025-10' in od or '2025-11' in od or '2025-12' in od: q = 'Q4-2025'
        else: continue
        if q not in quarters:
            quarters[q] = {'quarter': q, 'total_orders': 0, 'total_revenue': 0, 'delivered_orders': 0, 'avg_order_value': 0}
        quarters[q]['total_orders'] += 1
        quarters[q]['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            quarters[q]['delivered_orders'] += 1
    result = []
    for q, data in quarters.items():
        if data['total_orders'] > 0:
            data['avg_order_value'] = round(data['total_revenue'] / data['total_orders'], 2)
            data['fulfillment_rate'] = round((data['delivered_orders'] / data['total_orders']) * 100, 1)
        result.append(data)
    return sorted(result, key=lambda x: x['quarter'])

@app.get("/api/reports/monthly-trends")
def get_monthly_trends(
    warehouse: Optional[str] = None, category: Optional[str] = None,
    status: Optional[str] = None, month: Optional[str] = None
):
    filtered = filter_by_month(apply_filters(orders, warehouse, category, status), month)
    months = {}
    for order in filtered:
        od = order.get('order_date', '')
        if not od: continue
        mk = od[:7]
        if mk not in months:
            months[mk] = {'month': mk, 'order_count': 0, 'revenue': 0, 'delivered_count': 0}
        months[mk]['order_count'] += 1
        months[mk]['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            months[mk]['delivered_count'] += 1
    return sorted(months.values(), key=lambda x: x['month'])

# ── Restocking ────────────────────────────────────────────────────────────────

@app.get("/api/restocking/recommendations")
def get_restocking_recommendations(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    budget: Optional[float] = None
):
    demand_by_sku = {d["item_sku"]: d for d in demand_forecasts}
    filtered = apply_filters(inventory_items, warehouse, category)

    recommendations = []
    for item in filtered:
        qty = item["quantity_on_hand"]
        reorder = item["reorder_point"]
        if qty > reorder:
            continue

        if qty == 0:
            priority, priority_order = "critical", 0
        elif qty < reorder * 0.5:
            priority, priority_order = "high", 1
        else:
            priority, priority_order = "medium", 2

        demand = demand_by_sku.get(item["sku"])
        target = reorder * 2
        if demand:
            target = max(target, demand.get("forecasted_demand", 0))
        recommended_qty = max(target - qty, 1)
        estimated_cost = round(recommended_qty * item["unit_cost"], 2)

        recommendations.append({
            "id": item["id"],
            "sku": item["sku"],
            "name": item["name"],
            "category": item["category"],
            "warehouse": item["warehouse"],
            "quantity_on_hand": qty,
            "reorder_point": reorder,
            "recommended_qty": recommended_qty,
            "unit_cost": item["unit_cost"],
            "estimated_cost": estimated_cost,
            "priority": priority,
            "priority_order": priority_order,
        })

    recommendations.sort(key=lambda x: (x["priority_order"], x["quantity_on_hand"]))

    if budget and budget > 0:
        result, running = [], 0.0
        for rec in recommendations:
            if running + rec["estimated_cost"] <= budget:
                result.append(rec)
                running += rec["estimated_cost"]
            else:
                rec_copy = dict(rec)
                rec_copy["over_budget"] = True
                result.append(rec_copy)
        return result

    return recommendations

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
