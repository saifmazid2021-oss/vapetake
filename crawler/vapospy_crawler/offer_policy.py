import re
from datetime import datetime
from urllib.parse import parse_qs, quote, unquote, urlparse, urlunparse

OUR_AWINAFFID = "3114272"

# AWIN programs vapetake.com is approved for. Only these get our affiliate ID.
# Add a merchant the day its application is approved; everything else is
# published as a plain product link with no affiliate code at all.
APPROVED_AWIN = {
    70018: "Dankstop.com",
    38896: "Olofly",
    15607: "Storz & Bickel (USA)",
    90805: "ProVape",
}

# Query params that carry the real merchant URL inside an affiliate redirect.
_DEST_PARAMS = ("ued", "urllink", "url", "u")

# Affiliate-network redirect hosts. A link still on one of these after
# unwrapping has no usable merchant URL.
_NETWORK_HOST_RE = re.compile(
    r"(^|\.)(awin1|shareasale|tkqlhce|dpbolvw|jdoqocy|anrdoezrs|kqzyfj|sjv|pxf|evyy|ojrq|idevaffiliate)\.(com|io|net)$"
)


def _unwrap(url):
    """Follow affiliate redirect wrappers down to the merchant's own URL."""
    for _ in range(3):
        parsed = urlparse(url)
        found = None
        qs = parse_qs(parsed.query)
        for key in _DEST_PARAMS:
            for value in qs.get(key, []):
                if value.lower().startswith("http%"):
                    value = unquote(value)
                if value.lower().startswith("http") and urlparse(value).netloc != parsed.netloc:
                    found = value
                    break
            if found:
                break
        if not found:
            return url
        url = found
    return url


def plain_product_url(url):
    """Merchant product URL with every query string and fragment removed,
    or None if the link can't be resolved to a merchant URL."""
    if not url:
        return None
    parsed = urlparse(_unwrap(url))
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    if _NETWORK_HOST_RE.search(parsed.netloc.lower()):
        return None
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))


def _awin_mid(url):
    parsed = urlparse(url)
    if not parsed.netloc.lower().endswith("awin1.com"):
        return None
    mid = parse_qs(parsed.query).get("awinmid", [None])[0]
    return int(mid) if mid and mid.isdigit() else None


def publish_link(url):
    """The link to publish for an offer, or None if none can be built safely."""
    dest = plain_product_url(url)
    if dest is None or "vapospy" in dest.lower():
        return None
    mid = _awin_mid(url)
    if mid in APPROVED_AWIN:
        return (
            f"https://www.awin1.com/cread.php?awinmid={mid}"
            f"&awinaffid={OUR_AWINAFFID}&ued={quote(dest, safe='')}"
        )
    return dest


def strip_coupon(price, old_price, coupon_code, coupon_note):
    """Remove every coupon and put the normal price back. `price` on a coupon
    offer is the coupon-applied price; `old_price` is the normal price."""
    if not coupon_code and not coupon_note:
        return price, old_price, None, None
    if old_price is not None and price is not None and old_price > price:
        price = old_price
    return price, None, None, None


def iso_timestamp(text):
    """vapospy shows "Dec 7, 2026, 7:36 PM"; the production Postgres rejects that
    text for a timestamptz column, which silently stopped every offer write.
    Returns an ISO timestamp, or None if the text can't be parsed."""
    if not text:
        return None
    for fmt in ("%b %d, %Y, %I:%M %p", "%B %d, %Y, %I:%M %p"):
        try:
            return datetime.strptime(text.strip(), fmt).isoformat()
        except ValueError:
            continue
    return None
