import secrets
import uuid

from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils.text import slugify


ALLOWED_IMAGE_EXTS = {"jpg", "png", "webp"}
ALLOWED_VIDEO_EXTS = {"mp4", "mov", "webm"}
ALLOWED_AUDIO_EXTS = {"mp3", "m4a", "ogg", "wav"}


def page_music_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "mp3"
    return f"pages/{instance.slug}/music-{uuid.uuid4().hex}.{ext if ext in ALLOWED_AUDIO_EXTS else 'mp3'}"


def photo_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "jpg"
    if ext not in ALLOWED_IMAGE_EXTS:   # never trust a client-supplied extension
        ext = "jpg"
    return f"pages/{instance.page.slug}/{uuid.uuid4().hex}.{ext}"


class Page(models.Model):
    class Occasion(models.TextChoices):
        ANNIVERSARY = "anniversary", "Anniversary"
        BIRTHDAY = "birthday", "Birthday"
        PROPOSAL = "proposal", "Proposal"
        WEDDING = "wedding", "Wedding"
        VALENTINE = "valentine", "Valentine's Day"

    class Tier(models.TextChoices):
        SPARK = "spark", "Spark"
        FOREVER = "forever", "Forever"
        STUDIO = "studio", "Studio"

    slug = models.SlugField(max_length=80, unique=True, editable=False)
    partner_one = models.CharField(max_length=60)
    partner_two = models.CharField(max_length=60)
    occasion = models.CharField(max_length=20, choices=Occasion.choices, default=Occasion.ANNIVERSARY)
    event_date = models.DateField()
    tier = models.CharField(max_length=10, choices=Tier.choices, default=Tier.SPARK)
    # Everything the template renders: timeline, shayari, phrases, reasons, coupons, letter ...
    config = models.JSONField(default=dict, blank=True)
    # Optional password protecting the public page (stored hashed).
    password_hash = models.CharField(max_length=128, blank=True)
    # Secret that lets the creator edit without an account (shown once at creation).
    edit_token = models.CharField(max_length=64, editable=False, unique=True)
    # The customer's own song (an uploaded, licensed file). The built-in moods are generated in the browser instead.
    music_file = models.FileField(upload_to=page_music_path, blank=True)
    # Lets the customer open an unpublished page to approve it. Created and revoked by staff.
    preview_token = models.CharField(max_length=40, blank=True, editable=False)
    is_paid = models.BooleanField(default=False)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.partner_one} & {self.partner_two} ({self.slug})"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(f"{self.partner_one}-{self.partner_two}")[:60] or "love"
            # Random suffix keeps links unguessable and avoids collisions.
            self.slug = f"{base}-{secrets.token_hex(3)}"
        if not self.edit_token:
            self.edit_token = secrets.token_urlsafe(32)
        super().save(*args, **kwargs)

    def set_password(self, raw):
        self.password_hash = make_password(raw) if raw else ""

    def check_page_password(self, raw):
        return (not self.password_hash) or check_password(raw or "", self.password_hash)


class Photo(models.Model):
    class Group(models.TextChoices):
        BEFORE = "before", "Before"
        EVENT = "event", "Main event"
        AFTER = "after", "After"

    page = models.ForeignKey(Page, related_name="photos", on_delete=models.CASCADE)
    image = models.ImageField(upload_to=photo_path)
    caption = models.CharField(max_length=120, blank=True)
    group = models.CharField(max_length=10, choices=Group.choices, default=Group.EVENT)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]


@receiver(post_delete, sender=Photo)
def delete_photo_file(sender, instance, **kwargs):
    """Remove the file from storage too (also runs for photos cascaded from a deleted Page)."""
    if instance.image:
        instance.image.delete(save=False)


def order_photo_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "jpg"
    if ext not in ALLOWED_IMAGE_EXTS:
        ext = "jpg"
    return f"orders/{instance.order.reference}/{uuid.uuid4().hex}.{ext}"


