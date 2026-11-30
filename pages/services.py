"""Turning a customer's order into a Page. Used by the staff API and the Django admin."""
from django.core.files.base import ContentFile

from .models import Order, Page, PageVideo, Photo


def build_page_config(order):
    """Everything the page template needs, taken from the customer's brief."""
    b = order.brief
    letter = [p for p in b.get("letter", "").split("\n") if p.strip()]
    return {
        "theme": order.theme,
        "colors": {"primary": order.primary_color, "accent": order.accent_color},
        "font_style": order.font_style,
        "music": {"choice": order.music, "note": order.music_note},
        "tagline": "", "headline": "", "footer_line": "",
        "features": order.features,
        "letter": letter,
        "timeline": b.get("timeline", []),
        "reasons": b.get("reasons", []),
        "coupons": b.get("coupons", []),
        "shayari": {"text": b.get("shayari", ""), "language": b.get("shayari_language", ""), "tone": b.get("tone", "")},
        # Studio plan: raw answers for the team to write from
        "story": {k: b[k] for k in ("how_met", "memories", "qualities", "inside_jokes", "nicknames", "relationship") if k in b},
    }


def _ext(name):
    return name.rsplit(".", 1)[-1] if "." in name else "bin"


def create_page_from_order(order):
    """Build an unpublished Page (with copies of the media) and link it to the order."""
    if order.page_id:
        raise ValueError("This order already has a page.")
    page = Page(partner_one=order.partner_one, partner_two=order.partner_two, occasion=order.occasion,
                event_date=order.event_date, tier=order.tier, config=build_page_config(order))
    page.set_password(order.page_password)
    page.save()
    # Copies, so deleting either side never removes the other's file.
    for ph in order.photos.all():
        with ph.image.open("rb") as fh:
            new = Photo(page=page, caption=ph.caption, order=ph.order_index)
            new.image.save(f"copy.{_ext(ph.image.name)}", ContentFile(fh.read()), save=False)
            new.save()
    for v in order.videos.all():
        with v.file.open("rb") as fh:
            new = PageVideo(page=page, caption=v.caption, order=v.order_index)
            new.file.save(f"copy.{_ext(v.file.name)}", ContentFile(fh.read()), save=False)
            new.save()
    order.page = page
    order.status = Order.Status.IN_PROGRESS
    order.save()
    return page
