from pathlib import Path

from app.config import BACKEND_DIR

CROP_COLORS = {
    "Tomato": ("#ef4444", "#dc2626", "🍅"),
    "Onion": ("#a855f7", "#7e22ce", "🧅"),
    "Rice": ("#eab308", "#ca8a04", "🌾"),
    "Wheat": ("#f59e0b", "#d97706", "🌾"),
    "Potato": ("#d97706", "#b45309", "🥔"),
    "Cotton": ("#38bdf8", "#0284c7", "☁️"),
    "Sugarcane": ("#22c55e", "#15803d", "🎋"),
    "Ragi": ("#b45309", "#78350f", "🌿"),
    "Turmeric": ("#f97316", "#c2410c", "🧡"),
    "Chilli": ("#dc2626", "#991b1b", "🌶️"),
    "Maize": ("#facc15", "#ca8a04", "🌽"),
    "Banana": ("#fde047", "#eab308", "🍌"),
}

PRODUCT_COLORS = {
    "tools": ("#0f766e", "#115e59", "🛠️"),
    "seeds": ("#16a34a", "#166534", "🌱"),
    "fertilizers": ("#2563eb", "#1d4ed8", "🧪"),
    "equipment": ("#ea580c", "#9a3412", "🚜"),
}


def ensure_svg_asset(folder: str, slug: str, title: str, subtitle: str, bg1: str, bg2: str, badge: str) -> str:
    uploads_dir = BACKEND_DIR / "uploads" / folder
    uploads_dir.mkdir(parents=True, exist_ok=True)
    file_path = uploads_dir / f"{slug}.svg"
    if not file_path.exists():
        safe_title = title.replace("&", "&amp;")
        safe_sub = subtitle.replace("&", "&amp;")
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="640" height="420" viewBox="0 0 640 420">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
  </defs>
  <rect width="640" height="420" rx="24" fill="url(#g)"/>
  <circle cx="540" cy="80" r="110" fill="rgba(255,255,255,0.12)"/>
  <circle cx="90" cy="360" r="130" fill="rgba(255,255,255,0.10)"/>
  <text x="50%" y="44%" dominant-baseline="middle" text-anchor="middle" font-size="92">{badge}</text>
  <text x="50%" y="69%" dominant-baseline="middle" text-anchor="middle" fill="#ffffff" font-family="system-ui,sans-serif" font-size="34" font-weight="700">{safe_title}</text>
  <text x="50%" y="80%" dominant-baseline="middle" text-anchor="middle" fill="rgba(255,255,255,0.88)" font-family="system-ui,sans-serif" font-size="20">{safe_sub}</text>
</svg>"""
        file_path.write_text(svg, encoding="utf-8")
    return f"/uploads/{folder}/{slug}.svg"


def crop_image_url(crop_name: str) -> str:
    bg1, bg2, emoji = CROP_COLORS.get(crop_name, ("#16a34a", "#15803d", "🌱"))
    slug = crop_name.lower().replace(" ", "_")
    return ensure_svg_asset("crops", slug, crop_name, "Direct Farm Produce", bg1, bg2, emoji)


def product_image_url(category: str, slug: str, title: str) -> str:
    bg1, bg2, emoji = PRODUCT_COLORS.get(category, ("#0f766e", "#115e59", "📦"))
    return ensure_svg_asset("products", slug, title[:26], category.title(), bg1, bg2, emoji)
