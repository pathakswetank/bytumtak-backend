import json

from rest_framework import serializers

from .models import Page, PageVideo, Photo
from .tiers import TIERS

MAX_CONFIG_CHARS = 100_000


class PhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Photo
        fields = ["id", "image", "caption", "group", "order"]


class VideoSerializer(serializers.ModelSerializer):
    class Meta:
        model = PageVideo
        fields = ["id", "file", "caption", "order"]


class PagePublicSerializer(serializers.ModelSerializer):
    """What visitors see. Never exposes the edit token or password hash."""
    photos = PhotoSerializer(many=True, read_only=True)
    videos = VideoSerializer(many=True, read_only=True)
    has_password = serializers.SerializerMethodField()
    features = serializers.SerializerMethodField()
    music_url = serializers.SerializerMethodField()

    class Meta:
        model = Page
        fields = ["slug", "partner_one", "partner_two", "occasion", "event_date",
                  "tier", "features", "config", "photos", "videos", "music_url", "has_password"]

    def get_music_url(self, obj):
        if not obj.music_file:
            return ""
        request = self.context.get("request")
        return request.build_absolute_uri(obj.music_file.url) if request else obj.music_file.url

    def get_has_password(self, obj):
        return bool(obj.password_hash)

    def get_features(self, obj):
        return TIERS[obj.tier]


class PageCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True, max_length=64)

    class Meta:
        model = Page
        fields = ["partner_one", "partner_two", "occasion", "event_date", "tier", "config", "password"]

    def validate_config(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("config must be an object.")
        if len(json.dumps(value)) > MAX_CONFIG_CHARS:
            raise serializers.ValidationError("Page content is too large.")
        return value

    def validate_tier(self, value):
        # Plans only change through payment, never by the owner editing the page.
        if self.instance is not None and value != self.instance.tier:
            raise serializers.ValidationError("The plan can't be changed here.")
        return value

    def create(self, validated):
        password = validated.pop("password", "")
        page = Page(**validated)
        page.set_password(password)
        page.save()
        return page

    def update(self, instance, validated):
        password = validated.pop("password", None)
        if password is not None:
            instance.set_password(password)
        return super().update(instance, validated)


# ---------------------------------------------------------------- orders
from django.core.validators import RegexValidator  # noqa: E402

from . import options as opt  # noqa: E402
from .models import Order  # noqa: E402

HEX = RegexValidator(r"^#[0-9a-fA-F]{6}$", "Use a colour like #d9587b.")
TEXT_LIMITS = {"letter": 4000, "shayari": 3000, "how_met": 1500, "memories": 2500, "qualities": 1500,
               "inside_jokes": 1500, "notes": 2000, "relationship": 200, "nicknames": 200}


def _s(value, limit):
    return str(value or "").strip()[:limit]


def clean_brief(raw):
    """Keep only the keys we know about, trimmed to sane sizes. Anything else is dropped."""
    raw = raw if isinstance(raw, dict) else {}
    out = {k: _s(raw.get(k), n) for k, n in TEXT_LIMITS.items() if _s(raw.get(k), n)}
    for key, valid in (("shayari_language", opt.LANG_IDS), ("tone", opt.TONE_IDS)):
        if raw.get(key) in valid:
            out[key] = raw[key]
    reasons = [_s(r, 200) for r in (raw.get("reasons") or [])[:30] if _s(r, 200)]
    coupons = [_s(c, 120) for c in (raw.get("coupons") or [])[:12] if _s(c, 120)]
    timeline = []
    for item in (raw.get("timeline") or [])[:12]:
        if isinstance(item, dict) and (_s(item.get("title"), 80) or _s(item.get("text"), 400)):
            timeline.append({"date": _s(item.get("date"), 40), "title": _s(item.get("title"), 80),
                             "text": _s(item.get("text"), 400)})
    for key, val in (("reasons", reasons), ("coupons", coupons), ("timeline", timeline)):
        if val:
            out[key] = val
    return out


class OrderCreateSerializer(serializers.ModelSerializer):
    primary_color = serializers.CharField(validators=[HEX])
    accent_color = serializers.CharField(validators=[HEX])
    page_password = serializers.CharField(required=False, allow_blank=True, max_length=64)
    brief = serializers.JSONField(required=False)
    features = serializers.ListField(child=serializers.CharField(), required=False, max_length=len(opt.FEATURE_IDS))

    class Meta:
        model = Order
        fields = ["tier", "contact_name", "email", "whatsapp", "occasion", "partner_one", "partner_two",
                  "event_date", "deliver_by", "theme", "primary_color", "accent_color", "font_style", "music",
                  "music_note", "features", "brief", "page_password"]

    def validate_theme(self, v):
        if v not in opt.THEME_IDS:
            raise serializers.ValidationError("Choose one of the themes.")
        return v

    def validate_font_style(self, v):
        if v not in opt.FONT_IDS:
            raise serializers.ValidationError("Choose one of the font styles.")
        return v

    def validate_music(self, v):
        if v not in opt.MUSIC_IDS:
            raise serializers.ValidationError("Choose one of the music options.")
        return v

    def validate_whatsapp(self, v):
        digits = "".join(c for c in v if c.isdigit())
        if v and not 8 <= len(digits) <= 15:
            raise serializers.ValidationError("Enter a valid WhatsApp number.")
        return v.strip()

    def validate_brief(self, v):
        if len(json.dumps(v)) > 60_000:
            raise serializers.ValidationError("Your answers are too long.")
        return clean_brief(v)

    def validate(self, data):
        tier = data["tier"]
        brief = data.get("brief", {})
        features = data.get("features", [])
        bad = [f for f in features if f not in opt.FEATURE_IDS
               or tier not in next(x["tiers"] for x in opt.FEATURES if x["id"] == f)]
        if bad:
            raise serializers.ValidationError({"features": "Some features aren't part of this plan."})
        if tier == "spark" and (data.get("music", "none") != "none"):
            raise serializers.ValidationError({"music": "Background music is part of Forever and Studio."})
        if data.get("music") == "custom" and not data.get("music_note", "").strip():
            raise serializers.ValidationError({"music_note": "Tell us which song."})
        if tier == "studio":
            if not (brief.get("how_met") or brief.get("memories")):
                raise serializers.ValidationError({"brief": "Tell us a little about how you met or a memory."})
        elif not brief.get("letter"):
            raise serializers.ValidationError({"brief": "Write a few words for your letter."})
        return data


# ---------------------------------------------------------------- page editor (staff)
def _cut(v, n):
    return str(v or "").strip()[:n]


def clean_config(raw, existing=None):
    """Validate and trim a page config coming from the editor. Unknown keys are dropped; `story` is kept as reference."""
    if not isinstance(raw, dict):
        raise serializers.ValidationError("config must be an object.")
    out = {}
    if "theme" in raw:
        if raw["theme"] not in opt.THEME_IDS:
            raise serializers.ValidationError("Unknown theme.")
        out["theme"] = raw["theme"]
    if "font_style" in raw:
        if raw["font_style"] not in opt.FONT_IDS:
            raise serializers.ValidationError("Unknown font style.")
        out["font_style"] = raw["font_style"]
    if "colors" in raw:
        c = raw["colors"] if isinstance(raw["colors"], dict) else {}
        for k in ("primary", "accent"):
            if not (isinstance(c.get(k), str) and HEX.regex.match(c[k])):
                raise serializers.ValidationError(f"Colour '{k}' must look like #d9587b.")
        out["colors"] = {"primary": c["primary"], "accent": c["accent"]}
    if "music" in raw:
        m = raw["music"] if isinstance(raw["music"], dict) else {}
        if m.get("choice", "none") not in opt.MUSIC_IDS:
            raise serializers.ValidationError("Unknown music option.")
        out["music"] = {"choice": m.get("choice", "none"), "note": _cut(m.get("note"), 200)}
    if "features" in raw:
        f = raw["features"] if isinstance(raw["features"], list) else []
        if any(x not in opt.FEATURE_IDS for x in f):
            raise serializers.ValidationError("Unknown feature.")
        out["features"] = list(dict.fromkeys(f))
    if "letter" in raw:
        out["letter"] = [_cut(p, 2000) for p in (raw["letter"] or [])[:40] if _cut(p, 2000)]
    for key, limit in (("reasons", 200), ("coupons", 120)):
        if key in raw:
            out[key] = [_cut(x, limit) for x in (raw[key] or [])[:40] if _cut(x, limit)]
    if "timeline" in raw:
        out["timeline"] = [{"date": _cut(t.get("date"), 40), "title": _cut(t.get("title"), 80), "text": _cut(t.get("text"), 400)}
                           for t in (raw["timeline"] or [])[:30] if isinstance(t, dict) and (_cut(t.get("title"), 80) or _cut(t.get("text"), 400))]
    if "shayari" in raw:
        sh = raw["shayari"] if isinstance(raw["shayari"], dict) else {}
        if sh.get("language") not in ("", None, *opt.LANG_IDS) or sh.get("tone") not in ("", None, *opt.TONE_IDS):
            raise serializers.ValidationError("Unknown shayari language or tone.")
        out["shayari"] = {"text": _cut(sh.get("text"), 3000), "language": sh.get("language") or "", "tone": sh.get("tone") or ""}
    for key, limit in (("tagline", 120), ("headline", 60), ("footer_line", 120)):
        if key in raw:
            out[key] = _cut(raw[key], limit)
    if "story" in raw and isinstance(raw["story"], dict):
        out["story"] = {k: _cut(v, 2500) for k, v in raw["story"].items() if isinstance(k, str)}
    if len(json.dumps(out)) > 120_000:
        raise serializers.ValidationError("Page content is too large.")
    merged = dict(existing or {})
    merged.update(out)
    return merged


class PageEditSerializer(serializers.Serializer):
    partner_one = serializers.CharField(max_length=60, required=False)
    partner_two = serializers.CharField(max_length=60, required=False)
    occasion = serializers.ChoiceField(choices=opt.OCCASION_IDS, required=False)
    event_date = serializers.DateField(required=False)
    config = serializers.JSONField(required=False)
    password = serializers.CharField(max_length=64, allow_blank=True, required=False)
    is_published = serializers.BooleanField(required=False)

    def validate_config(self, v):
        return clean_config(v, existing=self.context["page"].config)
