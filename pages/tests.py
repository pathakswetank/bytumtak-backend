import io
import os

from django.core.cache import cache

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase

from .models import Order, Page


def make_image(name="a.jpg"):
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), "pink").save(buf, "JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT="/tmp/bytumtak-test-media")
class PageApiTests(APITestCase):
    def setUp(self):
        cache.clear()

    def create(self, **extra):
        data = {"partner_one": "Swetank", "partner_two": "Drishti", "event_date": "2025-11-30",
                "tier": "spark", "config": {"letter": ["hi"]}, **extra}
        r = self.client.post("/api/pages/", data, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def test_health_and_tiers(self):
        self.assertEqual(self.client.get("/api/health/").json()["status"], "ok")
        ids = [t["id"] for t in self.client.get("/api/tiers/").json()]
        self.assertEqual(ids, ["spark", "forever", "studio"])

    def test_create_returns_token_and_unguessable_slug(self):
        c = self.create()
        self.assertTrue(c["slug"].startswith("swetank-drishti-"))
        self.assertGreater(len(c["edit_token"]), 30)

    def test_unpublished_hidden_from_public_but_visible_to_owner(self):
        c = self.create()
        self.assertEqual(self.client.get(f"/api/pages/{c['slug']}/").status_code, 404)
        r = self.client.get(f"/api/pages/{c['slug']}/", HTTP_X_EDIT_TOKEN=c["edit_token"])
        self.assertEqual(r.status_code, 200)

    def test_public_response_never_leaks_secrets(self):
        c = self.create(password="buggu")
        Page.objects.filter(slug=c["slug"]).update(is_published=True)
        r = self.client.get(f"/api/pages/{c['slug']}/", HTTP_X_PAGE_PASSWORD="buggu")
        body = r.content.decode()
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("edit_token", body)
        self.assertNotIn("password_hash", body)
        self.assertEqual(r["X-Robots-Tag"], "noindex, nofollow")

    def test_password_required(self):
        c = self.create(password="buggu")
        Page.objects.filter(slug=c["slug"]).update(is_published=True)
        self.assertEqual(self.client.get(f"/api/pages/{c['slug']}/").status_code, 401)
        self.assertEqual(self.client.get(f"/api/pages/{c['slug']}/", HTTP_X_PAGE_PASSWORD="nope").status_code, 401)
        self.assertEqual(self.client.get(f"/api/pages/{c['slug']}/", HTTP_X_PAGE_PASSWORD="buggu").status_code, 200)

    def test_edit_requires_token(self):
        c = self.create()
        url = f"/api/pages/{c['slug']}/"
        self.assertEqual(self.client.patch(url, {"partner_one": "X"}, format="json").status_code, 403)
        r = self.client.patch(url, {"partner_one": "Sam"}, format="json", HTTP_X_EDIT_TOKEN=c["edit_token"])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Page.objects.get(slug=c["slug"]).partner_one, "Sam")

    def test_photo_upload_needs_token_and_respects_tier_limit(self):
        c = self.create()  # spark: max 10 photos
        url = f"/api/pages/{c['slug']}/photos/"
        self.assertEqual(self.client.post(url, {"image": make_image()}, format="multipart").status_code, 403)
        for i in range(10):
            r = self.client.post(url, {"image": make_image(f"{i}.jpg")}, format="multipart", HTTP_X_EDIT_TOKEN=c["edit_token"])
            self.assertEqual(r.status_code, 201, r.content)
        r = self.client.post(url, {"image": make_image("11.jpg")}, format="multipart", HTTP_X_EDIT_TOKEN=c["edit_token"])
        self.assertEqual(r.status_code, 400)

    def test_delete_page(self):
        c = self.create()
        url = f"/api/pages/{c['slug']}/"
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.assertEqual(self.client.delete(url, HTTP_X_EDIT_TOKEN=c["edit_token"]).status_code, 204)
        self.assertFalse(Page.objects.filter(slug=c["slug"]).exists())

    def test_owner_cannot_change_tier(self):
        c = self.create()
        url = f"/api/pages/{c['slug']}/"
        r = self.client.patch(url, {"tier": "studio"}, format="json", HTTP_X_EDIT_TOKEN=c["edit_token"])
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Page.objects.get(slug=c["slug"]).tier, "spark")

    def test_upload_rejects_non_images_and_bad_group(self):
        c = self.create()
        url = f"/api/pages/{c['slug']}/photos/"
        h = {"HTTP_X_EDIT_TOKEN": c["edit_token"]}
        evil = SimpleUploadedFile("x.html", b"<script>alert(1)</script>", content_type="text/html")
        self.assertEqual(self.client.post(url, {"image": evil}, format="multipart", **h).status_code, 400)
        r = self.client.post(url, {"image": make_image(), "group": "nope"}, format="multipart", **h)
        self.assertEqual(r.status_code, 400)

    def test_upload_ignores_client_extension(self):
        c = self.create()
        r = self.client.post(f"/api/pages/{c['slug']}/photos/", {"image": make_image("x.html")},
                             format="multipart", HTTP_X_EDIT_TOKEN=c["edit_token"])
        self.assertEqual(r.status_code, 201, r.content)
        self.assertTrue(r.json()["image"].endswith(".jpg"))

    def test_deleting_page_removes_photo_files(self):
        c = self.create()
        h = {"HTTP_X_EDIT_TOKEN": c["edit_token"]}
        self.client.post(f"/api/pages/{c['slug']}/photos/", {"image": make_image()}, format="multipart", **h)
        from .models import Photo
        path = Photo.objects.get().image.path
        self.assertTrue(os.path.exists(path))
        self.client.delete(f"/api/pages/{c['slug']}/", **h)
        self.assertFalse(os.path.exists(path))

    def test_password_guessing_is_throttled(self):
        c = self.create(password="buggu")
        Page.objects.filter(slug=c["slug"]).update(is_published=True)
        codes = [self.client.get(f"/api/pages/{c['slug']}/", HTTP_X_PAGE_PASSWORD=f"g{i}").status_code
                 for i in range(12)]
        self.assertEqual(codes[-1], 429)


