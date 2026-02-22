"""
load_demo_data.py — Load realistic demo data into olist.db for Tattva AI demo.

Run once:  python load_demo_data.py
"""
import sqlite3, random, datetime, uuid, os

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "olist.db")
conn = sqlite3.connect(DB)
conn.execute("PRAGMA foreign_keys = OFF")  # disable FK checks during load
cur = conn.cursor()
random.seed(42)

def rand_dt(start=2017, end=2018):
    d = datetime.date(start, 1, 1).toordinal()
    e = datetime.date(end, 12, 31).toordinal()
    dt = datetime.date.fromordinal(random.randint(d, e))
    return f"{dt} {random.randint(0,23):02d}:{random.randint(0,59):02d}:{random.randint(0,59):02d}"

def uid(): return uuid.uuid4().hex

CITIES   = ["sao paulo","rio de janeiro","belo horizonte","curitiba","porto alegre",
            "salvador","fortaleza","manaus","recife","brasilia"]
STATES   = ["SP","RJ","MG","PR","RS","BA","CE","AM","PE","DF"]
CATS     = ["electronics","furniture","sports","books","health_beauty",
            "toys","computers","housewares","fashion","food"]
PAY_TYPES= ["credit_card","boleto","debit_card","voucher"]
STATUSES = ["delivered","shipped","canceled","processing","approved","invoiced"]
TITLES   = ["good","excellent","","bad","great","ok",""]
MESSAGES = ["Very good!","Excellent product.","","Not satisfied.","Would buy again!","","Fast delivery!"]

print(f"Loading demo data into {DB} ...")

# ─── Geolocation ─────────────────────────────────────────────────────────────
geo_rows = []
used_zips = set()
for _ in range(400):
    z = str(random.randint(10000, 99999))
    if z in used_zips: continue
    used_zips.add(z)
    ci = random.randint(0, len(CITIES)-1)
    geo_rows.append((z, round(random.uniform(-33,-1),6), round(random.uniform(-73,-34),6),
                     CITIES[ci], STATES[ci]))
cur.executemany(
    'INSERT OR REPLACE INTO olist_geolocation_dataset '
    '(geolocation_zip_code_prefix,geolocation_lat,geolocation_lng,geolocation_city,geolocation_state) VALUES (?,?,?,?,?)',
    geo_rows)
print(f"  geolocation: {len(geo_rows)} rows")
zip_list = list(used_zips)

# ─── Category Translation ─────────────────────────────────────────────────────
cat_rows = [(c, c.replace("_"," ").title()) for c in CATS]
cur.executemany(
    'INSERT OR REPLACE INTO product_category_name_translation '
    '(product_category_name, product_category_name_english) VALUES (?,?)',
    cat_rows)
print(f"  categories: {len(cat_rows)} rows")

# ─── Customers ───────────────────────────────────────────────────────────────
customer_ids = [uid() for _ in range(500)]
custs = []
for cid in customer_ids:
    ci = random.randint(0, len(CITIES)-1)
    custs.append((cid, uid(), random.choice(zip_list), CITIES[ci], STATES[ci]))
cur.executemany(
    'INSERT OR REPLACE INTO olist_customers_dataset '
    '(customer_id,customer_unique_id,customer_zip_code_prefix,customer_city,customer_state) VALUES (?,?,?,?,?)',
    custs)
print(f"  customers: {len(custs)} rows")

# ─── Sellers ─────────────────────────────────────────────────────────────────
seller_ids = [uid() for _ in range(80)]
sellers = []
for sid in seller_ids:
    ci = random.randint(0, len(CITIES)-1)
    sellers.append((sid, random.choice(zip_list), CITIES[ci], STATES[ci]))
cur.executemany(
    'INSERT OR REPLACE INTO olist_sellers_dataset '
    '(seller_id,seller_zip_code_prefix,seller_city,seller_state) VALUES (?,?,?,?)',
    sellers)
print(f"  sellers: {len(sellers)} rows")

# ─── Products ────────────────────────────────────────────────────────────────
product_ids = [uid() for _ in range(200)]
prods = []
for pid in product_ids:
    prods.append((pid, random.choice(CATS),
                  random.randint(20,80), random.randint(100,1000),
                  random.randint(1,5),   random.randint(200,5000),
                  random.randint(10,80), random.randint(5,50), random.randint(10,60)))
cur.executemany(
    'INSERT OR REPLACE INTO olist_products_dataset '
    '(product_id,product_category_name,product_name_lenght,product_description_lenght,'
    'product_photos_qty,product_weight_g,product_length_cm,product_height_cm,product_width_cm) VALUES (?,?,?,?,?,?,?,?,?)',
    prods)
print(f"  products: {len(prods)} rows")

# ─── Orders ──────────────────────────────────────────────────────────────────
order_ids = [uid() for _ in range(800)]
orders = []
for oid in order_ids:
    cid = random.choice(customer_ids)
    pur = rand_dt()
    orders.append((oid, cid, random.choice(STATUSES), pur, pur, pur, pur, pur))
cur.executemany(
    'INSERT OR REPLACE INTO olist_orders_dataset '
    '(order_id,customer_id,order_status,order_purchase_timestamp,order_approved_at,'
    'order_delivered_carrier_date,order_delivered_customer_date,order_estimated_delivery_date) VALUES (?,?,?,?,?,?,?,?)',
    orders)
print(f"  orders: {len(orders)} rows")

# ─── Order Items ─────────────────────────────────────────────────────────────
items = []
for oid in random.sample(order_ids, min(700, len(order_ids))):
    n = random.randint(1, 4)
    for i in range(1, n+1):
        price = round(random.uniform(15, 600), 2)
        items.append((oid, i, random.choice(product_ids), random.choice(seller_ids),
                      rand_dt(), price, round(price*0.08, 2)))
cur.executemany(
    'INSERT OR REPLACE INTO olist_order_items_dataset '
    '(order_id,order_item_id,product_id,seller_id,shipping_limit_date,price,freight_value) VALUES (?,?,?,?,?,?,?)',
    items)
print(f"  order_items: {len(items)} rows")

# ─── Payments ────────────────────────────────────────────────────────────────
payments = []
for oid in order_ids:
    val = round(random.uniform(30, 700), 2)
    payments.append((oid, 1, random.choice(PAY_TYPES), random.randint(1,12), val))
cur.executemany(
    'INSERT OR REPLACE INTO olist_order_payments_dataset '
    '(order_id,payment_sequential,payment_type,payment_installments,payment_value) VALUES (?,?,?,?,?)',
    payments)
print(f"  payments: {len(payments)} rows")

# ─── Reviews ─────────────────────────────────────────────────────────────────
reviews = []
for oid in random.sample(order_ids, min(750, len(order_ids))):
    score = random.choice([1,2,3,4,4,5,5,5])
    reviews.append((uid(), oid, score,
                    random.choice(TITLES), random.choice(MESSAGES),
                    rand_dt(), rand_dt()))
cur.executemany(
    'INSERT OR REPLACE INTO olist_order_reviews_dataset '
    '(review_id,order_id,review_score,review_comment_title,review_comment_message,'
    'review_creation_date,review_answer_timestamp) VALUES (?,?,?,?,?,?,?)',
    reviews)
print(f"  reviews: {len(reviews)} rows")

conn.commit()
conn.close()
print("\n✅ Demo data loaded successfully!")
print("   You can now upload olist.db in Tattva AI to see real data.")
