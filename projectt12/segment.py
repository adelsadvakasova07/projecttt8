
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# Путь к данным
BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "clean" / "sales.csv"

# Порог зоны риска
RISK_DAYS = 90

# Проверяем наличие файла
if not DATA_FILE.exists():
    raise FileNotFoundError(
        f"Файл не найден: {DATA_FILE}\n"
        "Проверь папку data/clean и наличие sales.csv"
    )

# Загружаем данные
s = pd.read_csv(DATA_FILE, parse_dates=["date"])

# Оставляем только оплаченные продажи
s = s.loc[s["status"].eq("paid")].copy()

# Проверяем необходимые столбцы
required = [
    "customer_id", "order_id", "date",
    "price", "quantity", "status"
]

for col in required:
    if col not in s.columns:
        raise ValueError(f"Нет необходимого столбца: {col}")

# Считаем выручку каждой строки
s["revenue"] = s["price"] * s["quantity"]

# Устраняем несогласованность customer_id:
# для каждого заказа выбираем наиболее часто встречающегося клиента.
# При равенстве выбираем ID по алфавиту.
conflicts = s.groupby("order_id")["customer_id"].nunique()
conflict_count = (conflicts > 1).sum()

customer_map = (
    s.groupby(["order_id", "customer_id"])
    .size()
    .reset_index(name="rows")
    .sort_values(
        ["order_id", "rows", "customer_id"],
        ascending=[True, False, True]
    )
    .drop_duplicates("order_id")
    .set_index("order_id")["customer_id"]
)

s["customer_id"] = s["order_id"].map(customer_map)

# Объединяем строки одного заказа
orders = s.groupby(
    ["customer_id", "order_id"],
    as_index=False
).agg(
    date=("date", "max"),
    amount=("revenue", "sum")
)

# Дата наблюдения — следующий день после последней продажи
as_of = orders["date"].max() + pd.Timedelta(days=1)

# Рассчитываем RFM
rfm = orders.groupby("customer_id").agg(
    last=("date", "max"),
    first=("date", "min"),
    frequency=("order_id", "nunique"),
    monetary=("amount", "sum")
)

rfm["recency"] = (as_of - rfm["last"]).dt.days
rfm["days_since_first"] = (as_of - rfm["first"]).dt.days

rfm = rfm.drop(columns=["last", "first"])

# Назначаем каждому клиенту один сегмент
def assign_segment(row):
    if row["recency"] > RISK_DAYS and row["frequency"] >= 2:
        return "В зоне риска"

    elif row["days_since_first"] <= 30:
        return "Новый"

    elif row["frequency"] >= 3:
        return "Постоянный"

    else:
        return "Прочий"


rfm["segment"] = rfm.apply(assign_segment, axis=1)

# Сохраняем клиентов
rfm.to_csv(
    BASE_DIR / "segments.csv",
    encoding="utf-8-sig"
)

# Считаем показатели сегментов
summary = rfm.groupby("segment").agg(
    customers=("monetary", "count"),
    revenue=("monetary", "sum"),
    average_check=("monetary", "mean")
)

# Средний чек рассчитываем по заказам
order_counts = orders.groupby(
    "customer_id"
)["order_id"].nunique()

rfm["orders_count"] = order_counts

summary["orders"] = rfm.groupby("segment")["orders_count"].sum()
summary["average_check"] = (
    summary["revenue"] / summary["orders"]
)

total_revenue = rfm["monetary"].sum()

summary["revenue_share"] = (
    summary["revenue"] / total_revenue * 100
)

summary.to_csv(
    BASE_DIR / "segment_summary.csv",
    encoding="utf-8-sig"
)

# Проверки
assert rfm.index.is_unique
assert abs(rfm["monetary"].sum() - orders["amount"].sum()) < 0.01
assert abs(summary["revenue"].sum() - total_revenue) < 0.01
assert abs(summary["revenue_share"].sum() - 100) < 0.01

print("Дата наблюдения:", as_of.date())
print("Несогласованных заказов:", conflict_count)
print("\nКоличество клиентов:")
print(rfm["segment"].value_counts())

print("\nИтоговая таблица:")
print(summary.round(2))

print("\nВсе проверки пройдены!")

# Диаграмма сегментов
rfm["segment"].value_counts().plot(
    kind="bar",
    title="Количество клиентов по сегментам"
)

plt.xlabel("Сегмент")
plt.ylabel("Количество клиентов")
plt.tight_layout()
plt.savefig(BASE_DIR / "segments_chart.png")
plt.close()

# График Recency - Monetary
for segment, group in rfm.groupby("segment"):
    plt.scatter(
        group["recency"],
        group["monetary"],
        label=segment,
        alpha=0.7
    )

plt.title("Recency - Monetary")
plt.xlabel("Recency (дни)")
plt.ylabel("Monetary (выручка)")
plt.legend()
plt.tight_layout()
plt.savefig(BASE_DIR / "recency_monetary.png")
plt.close()

print("\nФайлы успешно созданы!")
