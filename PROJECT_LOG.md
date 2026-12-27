# VapeTake project log

## 2026-12-08 — first AWIN swap (commit d30b0d4, pushed, crawl ran)
- Rewrote vapospy's `awinaffid=1241643` to our `3114272` for approved shops.
- Found the scheduled crawl had been auto-disabled by GitHub (`disabled_inactivity`); re-enabled via API.
- Superseded by the 2026-12-26 policy below (that module was replaced).

## 2026-12-26/27 — link and coupon policy (LIVE: backup, crawler+crawl, one-time cleanup, then API/site)
Owner's rules: our Awin ID 3114272 only on Dankstop (70018), Olofly (38896), Storz & Bickel USA (15607),
ProVape (90805, all four confirmed in Awin by owner); hide Cannabox (Awin tracking offline);
every other shop gets a plain product link; strip ALL coupons (owner said strip all) and show the normal price; hide offers whose page address contains "vapospy" (5 City Vaporizer offers).

Files:
- `crawler/vapospy_crawler/offer_policy.py` — all rules. Add a shop to `APPROVED_AWIN` when Awin approves it.
- `crawler/vapospy_crawler/policy_pipeline.py` — runs first (priority 50) so CSV + Postgres never see old codes/links. Future crawls re-apply it.
- `api/app/main.py` — `HIDDEN_STORE_PATTERNS` hides Cannabox at read time (nothing deleted); product "from $" and offer count are now computed from visible offers only; offers sorted by price.
- `.github/workflows/backup-offers.yml` — manual: snapshot `offers` into `offers_backup_YYYYMMDD` (never overwrites) + read-only audit.
- `.github/workflows/crawl.yml` — new step after the crawl deletes offers not refreshed in 6h, only if >=90% were refreshed.
- Removed `affiliate_rewrite.py` (replaced by offer_policy.py) and reverted my inline edit in `pipelines.py`.

Tested on the dev DB (docker, port 5433) with all 4,667 scraped offers: 0 old IDs, 0 vapospy coupons,
343 offers on our Awin ID, 4,324 plain links, 0 dropped. Dev DB now holds the post-policy data.

Known side effects: price_history rows from before the change contain coupon-discounted prices, so charts show
one step up for coupon offers. 5 City Vaporizer offers link to merchant pages whose own slug says "vapospy-promo".

Restore (if ever needed): `UPDATE offers o SET price=b.price, old_price=b.old_price, coupon_code=b.coupon_code,
coupon_note=b.coupon_note, affiliate_url=b.affiliate_url FROM offers_backup_YYYYMMDD b WHERE o.id=b.id;`

### Bug found during backup audit (2026-12-26): offers had not been written for weeks
Production audit before publishing: 3,991 offers, ALL older than 36h, 975 still on the old ID, 0 on ours.
Cause: vapospy's date text ("Dec 7, 2026, 7:36 PM") is rejected by the Railway Postgres for the timestamptz
column (local Docker Postgres accepts it, which hid the bug). Every offer upsert failed, the crawl still
reported success. Fix: `iso_timestamp()` in offer_policy.py, applied in policy_pipeline.py.
Live smoke test (300 items from vapospy.com into the dev DB): 165 offers written, 0 old IDs, 0 coupons.
Backup taken: table `offers_backup_20261226` (3,991 rows = live rows).

### Production result (2026-12-27)
Crawl 52001909249 (3h, 27,208 items) wrote 18,569 offers. Source site grew: 4,011 products, 235 stores (was ~1,100 / 60).
vapospy renamed its stores (uids like `dankstop-com`); the old store rows now have 0 offers (harmless leftovers).
The built-in cleanup skipped (82% of offers fresh, <90%) because 3,991 dead legacy rows (weeks of failed writes) were 18% of the table.
One-time cleanup run with the same safeguard measured on products (3,750/4,011 = 93.5% re-crawled): deleted exactly those 3,991 rows.
All deleted rows remain in `offers_backup_20261226`. Final audit: 18,569 offers, 0 old ID, 0 coupons, 0 "vapospy" URLs,
740 offers on our Awin ID (Dankstop 708, Olofly 22, Storz & Bickel 10). ProVape and Cannabox are no longer listed by vapospy (0 offers).
7 City Vaporizer offers dropped by the "vapospy in address" rule.

### Open issues (not fixed, outside this task)
- Brand slug collision: brands "BigFUN!" and "BigFUN" both slugify to `bigfun` -> `brands_slug_key` violation, ~20 products fail to save each crawl.
- price_history now gets ~18.5k rows per daily crawl.
- Temporary workflows `db-readonly-query.yml` and `one-time-cleanup.yml` were used for diagnosis and then deleted.