@override_settings(MEDIA_ROOT="/tmp/bytumtak-test-media")
class OrderApiTests(APITestCase):
    def setUp(self):
        cache.clear()

    def payload(self, **extra):
        base = {"tier": "forever", "contact_name": "Asha", "email": "asha@example.com", "whatsapp": "+91 98765 43210",
                "occasion": "anniversary", "partner_one": "Asha", "partner_two": "Ravi", "event_date": "2025-11-30",
                "theme": "royal", "primary_color": "#7a1f3d", "accent_color": "#d4a64a", "font_style": "elegant",
                "music": "acoustic", "features": ["envelope", "balloons"],
                "brief": {"letter": "Line one\nLine two", "reasons": ["Your laugh", "", "Your chai"],
                          "timeline": [{"date": "2019", "title": "Met", "text": "At a cafe"}], "evil": "dropped"}}
        base.update(extra)
        return base

    def place(self, **extra):
        r = self.client.post("/api/orders/", self.payload(**extra), format="json")
        return r

    def test_options_endpoint(self):
        r = self.client.get("/api/options/").json()
        self.assertIn("royal", [t["id"] for t in r["themes"]])
        self.assertEqual(r["plan_sections"]["studio"], ["story"])

    def test_order_created_and_brief_cleaned(self):
        r = self.place()
        self.assertEqual(r.status_code, 201, r.content)
        o = Order.objects.get(reference=r.json()["reference"])
        self.assertTrue(o.reference.startswith("BT-"))
        self.assertEqual(o.brief["reasons"], ["Your laugh", "Your chai"])
        self.assertNotIn("evil", o.brief)
        self.assertEqual(o.status, "new")

    def test_validation(self):
        self.assertEqual(self.place(theme="nope").status_code, 400)
        self.assertEqual(self.place(primary_color="red").status_code, 400)
        self.assertEqual(self.place(brief={}).status_code, 400)                       # letter required
        self.assertEqual(self.place(tier="spark", features=["envelope"]).status_code, 400)  # not in Spark
        self.assertEqual(self.place(tier="spark", music="acoustic").status_code, 400)
        self.assertEqual(self.place(music="custom").status_code, 400)                  # needs a song
        self.assertEqual(self.place(tier="studio", features=[], brief={"letter": "x"}).status_code, 400)
        ok = self.place(tier="studio", features=[], brief={"how_met": "College canteen"})
        self.assertEqual(ok.status_code, 201, ok.content)

    def test_photo_upload_needs_token_and_respects_limit(self):
        r = self.place(tier="spark", features=["countdown"], music="none", brief={"letter": "hi"}).json()
        url = f"/api/orders/{r['reference']}/photos/"
        self.assertEqual(self.client.post(url, {"image": make_image()}, format="multipart").status_code, 403)
        h = {"HTTP_X_ORDER_TOKEN": r["access_token"]}
        bad = SimpleUploadedFile("x.html", b"<script>1</script>", content_type="text/html")
        self.assertEqual(self.client.post(url, {"image": bad}, format="multipart", **h).status_code, 400)
        for i in range(10):
            self.assertEqual(self.client.post(url, {"image": make_image(f"{i}.jpg")}, format="multipart", **h).status_code, 201)
        self.assertEqual(self.client.post(url, {"image": make_image("z.jpg")}, format="multipart", **h).status_code, 400)

    def test_admin_action_creates_unpublished_page_with_photos(self):
        from django.contrib.auth import get_user_model
        from .models import Photo
        r = self.place(page_password="chai").json()
        h = {"HTTP_X_ORDER_TOKEN": r["access_token"]}
        self.client.post(f"/api/orders/{r['reference']}/photos/", {"image": make_image()}, format="multipart", **h)
        admin_user = get_user_model().objects.create_superuser("boss", "b@example.com", "pw12345!")
        self.client.force_login(admin_user)
        order = Order.objects.get(reference=r["reference"])
        resp = self.client.post("/admin/pages/order/", {"action": "create_page_from_order", "_selected_action": [order.pk]}, follow=True)
        self.assertEqual(resp.status_code, 200)
        order.refresh_from_db()
        self.assertIsNotNone(order.page)
        self.assertFalse(order.page.is_published)
        self.assertEqual(order.page.config["letter"], ["Line one", "Line two"])
        self.assertEqual(order.page.config["colors"]["primary"], "#7a1f3d")
        self.assertTrue(order.page.check_page_password("chai"))
        self.assertEqual(Photo.objects.filter(page=order.page).count(), 1)
        self.assertNotEqual(Photo.objects.get().image.name, order.photos.get().image.name)

    def test_video_upload_rules(self):
        spark = self.place(tier="spark", features=["countdown"], music="none", brief={"letter": "hi"}).json()
        forever = self.place().json()
        mp4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64

        def up(order, data=mp4, name="c.mp4", token=None):
            f = SimpleUploadedFile(name, data, content_type="video/mp4")
            return self.client.post(f"/api/orders/{order['reference']}/videos/", {"video": f}, format="multipart",
                                    HTTP_X_ORDER_TOKEN=token or order["access_token"])
        self.assertEqual(up(spark).status_code, 400)                       # Spark has no videos
        self.assertEqual(up(forever, token="wrong").status_code, 403)
        self.assertEqual(up(forever, data=b"<script>alert(1)</script>", name="x.mp4").status_code, 400)
        self.assertEqual(up(forever).status_code, 201)
        self.assertEqual(up(forever).status_code, 201)
        self.assertEqual(up(forever).status_code, 400)                     # Forever allows 2


