from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.db import query, query_one

app = FastAPI(title="vapospy-clone API")

# Shops whose offers are hidden everywhere (Awin tracking offline). Remove an
# entry to show that shop again; no data is deleted.
HIDDEN_STORE_PATTERNS = ["%cannabox%"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/brands")
def list_brands():
    return query("SELECT id, name, slug FROM brands ORDER BY name")


@app.get("/categories")
def list_categories():
    return query(
        """SELECT c.id, c.uid, c.name, c.url, count(pc.product_id) AS product_count
           FROM categories c
           LEFT JOIN product_categories pc ON pc.category_id = c.id
           GROUP BY c.id ORDER BY c.name"""
    )


@app.get("/products")
def list_products(
    q: Optional[str] = None,
    brand: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = Query(24, le=100),
    offset: int = 0,
):
    # Exclude products with no visible retailer offers -- "ghost" entries
    # (discontinued/redirected pages on the source site) and products whose
    # only offers are from hidden shops -- so there are no empty cards.
    clauses = [
        "EXISTS (SELECT 1 FROM offers o JOIN stores s ON s.id = o.store_id "
        "WHERE o.product_id = p.id AND NOT (s.name ILIKE ANY (%s)))"
    ]
    params = [HIDDEN_STORE_PATTERNS]

    if q:
        clauses.append("p.name ILIKE %s")
        params.append(f"%{q}%")
    if brand:
        clauses.append("b.slug = %s")
        params.append(brand)
    if category:
        clauses.append(
            "p.id IN (SELECT pc.product_id FROM product_categories pc "
            "JOIN categories c ON c.id = pc.category_id WHERE c.uid = %s)"
        )
        params.append(category)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    rows = query(
        f"""SELECT p.id, p.uid, p.name, p.slug, p.url, v.low_price, v.high_price,
                   v.offer_count, b.name AS brand,
                   (SELECT url FROM images WHERE product_id = p.id ORDER BY position LIMIT 1) AS image
            FROM products p
            LEFT JOIN brands b ON b.id = p.brand_id
            JOIN LATERAL (
                SELECT min(o.price) AS low_price, max(o.price) AS high_price, count(*) AS offer_count
                FROM offers o JOIN stores s ON s.id = o.store_id
                WHERE o.product_id = p.id AND NOT (s.name ILIKE ANY (%s))
            ) v ON true
            {where}
            ORDER BY p.last_crawled_at DESC
            LIMIT %s OFFSET %s""",
        [HIDDEN_STORE_PATTERNS, *params, limit, offset],
    )
    total = query_one(
        f"""SELECT count(*) AS n FROM products p LEFT JOIN brands b ON b.id = p.brand_id {where}""",
        params,
    )
    return {"items": rows, "total": total["n"] if total else 0, "limit": limit, "offset": offset}


@app.get("/products/{slug}")
def get_product(slug: str):
    product = query_one(
        """SELECT p.*, b.name AS brand
           FROM products p LEFT JOIN brands b ON b.id = p.brand_id
           WHERE p.slug = %s""",
        (slug,),
    )
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    product["images"] = query(
        "SELECT url FROM images WHERE product_id = %s ORDER BY position", (product["id"],)
    )
    product["categories"] = query(
        """SELECT c.uid, c.name, c.url FROM categories c
           JOIN product_categories pc ON pc.category_id = c.id
           WHERE pc.product_id = %s""",
        (product["id"],),
    )
    product["offers"] = query(
        """SELECT o.price, o.old_price, o.coupon_code, o.coupon_note, o.affiliate_url,
                  o.position, o.source_updated_at, s.name AS store_name, s.logo_url AS store_logo,
                  s.country AS store_country, s.about_text AS store_about
           FROM offers o JOIN stores s ON s.id = o.store_id
           WHERE o.product_id = %s AND NOT (s.name ILIKE ANY (%s))
           ORDER BY o.price, o.position""",
        (product["id"], HIDDEN_STORE_PATTERNS),
    )
    prices = [o["price"] for o in product["offers"]]
    product["low_price"] = min(prices) if prices else None
    product["high_price"] = max(prices) if prices else None
    product["offer_count"] = len(prices)
    return product


@app.get("/products/{slug}/price-history")
def get_price_history(slug: str):
    product = query_one("SELECT id FROM products WHERE slug = %s", (slug,))
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return query(
        """SELECT ph.recorded_at, ph.price, ph.old_price, s.name AS store_name
           FROM price_history ph JOIN stores s ON s.id = ph.store_id
           WHERE ph.product_id = %s AND NOT (s.name ILIKE ANY (%s))
           ORDER BY ph.recorded_at""",
        (product["id"], HIDDEN_STORE_PATTERNS),
    )
