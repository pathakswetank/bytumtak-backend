"""Staff-only API behind the /studio dashboard. Everything here needs a staff user's token."""
from django.contrib.auth import authenticate
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import Order, Page
from .services import create_page_from_order


class StaffView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAdminUser]   # is_staff users only


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        user = authenticate(username=str(request.data.get("username", "")), password=str(request.data.get("password", "")))
        if not user or not user.is_active or not user.is_staff:
            return Response({"detail": "Wrong username or password."}, status=status.HTTP_401_UNAUTHORIZED)
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "username": user.get_username()})


class LogoutView(StaffView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(StaffView):
    def get(self, request):
        return Response({"username": request.user.get_username()})


def _page_info(page):
    return {"slug": page.slug, "is_published": page.is_published} if page else None


def _summary(o):
    return {
        "reference": o.reference, "status": o.status, "tier": o.tier, "occasion": o.occasion,
        "partner_one": o.partner_one, "partner_two": o.partner_two, "event_date": o.event_date,
        "deliver_by": o.deliver_by, "created_at": o.created_at, "email": o.email, "whatsapp": o.whatsapp,
        "contact_name": o.contact_name, "photo_count": o.photo_count, "video_count": o.video_count,
        "page": _page_info(o.page),
    }


def _annotated():
    return (Order.objects.select_related("page")
            .annotate(photo_count=Count("photos", distinct=True), video_count=Count("videos", distinct=True)))


class OrderListView(StaffView):
    def get(self, request):
        qs = _annotated()
        st = request.query_params.get("status")
        if st:
            qs = qs.filter(status=st)
        q = request.query_params.get("q", "").strip()
        if q:
            qs = qs.filter(Q(reference__icontains=q) | Q(partner_one__icontains=q) | Q(partner_two__icontains=q)
                           | Q(email__icontains=q) | Q(contact_name__icontains=q) | Q(whatsapp__icontains=q))
        counts = dict(Order.objects.values_list("status").annotate(n=Count("id")))
        return Response({"counts": counts, "orders": [_summary(o) for o in qs[:300]]})


def _detail(order, request):
    media = lambda f: request.build_absolute_uri(f.url)
    data = _summary(order)
    data.update({
        "theme": order.theme, "primary_color": order.primary_color, "accent_color": order.accent_color,
        "font_style": order.font_style, "music": order.music, "music_note": order.music_note,
        "features": order.features, "brief": order.brief, "page_password": order.page_password,
        "internal_notes": order.internal_notes, "updated_at": order.updated_at,
        "photos": [{"id": p.id, "url": media(p.image), "caption": p.caption} for p in order.photos.all()],
        "videos": [{"id": v.id, "url": media(v.file), "caption": v.caption} for v in order.videos.all()],
    })
    return data


class OrderDetailView(StaffView):
    def get(self, request, reference):
        order = get_object_or_404(_annotated(), reference=reference)
        return Response(_detail(order, request))

    def patch(self, request, reference):
        order = get_object_or_404(_annotated(), reference=reference)
        if "status" in request.data:
            if request.data["status"] not in Order.Status.values:
                return Response({"detail": "Unknown status."}, status=status.HTTP_400_BAD_REQUEST)
            order.status = request.data["status"]
        if "internal_notes" in request.data:
            order.internal_notes = str(request.data["internal_notes"])[:5000]
        order.save()
        return Response(_detail(order, request))


class CreatePageView(StaffView):
    def post(self, request, reference):
        order = get_object_or_404(_annotated(), reference=reference)
        try:
            create_page_from_order(order)
        except ValueError as e:
            return Response({"detail": str(e)}, status=status.HTTP_409_CONFLICT)
        order = get_object_or_404(_annotated(), reference=reference)
        return Response(_detail(order, request), status=status.HTTP_201_CREATED)


class PublishView(StaffView):
    def patch(self, request, slug):
        page = get_object_or_404(Page, slug=slug)
        page.is_published = bool(request.data.get("is_published"))
        page.save(update_fields=["is_published", "updated_at"])
        return Response(_page_info(page))


# ------------------------------------------------------------------ page editor
import secrets  # noqa: E402

from .models import PageVideo, Photo  # noqa: E402
from .serializers import PageEditSerializer  # noqa: E402
from .tiers import MAX_VIDEO_MB  # noqa: E402
from .views import MAX_PHOTO_BYTES, _clean_image, _video_ext  # noqa: E402

MEDIA = {"photos": (Photo, "image"), "videos": (PageVideo, "file")}
MAX_ITEMS = {"photos": 100, "videos": 10}


def _media_item(request, kind, obj):
    field = MEDIA[kind][1]
    return {"id": obj.id, "url": request.build_absolute_uri(getattr(obj, field).url), "caption": obj.caption, "order": obj.order}


def _editor_payload(page, request):
    try:
        ref = page.order.reference
    except Order.DoesNotExist:
        ref = ""
    return {
        "slug": page.slug, "partner_one": page.partner_one, "partner_two": page.partner_two, "occasion": page.occasion,
        "event_date": page.event_date, "tier": page.tier, "config": page.config, "has_password": bool(page.password_hash),
        "is_published": page.is_published, "preview_token": page.preview_token, "order_reference": ref,
        "music_url": request.build_absolute_uri(page.music_file.url) if page.music_file else "",
        "updated_at": page.updated_at,
        "photos": [_media_item(request, "photos", p) for p in page.photos.all()],
        "videos": [_media_item(request, "videos", v) for v in page.videos.all()],
    }


class PageEditView(StaffView):
    def get(self, request, slug):
        return Response(_editor_payload(get_object_or_404(Page, slug=slug), request))

    def patch(self, request, slug):
        page = get_object_or_404(Page, slug=slug)
        ser = PageEditSerializer(data=request.data, partial=True, context={"page": page})
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        for f in ("partner_one", "partner_two", "occasion", "event_date", "config", "is_published"):
            if f in d:
                setattr(page, f, d[f])
        if "password" in d:
            page.set_password(d["password"])
        page.save()
        return Response(_editor_payload(page, request))


class PreviewLinkView(StaffView):
    """Create (or revoke) the private link a customer uses to review an unpublished page."""
    def post(self, request, slug):
        page = get_object_or_404(Page, slug=slug)
        page.preview_token = "" if request.data.get("revoke") else secrets.token_urlsafe(16)
        page.save(update_fields=["preview_token", "updated_at"])
        return Response({"preview_token": page.preview_token})


class MediaUploadView(StaffView):
    def post(self, request, slug, kind):
        if kind not in MEDIA:
            return Response(status=status.HTTP_404_NOT_FOUND)
        page = get_object_or_404(Page, slug=slug)
        model, field = MEDIA[kind]
        if model.objects.filter(page=page).count() >= MAX_ITEMS[kind]:
            return Response({"detail": f"At most {MAX_ITEMS[kind]} {kind} per page."}, status=status.HTTP_400_BAD_REQUEST)
        upload = request.FILES.get("file")
        if not upload:
            return Response({"detail": "No file provided."}, status=status.HTTP_400_BAD_REQUEST)
        if kind == "photos":
            if upload.size > MAX_PHOTO_BYTES:
                return Response({"detail": "Image is larger than 8 MB."}, status=status.HTTP_400_BAD_REQUEST)
            cleaned = _clean_image(upload)
            if not cleaned:
                return Response({"detail": "Please upload a JPEG, PNG or WebP image."}, status=status.HTTP_400_BAD_REQUEST)
            content, ext = cleaned
        else:
            if upload.size > MAX_VIDEO_MB * 1024 * 1024:
                return Response({"detail": f"Video is larger than {MAX_VIDEO_MB} MB."}, status=status.HTTP_400_BAD_REQUEST)
            ext = _video_ext(upload.read(12)); upload.seek(0)
            if not ext:
                return Response({"detail": "Please upload an MP4, MOV or WebM video."}, status=status.HTTP_400_BAD_REQUEST)
            content = upload
        obj = model(page=page, caption=str(request.data.get("caption", ""))[:120], order=model.objects.filter(page=page).count())
        getattr(obj, field).save(f"upload.{ext}", content, save=False)
        obj.save()
        return Response(_media_item(request, kind, obj), status=status.HTTP_201_CREATED)


class MediaItemView(StaffView):
    def _get(self, kind, pk):
        return get_object_or_404(MEDIA[kind][0], pk=pk) if kind in MEDIA else None

    def patch(self, request, kind, pk):
        obj = self._get(kind, pk)
        if obj is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        obj.caption = str(request.data.get("caption", ""))[:120]
        obj.save(update_fields=["caption"])
        return Response(_media_item(request, kind, obj))

    def delete(self, request, kind, pk):
        obj = self._get(kind, pk)
        if obj is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MediaOrderView(StaffView):
    def post(self, request, slug, kind):
        if kind not in MEDIA:
            return Response(status=status.HTTP_404_NOT_FOUND)
        page = get_object_or_404(Page, slug=slug)
        model = MEDIA[kind][0]
        items = {o.id: o for o in model.objects.filter(page=page)}
        ids = request.data.get("ids")
        if not isinstance(ids, list) or sorted(ids) != sorted(items):
            return Response({"detail": "ids must list every item exactly once."}, status=status.HTTP_400_BAD_REQUEST)
        for pos, i in enumerate(ids):
            if items[i].order != pos:
                items[i].order = pos
                items[i].save(update_fields=["order"])
        return Response({"ok": True})


MAX_AUDIO_MB = 15


def _audio_ext(head):
    """Identify an audio file by its signature (never by the client's filename or content type)."""
    if head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0):
        return "mp3"
    if head[4:8] == b"ftyp":
        return "m4a"
    if head[:4] == b"OggS":
        return "ogg"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    return None


class MusicView(StaffView):
    """The customer's own song, uploaded by staff (the file must be licensed for this use)."""
    def post(self, request, slug):
        page = get_object_or_404(Page, slug=slug)
        upload = request.FILES.get("file")
        if not upload:
            return Response({"detail": "No file provided."}, status=status.HTTP_400_BAD_REQUEST)
        if upload.size > MAX_AUDIO_MB * 1024 * 1024:
            return Response({"detail": f"Audio is larger than {MAX_AUDIO_MB} MB."}, status=status.HTTP_400_BAD_REQUEST)
        ext = _audio_ext(upload.read(12)); upload.seek(0)
        if not ext:
            return Response({"detail": "Please upload an MP3, M4A, OGG or WAV file."}, status=status.HTTP_400_BAD_REQUEST)
        if page.music_file:
            page.music_file.delete(save=False)
        page.music_file.save(f"song.{ext}", upload, save=True)
        return Response(_editor_payload(page, request))

    def delete(self, request, slug):
        page = get_object_or_404(Page, slug=slug)
        if page.music_file:
            page.music_file.delete(save=True)
        return Response(_editor_payload(page, request))
