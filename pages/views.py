import io
import secrets

from django.core.files.base import ContentFile
from django.shortcuts import get_object_or_404
from PIL import Image, UnidentifiedImageError
from rest_framework import status
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle
from rest_framework.response import Response
from rest_framework.views import APIView

from . import options as opt
from .models import Order, OrderPhoto, OrderVideo, Page, Photo
from .serializers import (OrderCreateSerializer, PageCreateSerializer, PagePublicSerializer, PhotoSerializer)
from .tiers import MAX_VIDEO_MB, TIERS

MAX_PHOTO_BYTES = 8 * 1024 * 1024
IMAGE_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}


def _same(a, b):
    return bool(a) and bool(b) and secrets.compare_digest(a.encode(), b.encode())


class PasswordAttemptThrottle(SimpleRateThrottle):
    """Slows password guessing: counts only requests that carry a password, per client and page."""
    scope = "unlock"

    def get_cache_key(self, request, view):
        if not request.headers.get("X-Page-Password"):
            return None
        return self.cache_format % {"scope": self.scope,
                                    "ident": f"{self.get_ident(request)}:{view.kwargs.get('slug')}"}


def _video_ext(head):
    """Identify a video by its file signature (never by the client's filename or content type)."""
    if head[4:8] == b"ftyp":
        return "mov" if head[8:12] == b"qt  " else "mp4"
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    return None


def _clean_image(upload):
    """Return (ContentFile, ext) if the upload really is a JPEG/PNG/WebP, else None."""
    try:
        data = upload.read()
        img = Image.open(io.BytesIO(data))
        fmt = img.format
        img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        return None
    ext = IMAGE_FORMATS.get(fmt)
    return (ContentFile(data), ext) if ext else None


def _owner_page(request, slug):
    """Return the page if the request carries its edit token, else None."""
    page = get_object_or_404(Page, slug=slug)
    token = request.headers.get("X-Edit-Token", "")
    return page if _same(token, page.edit_token) else None


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok", "app": "bytumtak"})


class TierListView(APIView):
    def get(self, request):
        return Response([{"id": k, **v} for k, v in TIERS.items()])


class PageCreateView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "create"

    def post(self, request):
        ser = PageCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        page = ser.save()
        # The edit token is only ever returned here, at creation. Keep it safe.
        return Response({"slug": page.slug, "edit_token": page.edit_token}, status=status.HTTP_201_CREATED)


