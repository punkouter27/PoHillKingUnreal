"""Turn a ReviewCapture run (SCREENSHOTS/<review>/raw, from PoKingHill.EditorTools.ReviewCapture.Run) into annotated
screenshots, GIFs and the review page SCREENSHOTS/<review>/report.html.

  Training/.venv/Scripts/python.exe scripts/review_report.py SCREENSHOTS/review-261201b scripts/review_261201b.json

The spec (JSON) holds the page text and, per screenshot, the annotations drawn on it:
  {"title": ..., "subtitle": ..., "tldr": ..., "stats": [[value, label], ...],
   "sections": [{"heading": ..., "html": "<p>...</p>",
                 "figures": [{"src": "raw/01_menu_roster.png", "out": "a01_menu.png", "caption": "<b>...</b> ...",
                              "banner": "text on a bar across the top",
                              "marks": [{"box": [x0, y0, x1, y1], "n": 1, "label": "..."}]}],
                 "gifs": [{"frames": "raw/gif1", "out": "gif1.gif", "caption": "...", "banner": "..."}]}]}
Box coordinates are fractions of the image (0-1), so a spec survives a different capture size.
"""

import html
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ACCENT = (255, 196, 36)
INK = (20, 22, 27)


def font(size):
    for name in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def banner(img, text):
    """A dark bar across the top with the text in it."""
    if not text:
        return img
    w, h = img.size
    f = font(max(14, min(w, h) // 30))
    bar = int(f.size * 2.1)
    out = Image.new("RGB", (w, h + bar), INK)
    out.paste(img, (0, bar))
    d = ImageDraw.Draw(out)
    d.rectangle([0, bar - 4, w, bar], fill=ACCENT)
    d.text((f.size * 0.6, bar * 0.18), text, font=f, fill=(255, 255, 255))
    return out


def annotate(src, marks, banner_text):
    img = Image.open(src).convert("RGB")
    w, h = img.size
    d = ImageDraw.Draw(img)
    f = font(max(13, min(w, h) // 42))
    line = max(2, min(w, h) // 300)
    for m in marks:
        x0, y0, x1, y1 = (m["box"][0] * w, m["box"][1] * h, m["box"][2] * w, m["box"][3] * h)
        d.rectangle([x0, y0, x1, y1], outline=ACCENT, width=line)
        n = str(m.get("n", ""))
        if n:
            r = f.size * 0.85
            cx, cy = min(max(x0, r + 2), w - r - 2), min(max(y0, r + 2), h - r - 2)  # inside the frame
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ACCENT, outline=INK, width=2)
            d.text((cx, cy), n, font=f, fill=INK, anchor="mm")
        label = m.get("label")
        if label:
            tw = d.textlength(label, font=f)
            ly = y1 + 6 if y1 + f.size * 1.6 < h else y0 - f.size * 1.7
            lx = min(max(x0, 4), w - tw - 16)
            d.rounded_rectangle([lx, ly, lx + tw + 12, ly + f.size * 1.45], radius=6, fill=INK)
            d.text((lx + 6, ly + f.size * 0.15), label, font=f, fill=(255, 255, 255))
    return banner(img, banner_text)


def gif(frames_dir, out, banner_text, width=420, ms=90):
    files = sorted(f for f in os.listdir(frames_dir) if f.endswith(".png"))
    if not files:
        return False
    frames = []
    for f in files:
        im = Image.open(os.path.join(frames_dir, f)).convert("RGB")
        im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
        frames.append(banner(im, banner_text).quantize(colors=128, method=Image.Quantize.MEDIANCUT))
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=ms, loop=0, optimize=True)
    return True


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root{{--bg:#f6f5f2;--surface:#fff;--ink:#1d1f24;--muted:#5d6370;--line:#e2e0da;--accent:#b98500;--chip:#f0ede6}}
@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]){{--bg:#14161b;--surface:#1d2027;--ink:#eceef2;--muted:#a2a8b4;--line:#2d313a;--accent:#ffc424;--chip:#262a33}}}}
:root[data-theme="dark"]{{--bg:#14161b;--surface:#1d2027;--ink:#eceef2;--muted:#a2a8b4;--line:#2d313a;--accent:#ffc424;--chip:#262a33}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Segoe UI",system-ui,-apple-system,sans-serif}}
main{{max-width:1080px;margin:0 auto;padding:32px 16px 64px}}
h1{{font-size:2rem;margin:0 0 4px}} h2{{font-size:1.35rem;margin:44px 0 12px;padding-top:8px;border-top:1px solid var(--line)}}
.sub{{color:var(--muted);margin:0 0 22px}}
.tldr{{background:var(--surface);border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:10px;padding:14px 18px}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:18px 0}}
.stat{{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px 14px}}
.stat b{{display:block;font-size:1.45rem;font-variant-numeric:tabular-nums}} .stat span{{color:var(--muted);font-size:.85rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px;align-items:start;margin-top:14px}}
figure{{margin:0;background:var(--surface);border:1px solid var(--line);border-radius:10px;overflow:hidden}}
figure img{{display:block;width:100%;height:auto}} figcaption{{padding:10px 12px;font-size:.9rem;color:var(--muted)}} figcaption b{{color:var(--ink)}}
table{{width:100%;border-collapse:collapse;background:var(--surface);border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:.92rem;margin:12px 0}}
th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}} th{{background:var(--chip)}}
td.num{{font-variant-numeric:tabular-nums;white-space:nowrap}}
.pass{{color:#1f8a55;font-weight:600}} .fail{{color:#b4412f;font-weight:600}}
@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]) .pass{{color:#3cc878}} :root:not([data-theme="light"]) .fail{{color:#ef7a64}}}}
code{{background:var(--chip);padding:1px 5px;border-radius:5px;font-size:.88em}}
</style></head><body><main>
<h1>{title}</h1><p class="sub">{subtitle}</p>
<div class="tldr">{tldr}</div>
<div class="stats">{stats}</div>
{sections}
</main></body></html>
"""


def main():
    review, spec_path = sys.argv[1], sys.argv[2]
    spec = json.load(open(spec_path, encoding="utf-8"))
    parts = []
    for sec in spec["sections"]:
        body = [f"<h2>{html.escape(sec['heading'])}</h2>", sec.get("html", "")]
        figs = []
        for fig in sec.get("figures", []):
            src = os.path.join(review, fig["src"])
            if not os.path.exists(src):
                print("missing", src)
                continue
            annotate(src, fig.get("marks", []), fig.get("banner", "")).save(
                os.path.join(review, fig["out"]), optimize=True
            )
            figs.append(
                f'<figure><img src="{fig["out"]}" alt="{html.escape(fig.get("alt", fig["out"]))}"><figcaption>{fig["caption"]}</figcaption></figure>'
            )
        for g in sec.get("gifs", []):
            if gif(os.path.join(review, g["frames"]), os.path.join(review, g["out"]), g.get("banner", "")):
                figs.append(
                    f'<figure><img src="{g["out"]}" alt="{html.escape(g["out"])}"><figcaption>{g["caption"]}</figcaption></figure>'
                )
        if figs:
            body.append('<div class="grid">' + "".join(figs) + "</div>")
        body.append(sec.get("after", ""))
        parts.append("\n".join(body))
    stats = "".join(f"<div class='stat'><b>{v}</b><span>{label}</span></div>" for v, label in spec.get("stats", []))
    page = PAGE.format(
        title=html.escape(spec["title"]),
        subtitle=spec["subtitle"],
        tldr=spec["tldr"],
        stats=stats,
        sections="\n".join(parts),
    )
    out = os.path.join(review, "report.html")
    open(out, "w", encoding="utf-8").write(page)
    print("wrote", out)


if __name__ == "__main__":
    main()
