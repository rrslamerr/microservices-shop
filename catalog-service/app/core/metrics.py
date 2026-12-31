from prometheus_client import Counter

PRODUCTS_CREATED_TOTAL = Counter(
    name="products_created_total",
    documentation="Total number of created products",
    labelnames=["status"],
)