class PageDetailView(APIView):
    throttle_classes = [*APIView.throttle_classes, PasswordAttemptThrottle]

    def get(self, request, slug):
        page = get_object_or_404(Page, slug=slug)
        # The customer (edit token) and logged-in staff can preview unpublished and password-protected pages.
        owner = (_same(request.headers.get("X-Edit-Token", ""), page.edit_token)
                 or _same(request.headers.get("X-Preview-Token", ""), page.preview_token)
                 or bool(request.user and request.user.is_staff))
        if not page.is_published and not owner:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        if not owner and not page.check_page_password(request.headers.get("X-Page-Password", "")):
            return Response({"detail": "Password required.", "has_password": True},
                            status=status.HTTP_401_UNAUTHORIZED)
        resp = Response(PagePublicSerializer(page, context={"request": request}).data)
        resp["X-Robots-Tag"] = "noindex, nofollow"   # private pages stay out of search engines
        return resp

    def patch(self, request, slug):
        page = _owner_page(request, slug)
        if not page:
            return Response({"detail": "Invalid edit token."}, status=status.HTTP_403_FORBIDDEN)
        ser = PageCreateSerializer(page, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response({"ok": True})

    def delete(self, request, slug):
        page = _owner_page(request, slug)
        if not page:
            return Response({"detail": "Invalid edit token."}, status=status.HTTP_403_FORBIDDEN)
        page.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PhotoUploadView(APIView):
    def post(self, request, slug):
        page = _owner_page(request, slug)
        if not page:
            return Response({"detail": "Invalid edit token."}, status=status.HTTP_403_FORBIDDEN)
        if page.photos.count() >= TIERS[page.tier]["max_photos"]:
            return Response({"detail": f"Photo limit reached for the {page.tier} plan."},
                            status=status.HTTP_400_BAD_REQUEST)
        image = request.FILES.get("image")
        if not image:
            return Response({"detail": "No image provided."}, status=status.HTTP_400_BAD_REQUEST)
        if image.size > MAX_PHOTO_BYTES:
            return Response({"detail": "Image is larger than 8 MB."}, status=status.HTTP_400_BAD_REQUEST)
        cleaned = _clean_image(image)
        if not cleaned:
            return Response({"detail": "Please upload a JPEG, PNG or WebP image."},
                            status=status.HTTP_400_BAD_REQUEST)
        content, ext = cleaned
        group = request.data.get("group", "event")
        if group not in Photo.Group.values:
            return Response({"detail": "Invalid group."}, status=status.HTTP_400_BAD_REQUEST)
        photo = Photo(page=page, caption=str(request.data.get("caption", ""))[:120],
                      group=group, order=page.photos.count())
        photo.image.save(f"upload.{ext}", content, save=False)
        photo.save()
        return Response(PhotoSerializer(photo, context={"request": request}).data,
                        status=status.HTTP_201_CREATED)


class PhotoDeleteView(APIView):
    def delete(self, request, slug, photo_id):
        page = _owner_page(request, slug)
        if not page:
            return Response({"detail": "Invalid edit token."}, status=status.HTTP_403_FORBIDDEN)
        get_object_or_404(Photo, pk=photo_id, page=page).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class OptionsView(APIView):
    """Everything the order form needs: themes, fonts, music, features and what each plan asks for."""
    def get(self, request):
        return Response({
            "themes": opt.THEMES, "fonts": opt.FONTS, "music": opt.MUSIC, "features": opt.FEATURES,
            "shayari_languages": opt.SHAYARI_LANGUAGES, "tones": opt.TONES, "occasions": opt.OCCASIONS,
            "plan_sections": opt.PLAN_SECTIONS, "max_video_mb": MAX_VIDEO_MB,
        })


class OrderCreateView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "create"

    def post(self, request):
        ser = OrderCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        order = ser.save()
        # The token is only returned here; the browser uses it to upload photos for this order.
        return Response({"reference": order.reference, "access_token": order.access_token,
                         "max_photos": TIERS[order.tier]["max_photos"]}, status=status.HTTP_201_CREATED)


class OrderPhotoUploadView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "upload"

    def post(self, request, reference):
        order = get_object_or_404(Order, reference=reference)
        if not _same(request.headers.get("X-Order-Token", ""), order.access_token):
            return Response({"detail": "Invalid order token."}, status=status.HTTP_403_FORBIDDEN)
        if order.photos.count() >= TIERS[order.tier]["max_photos"]:
            return Response({"detail": f"Photo limit reached for the {order.tier} plan."},
                            status=status.HTTP_400_BAD_REQUEST)
        image = request.FILES.get("image")
        if not image:
            return Response({"detail": "No image provided."}, status=status.HTTP_400_BAD_REQUEST)
        if image.size > MAX_PHOTO_BYTES:
            return Response({"detail": "Image is larger than 8 MB."}, status=status.HTTP_400_BAD_REQUEST)
        cleaned = _clean_image(image)
        if not cleaned:
            return Response({"detail": "Please upload a JPEG, PNG or WebP image."},
                            status=status.HTTP_400_BAD_REQUEST)
        content, ext = cleaned
        photo = OrderPhoto(order=order, caption=str(request.data.get("caption", ""))[:120],
                           order_index=order.photos.count())
        photo.image.save(f"upload.{ext}", content, save=False)
        photo.save()
        return Response({"id": photo.id}, status=status.HTTP_201_CREATED)


class OrderVideoUploadView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "upload"

    def post(self, request, reference):
        order = get_object_or_404(Order, reference=reference)
        if not _same(request.headers.get("X-Order-Token", ""), order.access_token):
            return Response({"detail": "Invalid order token."}, status=status.HTTP_403_FORBIDDEN)
        limit = TIERS[order.tier]["max_videos"]
        if limit == 0:
            return Response({"detail": f"Video clips are part of Forever and Studio, not {order.tier.title()}."},
                            status=status.HTTP_400_BAD_REQUEST)
        if order.videos.count() >= limit:
            return Response({"detail": f"Video limit reached for the {order.tier} plan."},
                            status=status.HTTP_400_BAD_REQUEST)
        video = request.FILES.get("video")
        if not video:
            return Response({"detail": "No video provided."}, status=status.HTTP_400_BAD_REQUEST)
        if video.size > MAX_VIDEO_MB * 1024 * 1024:
            return Response({"detail": f"Video is larger than {MAX_VIDEO_MB} MB."}, status=status.HTTP_400_BAD_REQUEST)
        ext = _video_ext(video.read(12))
        video.seek(0)
        if not ext:
            return Response({"detail": "Please upload an MP4, MOV or WebM video."}, status=status.HTTP_400_BAD_REQUEST)
        item = OrderVideo(order=order, caption=str(request.data.get("caption", ""))[:120], order_index=order.videos.count())
        item.file.save(f"clip.{ext}", video, save=False)
        item.save()
        return Response({"id": item.id}, status=status.HTTP_201_CREATED)
