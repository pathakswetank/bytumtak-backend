"""Choices offered in the order form. The frontend reads these from /api/options/, so this is the single source."""

ALL_FEATURES = ["curtain", "countdown", "reel", "timeline", "stats", "balloons", "envelope", "coupons", "pdf_card"]

# `layout` is the structure of the page; `features` are the options that make sense for it.
THEMES = [
    {"id": "pastel", "layout": "scroll", "name": "Sky Pastel", "blurb": "Sky blue, pink and lemon. Playful, with floating hearts and polaroids.", "colors": ["#ef6f8e", "#d9893b", "#c9f0f3"], "features": ALL_FEATURES},
    {"id": "stories", "layout": "stories", "name": "Story Mode", "blurb": "Full-screen stories you tap through, like Instagram. Auto-plays, swipe-friendly.", "colors": ["#ff5c8a", "#ffb347", "#12101f"], "features": ["countdown", "timeline", "stats", "coupons"]},
    {"id": "chat", "layout": "chat", "name": "Chat Story", "blurb": "Your story arrives as a WhatsApp-style conversation, message by message.", "colors": ["#1f9e78", "#e0527a", "#efe7dd"], "features": ["countdown", "timeline", "coupons"]},
    {"id": "magazine", "layout": "magazine", "name": "Love Gazette", "blurb": "A newspaper front page about the two of you: headline, columns, classifieds.", "colors": ["#b3202a", "#1a1a1a", "#f6f1e7"], "features": ["countdown", "timeline", "stats", "coupons", "pdf_card"]},
    {"id": "film", "layout": "film", "name": "Cinema", "blurb": "A movie about your love: poster, film strip, audience reviews and end credits.", "colors": ["#e8b04a", "#d94b4b", "#0b0b10"], "features": ["countdown", "timeline", "stats", "coupons"]},
    {"id": "royal", "layout": "scroll", "name": "Royal Maroon", "blurb": "Deep maroon and gold, like a wedding invitation. Grand and warm.", "colors": ["#e6b566", "#ff8fab", "#2a0a1a"], "features": ALL_FEATURES},
    {"id": "midnight", "layout": "scroll", "name": "Midnight Stars", "blurb": "A navy night sky with twinkling stars and a golden glow.", "colors": ["#f2c46d", "#ff9fc4", "#1b2350"], "features": ALL_FEATURES},
    {"id": "garden", "layout": "scroll", "name": "Garden Bloom", "blurb": "Sage green and blush with drifting petals. Fresh and calm.", "colors": ["#4f8a6b", "#e58aa5", "#f2f5f0"], "features": ALL_FEATURES},
    {"id": "ivory", "layout": "scroll", "name": "Ivory Classic", "blurb": "Clean ivory with fine gold lines. Quiet, elegant, timeless.", "colors": ["#9c7a46", "#d9587b", "#fffdf9"], "features": ALL_FEATURES},
    {"id": "retro", "layout": "scroll", "name": "Retro Scrapbook", "blurb": "Warm paper, tape and handwriting. Like a photo album.", "colors": ["#c2542d", "#e8b04a", "#fbf1df"], "features": ALL_FEATURES},
]
LAYOUT_LABELS = {"scroll": "Scrolling story", "stories": "Tap-through stories", "chat": "Chat conversation", "magazine": "Newspaper front page", "film": "Movie experience"}
for _t in THEMES:
    _t["layout_label"] = LAYOUT_LABELS[_t["layout"]]

FONTS = [
    {"id": "romantic", "name": "Romantic script", "blurb": "Flowing handwriting for names and headings."},
    {"id": "elegant", "name": "Elegant serif", "blurb": "Refined and timeless."},
    {"id": "modern", "name": "Modern clean", "blurb": "Simple, crisp and easy to read."},
    {"id": "classic", "name": "Classic calligraphy", "blurb": "Graceful formal script, like a wedding card."},
]
MUSIC = [
    {"id": "none", "name": "No music"},
    {"id": "soft_instrumental", "name": "Soft instrumental"},
    {"id": "bollywood_classic", "name": "Bollywood classic mood"},
    {"id": "acoustic", "name": "Acoustic and warm"},
    {"id": "custom", "name": "A specific song I have in mind"},
]
SHAYARI_LANGUAGES = [
    {"id": "hindi", "name": "Hindi (देवनागरी)"},
    {"id": "hinglish", "name": "Hinglish"},
    {"id": "english", "name": "English"},
    {"id": "urdu_hindi", "name": "Urdu-style, in Hindi script"},
]
TONES = [
    {"id": "romantic", "name": "Romantic"},
    {"id": "playful", "name": "Playful and funny"},
    {"id": "emotional", "name": "Emotional"},
    {"id": "poetic", "name": "Poetic"},
]
OCCASIONS = [
    {"id": "anniversary", "name": "Anniversary"}, {"id": "birthday", "name": "Birthday"},
    {"id": "proposal", "name": "Proposal"}, {"id": "wedding", "name": "Wedding"},
    {"id": "valentine", "name": "Valentine's Day"},
]
# id, label, what it is, plans that include it
FEATURES = [
    {"id": "envelope", "name": "Envelope letter", "blurb": "Your letter opens from an envelope.", "tiers": ["forever", "studio"]},
    {"id": "balloons", "name": "Heart mosaic and balloons", "blurb": "A heart made of your photos. Pop balloons to release memories.", "tiers": ["forever", "studio"]},
    {"id": "coupons", "name": "Love coupon book", "blurb": "Coupons hidden behind a tiny secret heart.", "tiers": ["forever", "studio"]},
    {"id": "countdown", "name": "Days-together counter", "blurb": "A live counter since your special date.", "tiers": ["spark", "forever", "studio"]},
    {"id": "timeline", "name": "Our story timeline", "blurb": "Milestones in order, with dates.", "tiers": ["spark", "forever", "studio"]},
    {"id": "curtain", "name": "Opening curtain", "blurb": "A welcome screen: 'Open with love'.", "tiers": ["spark", "forever", "studio"]},
    {"id": "reel", "name": "Photo reel", "blurb": "Two rows of photos gliding past.", "tiers": ["spark", "forever", "studio"]},
    {"id": "stats", "name": "Our little stats", "blurb": "Fun numbers worked out from your date.", "tiers": ["forever", "studio"]},
    {"id": "pdf_card", "name": "Printable PDF card", "blurb": "A card to print, frame or gift.", "tiers": ["forever", "studio"]},
]
# What each plan asks the customer to provide (Studio: we write it, so they answer questions instead).
PLAN_SECTIONS = {
    "spark": ["letter", "timeline"],
    "forever": ["letter", "timeline", "reasons", "shayari", "coupons"],
    "studio": ["story"],
}

ids = lambda items: [i["id"] for i in items]
THEME_IDS, FONT_IDS, MUSIC_IDS = ids(THEMES), ids(FONTS), ids(MUSIC)
LANG_IDS, TONE_IDS, FEATURE_IDS = ids(SHAYARI_LANGUAGES), ids(TONES), ids(FEATURES)
OCCASION_IDS = [o["id"] for o in OCCASIONS]
