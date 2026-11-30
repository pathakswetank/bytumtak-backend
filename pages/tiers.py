"""Pricing tiers. Prices are starting hypotheses (INR) to be tested with real customers."""

TIERS = {
    "spark": {
        "name": "Spark", "price_inr": 299, "max_photos": 10, "max_videos": 0, "pdf_card": False,
        "custom_music": False, "remove_branding": False, "months_live": 6,
        "blurb": "Timeline, gallery and a heartfelt letter.",
    },
    "forever": {
        "name": "Forever", "price_inr": 799, "max_photos": 40, "max_videos": 2, "pdf_card": True,
        "custom_music": True, "remove_branding": True, "months_live": 36,
        "blurb": "Everything: envelope letter, balloons, coupon book, PDF card.",
    },
    "studio": {
        "name": "Studio", "price_inr": 1999, "max_photos": 40, "max_videos": 3, "pdf_card": True,
        "custom_music": True, "remove_branding": True, "months_live": 36,
        "blurb": "Done for you: we write the shayari, timeline and letter.",
    },
}

MAX_VIDEO_MB = 50
