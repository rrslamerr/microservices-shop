from prometheus_client import Counter

ORDERS_CREATED_TOTAL = Counter(
    name="orders_created_total",
    documentation="Total number of created orders",
    labelnames=["status"],
)

ORDER_ITEMS_TOTAL = Counter(
    name="order_items_total",
    documentation="Total number of items in orders",
)
