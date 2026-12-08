#!/usr/bin/env python3
"""
Publish an interactive HTML schematic into schemes/<slug>-<rand>/ with an automatic TTL expiration timer.
Injects:
  1. meta.json (read by GitHub Actions daily cleanup workflow)
  2. Client-side instant expiration guard + "Дійсна до DD.MM.YYYY" badge inside the HTML page
"""
import argparse
import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_URL = "https://bravo19233.github.io/solar-schematics"

EXPIRY_SCRIPT_TEMPLATE = """
<!-- Auto-injected schematic availability timer -->
<script>
(function() {
  const EXPIRES_ISO = __EXPIRES_JSON__;
  const TTL_DAYS = __TTL_DAYS__;
  if (!EXPIRES_ISO) return;
  const exp = new Date(EXPIRES_ISO);
  const now = new Date();
  const fmt = exp.toLocaleDateString('uk-UA', { day: '2-digit', month: '2-digit', year: 'numeric' });

  // Add subtle validity badge to header if present
  const actions = document.querySelector('.header-actions');
  if (actions && !document.getElementById('ttlBadge')) {
    const badge = document.createElement('span');
    badge.id = 'ttlBadge';
    badge.className = 'status-pill';
    badge.title = 'Автоматичне видалення схеми після завершення терміну дії';
    badge.textContent = '⏳ До ' + fmt;
    actions.prepend(badge);
  }

  // Immediate client-side lockout once expired (even before daily GitHub Action runs)
  if (now >= exp) {
    document.body.innerHTML = `
      <main style="min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px;background:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#0f172a;">
        <div style="max-width:520px;background:#ffffff;border:1px solid #cbd5e1;border-radius:14px;padding:28px;text-align:center;box-shadow:0 10px 25px rgba(15,23,42,0.06);">
          <div style="font-size:40px;margin-bottom:10px;">⏳</div>
          <h1 style="margin:0 0 10px;font-size:1.3rem;">Термін дії посилання завершився</h1>
          <p style="margin:0 0 16px;font-size:0.95rem;color:#475569;line-height:1.5;">
            Доступ до інтерактивної електричної схеми був активний протягом <strong>${TTL_DAYS} дн.</strong> (до <strong>${fmt}</strong>) і вже автоматично закритий.
          </p>
          <p style="margin:0;font-size:0.85rem;color:#64748b;">
            Зверніться до інженера <strong>ПП «ПРАВИЛЬНЕ ЕЛЕКТРОЖИВЛЕННЯ»</strong> для отримання нового посилання.
          </p>
        </div>
      </main>`;
  }
})();
</script>
"""


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return s[:40] or "scheme"


def main():
    p = argparse.ArgumentParser(description="Publish a schematic to schemes/<folder>/ with TTL expiration.")
    p.add_argument("--html", required=True, help="Path to standalone HTML schematic file")
    p.add_argument("--name", required=True, help="Short ASCII slug prefix (e.g., deye-20k)")
    p.add_argument("--title", default="", help="Human-readable title stored in meta.json")
    p.add_argument("--days", type=int, default=7, help="Availability duration in days (default: 7; 0 = permanent)")
    p.add_argument("--exact-slug", default="", help="Optional exact folder name instead of <name>-<random>")
    p.add_argument("--repo", default=str(Path(__file__).resolve().parents[1]), help="Path to solar-schematics repo")
    args = p.parse_args()

    repo = Path(args.repo)
    src_html = Path(args.html).read_text(encoding="utf-8")

    slug = args.exact_slug.strip() or f"{slugify(args.name)}-{secrets.token_hex(3)}"
    out_dir = repo / "schemes" / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(days=args.days)) if args.days > 0 else None
    expires_iso = expires_at.strftime("%Y-%m-%dT%H:%M:%SZ") if expires_at else None

    meta = {
        "slug": slug,
        "title": args.title or args.name,
        "created_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_at": expires_iso,
        "ttl_days": args.days,
        "url": f"{BASE_URL}/schemes/{slug}/",
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Strip any previous injected timer before injecting fresh one
    cleaned_html = re.sub(
        r"\n<!-- Auto-injected schematic availability timer -->\s*<script>.*?</script>\s*",
        "\n",
        src_html,
        flags=re.S,
    )
    timer_js = (
        EXPIRY_SCRIPT_TEMPLATE
        .replace("__EXPIRES_JSON__", json.dumps(expires_iso))
        .replace("__TTL_DAYS__", str(args.days))
    )
    if "</body>" in cleaned_html:
        final_html = cleaned_html.replace("</body>", timer_js + "\n</body>", 1)
    else:
        final_html = cleaned_html + timer_js

    (out_dir / "index.html").write_text(final_html, encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