@override_settings(MEDIA_ROOT="/tmp/bytumtak-test-media")
class StaffApiTests(APITestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        cache.clear()
        U = get_user_model()
        U.objects.create_user("staffer", password="pw-staff-1", is_staff=True)
        U.objects.create_user("customer", password="pw-cust-1")
        r = OrderApiTests.payload(self)
        self.order = self.client.post("/api/orders/", r, format="json").json()

    def login(self, user="staffer", pw="pw-staff-1"):
        r = self.client.post("/api/staff/login/", {"username": user, "password": pw}, format="json")
        return r

    def auth(self):
        return {"HTTP_AUTHORIZATION": "Token " + self.login().json()["token"]}

    def test_login_rules(self):
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.login(pw="wrong").status_code, 401)
        self.assertEqual(self.login("customer", "pw-cust-1").status_code, 401)   # not staff

    def test_endpoints_need_staff_token(self):
        for url in ("/api/staff/orders/", f"/api/staff/orders/{self.order['reference']}/", "/api/staff/me/"):
            self.assertEqual(self.client.get(url).status_code, 401, url)
        self.assertEqual(self.client.get("/api/staff/orders/", HTTP_AUTHORIZATION="Token nope").status_code, 401)

    def test_list_detail_and_update(self):
        h = self.auth()
        lst = self.client.get("/api/staff/orders/", **h).json()
        self.assertEqual(lst["orders"][0]["reference"], self.order["reference"])
        self.assertEqual(lst["counts"]["new"], 1)
        self.assertEqual(len(self.client.get("/api/staff/orders/?q=ravi", **h).json()["orders"]), 1)
        self.assertEqual(len(self.client.get("/api/staff/orders/?status=paid", **h).json()["orders"]), 0)
        url = f"/api/staff/orders/{self.order['reference']}/"
        d = self.client.get(url, **h).json()
        self.assertNotIn("access_token", d)
        self.assertEqual(d["brief"]["letter"], "Line one\nLine two")
        r = self.client.patch(url, {"status": "paid", "internal_notes": "UPI received"}, format="json", **h)
        self.assertEqual((r.json()["status"], r.json()["internal_notes"]), ("paid", "UPI received"))
        self.assertEqual(self.client.patch(url, {"status": "bogus"}, format="json", **h).status_code, 400)

    def test_create_page_publish_and_preview(self):
        h = self.auth()
        ref = self.order["reference"]
        r = self.client.post(f"/api/staff/orders/{ref}/create-page/", **h)
        self.assertEqual(r.status_code, 201, r.content)
        slug = r.json()["page"]["slug"]
        self.assertEqual(self.client.post(f"/api/staff/orders/{ref}/create-page/", **h).status_code, 409)
        # public cannot see it yet, staff can preview
        self.assertEqual(self.client.get(f"/api/pages/{slug}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/pages/{slug}/", **h).status_code, 200)
        self.client.patch(f"/api/staff/pages/{slug}/publish/", {"is_published": True}, format="json", **h)
        self.assertEqual(self.client.get(f"/api/pages/{slug}/").status_code, 200)
        self.client.patch(f"/api/staff/pages/{slug}/publish/", {"is_published": False}, format="json", **h)
        self.assertEqual(self.client.get(f"/api/pages/{slug}/").status_code, 404)

    def test_logout_invalidates_token(self):
        h = self.auth()
        self.assertEqual(self.client.post("/api/staff/logout/", **h).status_code, 204)
        self.assertEqual(self.client.get("/api/staff/me/", **h).status_code, 401)


