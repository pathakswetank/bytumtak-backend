import json

from django.contrib import admin, messages
from django.utils.html import format_html

from .services import create_page_from_order
from .models import Order, OrderPhoto, OrderVideo, Page, PageVideo, Photo


class PhotoInline(admin.TabularInline):
    model = Photo
    extra = 0


class PageVideoInline(admin.TabularInline):
    model = PageVideo
    extra = 0


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ("slug", "occasion", "tier", "is_paid", "is_published", "created_at")
    list_filter = ("occasion", "tier", "is_paid", "is_published")
    search_fields = ("slug", "partner_one", "partner_two")
    readonly_fields = ("slug", "created_at", "updated_at")
    exclude = ("edit_token", "password_hash")   # never shown, even to staff
    inlines = [PhotoInline, PageVideoInline]


class OrderPhotoInline(admin.TabularInline):
    model = OrderPhoto
    extra = 0
    readonly_fields = ("preview",)
    fields = ("preview", "image", "caption", "order_index")

    def preview(self, obj):
        return format_html('<img src="{}" style="height:90px;border-radius:6px">', obj.image.url) if obj.pk else ""


class OrderVideoInline(admin.TabularInline):
    model = OrderVideo
    extra = 0
    readonly_fields = ("link",)
    fields = ("link", "file", "caption", "order_index")

    def link(self, obj):
        return format_html('<a href="{}" target="_blank">Play</a>', obj.file.url) if obj.pk else ""


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("reference", "couple", "tier", "occasion", "status", "event_date", "deliver_by", "photo_count", "video_count", "page", "created_at")
    list_filter = ("status", "tier", "occasion", "theme")
    search_fields = ("reference", "partner_one", "partner_two", "email", "whatsapp", "contact_name")
    readonly_fields = ("reference", "created_at", "updated_at", "brief_pretty", "page")
    exclude = ("access_token", "brief")
    inlines = [OrderPhotoInline, OrderVideoInline]
    actions = ["create_page_from_order", "mark_paid", "mark_in_progress", "mark_delivered"]
    fieldsets = (
        ("Order", {"fields": ("reference", "status", "tier", "page", "internal_notes", "created_at", "updated_at")}),
        ("Customer", {"fields": ("contact_name", "email", "whatsapp", "deliver_by")}),
        ("The couple", {"fields": ("occasion", "partner_one", "partner_two", "event_date")}),
        ("Look and feel", {"fields": ("theme", "primary_color", "accent_color", "font_style", "music", "music_note", "features", "page_password")}),
        ("Their story (the brief)", {"fields": ("brief_pretty",)}),
    )

    @admin.display(description="Couple")
    def couple(self, o):
        return f"{o.partner_one} & {o.partner_two}"

    @admin.display(description="Photos")
    def photo_count(self, o):
        return o.photos.count()

    @admin.display(description="Videos")
    def video_count(self, o):
        return o.videos.count()

    @admin.display(description="Brief")
    def brief_pretty(self, o):
        return format_html('<pre style="white-space:pre-wrap;max-width:60rem">{}</pre>',
                           json.dumps(o.brief, indent=2, ensure_ascii=False))

    @admin.action(description="Create a draft page from the selected order")
    def create_page_from_order(self, request, queryset):
        for order in queryset:
            try:
                page = create_page_from_order(order)
            except ValueError:
                self.message_user(request, f"{order.reference} already has a page.", messages.WARNING)
                continue
            self.message_user(request, f"{order.reference}: draft page created (/p/{page.slug}). "
                                       "It stays unpublished until you publish it.", messages.SUCCESS)

    @admin.action(description="Mark as paid")
    def mark_paid(self, request, queryset):
        queryset.update(status=Order.Status.PAID)

    @admin.action(description="Mark as in progress")
    def mark_in_progress(self, request, queryset):
        queryset.update(status=Order.Status.IN_PROGRESS)

    @admin.action(description="Mark as delivered")
    def mark_delivered(self, request, queryset):
        queryset.update(status=Order.Status.DELIVERED)
