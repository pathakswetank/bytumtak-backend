"""Create fictional demo orders so the /studio dashboard has something to show.

    python manage.py seed_demo            add the demo orders
    python manage.py seed_demo --clear    remove them again (only orders tagged DEMO DATA)
"""
import io
from datetime import date, timedelta

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from PIL import Image, ImageDraw

from pages.models import Order, OrderPhoto, OrderVideo, Page
from pages.services import create_page_from_order

TAG = "DEMO DATA"


def gradient(c1, c2, size=(900, 675)):
    top, bottom = Image.new("RGB", (1, 1), c1).getpixel((0, 0)), Image.new("RGB", (1, 1), c2).getpixel((0, 0))
    im = Image.new("RGB", size)
    d = ImageDraw.Draw(im)
    for y in range(size[1]):
        t = y / size[1]
        d.line([(0, y), (size[0], y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue()


PALETTE = [("#ff9fc4", "#b78cff"), ("#ffd36e", "#ff8fab"), ("#7fdcea", "#7be0ad"), ("#f6a35c", "#c2542d"),
           ("#c3b1ff", "#7fdcea"), ("#ffb3c6", "#ffe08a"), ("#9be7c4", "#4f8a6b"), ("#f2c46d", "#7a1f3d")]

# status, days ago, plan, occasion, names, theme, colours, font, music, features, page, extras
DEMO = [
    dict(ref="new", days=0, tier="spark", occasion="birthday", names=("Priya", "Arjun"), contact="Priya Nair", email="priya.nair@example.com",
         wa="+91 90000 11111", theme="pastel", colors=("#ef6f8e", "#d9893b"), font="romantic", music="none", features=["countdown", "timeline"],
         photos=4, videos=0, page=None, status="new", when=timedelta(days=30),
         brief={"letter": "Happy birthday, Arjun!\nThank you for being my best friend and my favourite person.",
                "timeline": [{"date": "2021", "title": "College canteen", "text": "You stole my samosa."}],
                "notes": "He loves cricket. Keep it light and funny."}),
    dict(ref="paid", days=2, tier="forever", occasion="anniversary", names=("Meera", "Kabir"), contact="Meera Shah", email="meera.shah@example.com",
         wa="+91 90000 22222", theme="royal", colors=("#7a1f3d", "#d4a64a"), font="elegant", music="bollywood_classic",
         features=["envelope", "balloons", "coupons", "countdown", "pdf_card"], photos=8, videos=1, page=None, status="paid", when=timedelta(days=12),
         password="chai",
         brief={"letter": "Five years, and I'd still pick you first.\nThank you for every ordinary Sunday that felt like a celebration.",
                "timeline": [{"date": "Jan 2020", "title": "First date", "text": "Filter coffee and a long walk."},
                             {"date": "Mar 2022", "title": "Moved in together", "text": "Boxes, laughter and one broken lamp."},
                             {"date": "Dec 2024", "title": "Goa", "text": "Our first holiday just the two of us."}],
                "reasons": ["Your laugh", "How you remember my coffee order", "Your terrible dance moves", "The way you hold my hand"],
                "coupons": ["A free movie night, my choice", "Breakfast in bed", "One day, no phones"],
                "shayari": "तेरे साथ हर लम्हा खास है\nतू है तो सब कुछ पास है", "shayari_language": "hindi", "tone": "romantic",
                "notes": "Please use the maroon and gold we saw on their wedding card."}),
    dict(ref="draft", days=4, tier="studio", occasion="wedding", names=("Anaya", "Vihaan"), contact="Rhea Kapoor", email="rhea.k@example.com",
         wa="+91 90000 33333", theme="garden", colors=("#4f8a6b", "#e58aa5"), font="romantic", music="soft_instrumental",
         features=["envelope", "balloons", "timeline", "pdf_card"], photos=10, videos=2, page="draft", status="in_progress", when=timedelta(days=9),
         brief={"how_met": "Through a mutual friend at a rooftop dinner in Pune. Vihaan spilled soup on Anaya and she laughed instead of getting angry.",
                "memories": "Their first road trip to Lonavala, when the car broke down and they ended up eating bhutta in the rain.",
                "qualities": "Anaya is endlessly kind. Vihaan makes everyone feel at home.",
                "inside_jokes": "'Soup-er' everything. Nicknames: Annu and Vee.", "nicknames": "Annu and Vee",
                "relationship": "Together 4 years, engaged last Diwali", "shayari_language": "hinglish", "tone": "playful",
                "notes": "This is a wedding gift from the bride's sister (that's me). Please make it magical."}),
    dict(ref="review", days=6, tier="forever", occasion="proposal", names=("Sana", "Imran"), contact="Imran Qureshi", email="imran.q@example.com",
         wa="+91 90000 44444", theme="midnight", colors=("#f2c46d", "#ff9fc4"), font="elegant", music="custom", music_note="Tum Hi Ho - Arijit Singh",
         features=["envelope", "balloons", "countdown"], photos=6, videos=1, page="published", status="review", when=timedelta(days=-20),
         password="sitara",
         brief={"letter": "Sana, you are the best thing that ever happened to me.\nThere is one question I have been waiting to ask.",
                "timeline": [{"date": "2022", "title": "Met at a book fair", "text": "Both reaching for the same copy."}],
                "reasons": ["You listen like it matters", "You make ordinary days feel special", "Your handwriting"],
                "shayari": "तुम्हें देखा तो ये जाना सनम\nप्यार होता है दीवाना सनम", "shayari_language": "hindi", "tone": "romantic",
                "notes": "I'm proposing on the 24th. It must be ready before that."}),
    dict(ref="done", days=9, tier="spark", occasion="valentine", names=("Isha", "Rohan"), contact="Isha Mehta", email="isha.m@example.com",
         wa="", theme="retro", colors=("#c2542d", "#e8b04a"), font="modern", music="none", features=["countdown", "timeline"],
         photos=5, videos=0, page="published", status="delivered", when=timedelta(days=290),
         brief={"letter": "Happy Valentine's Day.\nYou make the ordinary feel like a film.",
                "timeline": [{"date": "2023", "title": "Our first film together", "text": "You cried at the funny parts."}]}),
    dict(ref="cancelled", days=11, tier="forever", occasion="birthday", names=("Tara", "Dev"), contact="Tara Singh", email="tara.s@example.com",
         wa="+91 90000 55555", theme="ivory", colors=("#2b2a3d", "#b08a5a"), font="modern", music="acoustic", features=["envelope"],
         photos=2, videos=0, page=None, status="cancelled", when=timedelta(days=15),
         notes="Customer changed their mind, refund sent.",
         brief={"letter": "Happy birthday, Dev.\nYou deserve the world."}),
]


class Command(BaseCommand):
    help = "Create fictional demo orders for the /studio dashboard (or remove them with --clear)."

    def add_arguments(self, parser):
        parser.add_argument("--clear", action="store_true", help="remove demo orders and their pages")

    def handle(self, *args, **opts):
        demo = Order.objects.filter(internal_notes__contains=TAG)
        for o in demo.select_related("page"):
            if o.page:
                o.page.delete()
        n = demo.delete()[0]
        if opts["clear"]:
            self.stdout.write(f"Removed demo data ({n} rows).")
            return

        today = date.today()
        for i, d in enumerate(DEMO):
            order = Order.objects.create(
                tier=d["tier"], status=d["status"], contact_name=d["contact"], email=d["email"], whatsapp=d["wa"],
                occasion=d["occasion"], partner_one=d["names"][0], partner_two=d["names"][1],
                event_date=today - d["when"], deliver_by=today + timedelta(days=3 + i * 4),
                theme=d["theme"], primary_color=d["colors"][0], accent_color=d["colors"][1], font_style=d["font"],
                music=d["music"], music_note=d.get("music_note", ""), features=d["features"], brief=d["brief"],
                page_password=d.get("password", ""),
                internal_notes=f"{TAG}\n{d['notes']}" if d.get("notes") else TAG)
            received = timezone.now() - timedelta(days=d["days"], hours=i * 3)
            for k in range(d["photos"]):
                c1, c2 = PALETTE[(i + k) % len(PALETTE)]
                p = OrderPhoto(order=order, caption=["Our first trip", "Chai & you", "Golden hour", "Home", "Forever", "Sunday mornings"][k % 6], order_index=k)
                p.image.save("demo.jpg", ContentFile(gradient(c1, c2)), save=False)
                p.save()
            for k in range(d["videos"]):
                v = OrderVideo(order=order, caption="A short clip", order_index=k)
                v.file.save("demo.mp4", ContentFile(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 512), save=False)
                v.save()
            if d["page"]:
                page = create_page_from_order(order)
                Order.objects.filter(pk=order.pk).update(status=d["status"])   # keep the status we chose
                if d["page"] == "published":
                    Page.objects.filter(pk=page.pk).update(is_published=True, is_paid=True)
            Order.objects.filter(pk=order.pk).update(created_at=received)   # last, so later saves can't reset it
            self.stdout.write(f"  {order.reference}  {d['names'][0]} & {d['names'][1]}  ({d['tier']}, {d['status']})")
        self.stdout.write(self.style.SUCCESS(f"Created {len(DEMO)} demo orders. Remove them with: python manage.py seed_demo --clear"))