@override_settings(MEDIA_ROOT="/tmp/bytumtak-test-media")
class PageEditorApiTests(APITestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        cache.clear()
        get_user_model().objects.create_user("staffer", password="pw-staff-1", is_staff=True)
        tok = self.client.post("/api/staff/login/", {"username": "staffer", "password": "pw-staff-1"}, format="json").json()["token"]
        self.h = {"HTTP_AUTHORIZATION": "Token " + tok}
        order = self.client.post("/api/orders/", OrderApiTests.payload(self), format="json").json()
        self.slug = self.client.post(f"/api/staff/orders/{order['reference']}/create-page/", **self.h).json()["page"]["slug"]
        self.url = f"/api/staff/pages/{self.slug}/"

    def test_requires_staff(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.client.patch(self.url, {}, format="json").status_code, 401)

    def test_load_and_save(self):
        d = self.client.get(self.url, **self.h).json()
        self.assertEqual(d["config"]["theme"], "royal")
        self.assertTrue(d["order_reference"].startswith("BT-"))
        cfg = dict(d["config"], letter=["New line", "  ", "Another"], theme="garden",
                   reasons=["One", "", "Two"], evil="dropped", features=["envelope", "envelope", "coupons"])
        r = self.client.patch(self.url, {"partner_one": "Aashi", "event_date": "2024-01-05", "config": cfg}, format="json", **self.h)
        self.assertEqual(r.status_code, 200, r.content)
        out = r.json()
        self.assertEqual(out["partner_one"], "Aashi")
        self.assertEqual(out["config"]["letter"], ["New line", "Another"])
        self.assertEqual(out["config"]["reasons"], ["One", "Two"])
        self.assertEqual(out["config"]["features"], ["envelope", "coupons"])
        self.assertNotIn("evil", out["config"])
        self.assertEqual(out["config"]["theme"], "garden")

    def test_validation(self):
        bad = lambda cfg: self.client.patch(self.url, {"config": cfg}, format="json", **self.h).status_code
        self.assertEqual(bad({"theme": "nope"}), 400)
        self.assertEqual(bad({"colors": {"primary": "red", "accent": "#ffffff"}}), 400)
        self.assertEqual(bad({"features": ["lasers"]}), 400)
        self.assertEqual(bad({"music": {"choice": "nope"}}), 400)
        self.assertEqual(self.client.patch(self.url, {"occasion": "nope"}, format="json", **self.h).status_code, 400)
        self.assertEqual(bad({"letter": ["x"]}), 200)

    def test_partial_config_keeps_other_keys(self):
        self.client.patch(self.url, {"config": {"letter": ["only this"]}}, format="json", **self.h)
        cfg = self.client.get(self.url, **self.h).json()["config"]
        self.assertEqual(cfg["letter"], ["only this"])
        self.assertEqual(cfg["theme"], "royal")       # untouched

    def test_password_set_and_clear(self):
        self.client.patch(self.url, {"password": "newword", "is_published": True}, format="json", **self.h)
        self.assertEqual(self.client.get(f"/api/pages/{self.slug}/").status_code, 401)
        self.assertEqual(self.client.get(f"/api/pages/{self.slug}/", HTTP_X_PAGE_PASSWORD="newword").status_code, 200)
        self.client.patch(self.url, {"password": ""}, format="json", **self.h)
        self.assertEqual(self.client.get(f"/api/pages/{self.slug}/").status_code, 200)

    def test_media_upload_caption_reorder_delete(self):
        up = lambda kind, f: self.client.post(f"{self.url}media/{kind}/", {"file": f}, format="multipart", **self.h)
        a = up("photos", make_image("a.jpg")).json()
        b = up("photos", make_image("b.jpg")).json()
        self.assertEqual(up("photos", SimpleUploadedFile("x.html", b"<b>", content_type="text/html")).status_code, 400)
        self.assertEqual(up("videos", SimpleUploadedFile("c.mp4", b"\x00\x00\x00\x18ftypmp42" + b"\0" * 32, content_type="video/mp4")).status_code, 201)
        self.assertEqual(up("videos", SimpleUploadedFile("c.mp4", b"not a video at all", content_type="video/mp4")).status_code, 400)
        self.assertEqual(self.client.patch(f"/api/staff/media/photos/{a['id']}/", {"caption": "Hello"}, format="json", **self.h).json()["caption"], "Hello")
        # reorder: b first
        existing = [p["id"] for p in self.client.get(self.url, **self.h).json()["photos"]]
        new_order = [b["id"]] + [i for i in existing if i != b["id"]]
        self.assertEqual(self.client.post(f"{self.url}media/photos/order/", {"ids": new_order}, format="json", **self.h).status_code, 200)
        self.assertEqual([p["id"] for p in self.client.get(self.url, **self.h).json()["photos"]], new_order)
        self.assertEqual(self.client.post(f"{self.url}media/photos/order/", {"ids": [b["id"]]}, format="json", **self.h).status_code, 400)
        self.assertEqual(self.client.delete(f"/api/staff/media/photos/{a['id']}/", **self.h).status_code, 204)
        self.assertEqual(self.client.get(f"/api/staff/media/lasers/1/", **self.h).status_code, 405)

    def test_review_link(self):
        public = lambda **h: self.client.get(f"/api/pages/{self.slug}/", **h).status_code
        self.assertEqual(public(), 404)
        tok = self.client.post(f"{self.url}preview-link/", **self.h).json()["preview_token"]
        self.assertGreater(len(tok), 15)
        self.assertEqual(public(HTTP_X_PREVIEW_TOKEN=tok), 200)
        self.assertEqual(public(HTTP_X_PREVIEW_TOKEN="wrong"), 404)
        self.client.post(f"{self.url}preview-link/", {"revoke": True}, format="json", **self.h)
        self.assertEqual(public(HTTP_X_PREVIEW_TOKEN=tok), 404)

    def test_music_upload_validation_and_public_url(self):
        url = f"{self.url}music/"
        mp3 = SimpleUploadedFile("s.mp3", b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\0" * 64, content_type="audio/mpeg")
        bad = SimpleUploadedFile("s.mp3", b"<script>alert(1)</script>", content_type="audio/mpeg")
        self.assertEqual(self.client.post(url, {"file": mp3}, format="multipart").status_code, 401)       # staff only
        self.assertEqual(self.client.post(url, {"file": bad}, format="multipart", **self.h).status_code, 400)
        self.assertEqual(self.client.post(url, {}, format="multipart", **self.h).status_code, 400)
        mp3.seek(0)
        r = self.client.post(url, {"file": mp3}, format="multipart", **self.h)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()["music_url"].endswith(".mp3"))
        self.client.patch(self.url, {"is_published": True}, format="json", **self.h)
        public = self.client.get(f"/api/pages/{self.slug}/").json()
        self.assertTrue(public["music_url"].endswith(".mp3"))
        r = self.client.delete(url, **self.h)
        self.assertEqual(r.json()["music_url"], "")
        self.assertEqual(self.client.get(f"/api/pages/{self.slug}/").json()["music_url"], "")