def _new_reference():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # no look-alike characters
    return "BT-" + "".join(secrets.choice(alphabet) for _ in range(6))


class Order(models.Model):
    """A customer's brief. The ByTumTak team turns it into a Page by hand (see the admin action)."""

    class Status(models.TextChoices):
        NEW = "new", "New (awaiting payment)"
        PAID = "paid", "Paid"
        IN_PROGRESS = "in_progress", "In progress"
        REVIEW = "review", "Sent for review"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    reference = models.CharField(max_length=12, unique=True, editable=False)
    access_token = models.CharField(max_length=64, editable=False)   # lets the customer upload photos
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW)
    tier = models.CharField(max_length=10, choices=Page.Tier.choices)

    contact_name = models.CharField(max_length=80)
    email = models.EmailField()
    whatsapp = models.CharField(max_length=20, blank=True)

    occasion = models.CharField(max_length=20, choices=Page.Occasion.choices)
    partner_one = models.CharField(max_length=60)
    partner_two = models.CharField(max_length=60)
    event_date = models.DateField()
    deliver_by = models.DateField(null=True, blank=True)

    theme = models.CharField(max_length=20)
    primary_color = models.CharField(max_length=7)
    accent_color = models.CharField(max_length=7)
    font_style = models.CharField(max_length=20)
    music = models.CharField(max_length=30, default="none")
    music_note = models.CharField(max_length=200, blank=True)
    features = models.JSONField(default=list, blank=True)
    # Free-form content: letter, timeline, reasons, shayari, coupons, story answers, notes ...
    brief = models.JSONField(default=dict, blank=True)
    page_password = models.CharField(max_length=64, blank=True)

    page = models.OneToOneField(Page, null=True, blank=True, on_delete=models.SET_NULL, related_name="order")
    internal_notes = models.TextField(blank=True, help_text="Private. Never shown to the customer.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference} · {self.partner_one} & {self.partner_two} ({self.tier})"

    def save(self, *args, **kwargs):
        if not self.reference:
            ref = _new_reference()
            while Order.objects.filter(reference=ref).exists():
                ref = _new_reference()
            self.reference = ref
        if not self.access_token:
            self.access_token = secrets.token_urlsafe(24)
        super().save(*args, **kwargs)


class OrderPhoto(models.Model):
    order = models.ForeignKey(Order, related_name="photos", on_delete=models.CASCADE)
    image = models.ImageField(upload_to=order_photo_path)
    caption = models.CharField(max_length=120, blank=True)
    order_index = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order_index", "id"]


@receiver(post_delete, sender=OrderPhoto)
def delete_order_photo_file(sender, instance, **kwargs):
    if instance.image:
        instance.image.delete(save=False)


def order_video_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "mp4"
    return f"orders/{instance.order.reference}/video-{uuid.uuid4().hex}.{ext if ext in ALLOWED_VIDEO_EXTS else 'mp4'}"


def page_video_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "mp4"
    return f"pages/{instance.page.slug}/video-{uuid.uuid4().hex}.{ext if ext in ALLOWED_VIDEO_EXTS else 'mp4'}"


class OrderVideo(models.Model):
    order = models.ForeignKey(Order, related_name="videos", on_delete=models.CASCADE)
    file = models.FileField(upload_to=order_video_path)
    caption = models.CharField(max_length=120, blank=True)
    order_index = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order_index", "id"]


class PageVideo(models.Model):
    page = models.ForeignKey(Page, related_name="videos", on_delete=models.CASCADE)
    file = models.FileField(upload_to=page_video_path)
    caption = models.CharField(max_length=120, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]


@receiver(post_delete, sender=OrderVideo)
@receiver(post_delete, sender=PageVideo)
def delete_video_file(sender, instance, **kwargs):
    if instance.file:
        instance.file.delete(save=False)


@receiver(post_delete, sender=Page)
def delete_page_music(sender, instance, **kwargs):
    if instance.music_file:
        instance.music_file.delete(save=False)
