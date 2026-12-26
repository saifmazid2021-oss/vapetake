from scrapy.exceptions import DropItem

from vapospy_crawler.items import OfferItem
from vapospy_crawler.offer_policy import iso_timestamp, publish_link, strip_coupon


class OfferPolicyPipeline:
    """
    Runs before the CSV and Postgres pipelines so neither ever sees vapospy's
    affiliate links or promo codes: approved AWIN shops get our ID, every other
    shop gets a plain product link, and coupons are removed with the normal
    price restored. Also converts vapospy's date text to an ISO timestamp.
    """

    def process_item(self, item, spider):
        if not isinstance(item, OfferItem):
            return item

        link = publish_link(item.get("affiliate_url"))
        if link is None:
            raise DropItem(f"no safe link for {item.get('store_name')}: {item.get('affiliate_url')}")
        item["affiliate_url"] = link

        item["price"], item["old_price"], item["coupon_code"], item["coupon_note"] = strip_coupon(
            item.get("price"), item.get("old_price"), item.get("coupon_code"), item.get("coupon_note")
        )
        item["source_updated_at"] = iso_timestamp(item.get("source_updated_at"))
        return item
