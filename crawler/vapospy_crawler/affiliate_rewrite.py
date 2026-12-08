import re

# AWIN merchant IDs (awinmid=) for programs vapetake.com's own publisher
# account (ID below) has actually been approved for. vapospy.com's scraped
# pages carry ITS OWN awinaffid in these links -- we swap it for ours so the
# commission attributes to vapetake.com instead. Add a merchant's mid here
# the day its AWIN "Join Program" application is approved; until then its
# links are left untouched (we'd earn nothing from them anyway).
OUR_AWINAFFID = "3114272"

APPROVED_AWIN_MIDS = {
    90805,  # ProVape
    68088,  # Cannabox.com
    70018,  # Dankstop.com
    38896,  # Olofly
    15607,  # Storz & Bickel
}

_AWINMID_RE = re.compile(r"awinmid=(\d+)")
_AWINAFFID_RE = re.compile(r"awinaffid=\d+")


def rewrite_affiliate_url(url):
    """Rewrite awin1.com/cread.php links for approved merchants to use our
    own awinaffid, leaving every other link (other AWIN merchants not yet
    approved, direct-retailer links, other networks) exactly as scraped."""
    if not url or "awin1.com/cread.php" not in url:
        return url

    mid_match = _AWINMID_RE.search(url)
    if not mid_match or int(mid_match.group(1)) not in APPROVED_AWIN_MIDS:
        return url

    return _AWINAFFID_RE.sub(f"awinaffid={OUR_AWINAFFID}", url)
