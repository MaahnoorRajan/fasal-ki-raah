"""Build a single-file browser demo from the local Django planner."""
import json
import base64
import os
import re
import sys
from dataclasses import asdict
from datetime import time
from decimal import Decimal
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(PROJECT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fasal.settings")

import django
from django.test import RequestFactory

django.setup()
from django.contrib.auth.models import AnonymousUser
from fasal.demo_data import DEMO_CASES, DEMO_TRIPS
from fasal.views import planner

request = RequestFactory().get("/")
request.user = AnonymousUser()
response = planner(request, offline=True)
assert response.status_code == 200
html = response.content.decode()
css = (PROJECT / "fasal/static/fasal/planner.css").read_text(encoding="utf-8-sig")
# Embed local images wherever they occur, including repeated route thumbnails.
def inline_image(match):
    attr, filename = match.groups()
    formats = {".jpg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml"}
    image = PROJECT / "fasal/static/fasal" / filename
    mime = formats[image.suffix]
    encoded = base64.b64encode(image.read_bytes()).decode("ascii")
    return f'{attr}="data:{mime};base64,{encoded}"'


html = re.sub(r'(src|href)="/static/fasal/([\w-]+\.(?:jpg|webp|svg))"', inline_image, html)
script = (PROJECT / "tools/fasal-offline.js").read_text(encoding="utf-8-sig")
contact = (PROJECT / "fasal/static/fasal/contact.js").read_text(encoding="utf-8-sig")


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError(f"Unexpected template change: {old!r}")
    return text.replace(old, new, 1)


def encode(value):
    if isinstance(value, time):
        return value.strftime("%H:%M")
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(type(value))


fixtures = json.dumps([asdict(trip) for trip in DEMO_TRIPS], default=encode).replace("<", "\\u003c")
cases = json.dumps({name: asdict(case) for name, case in DEMO_CASES.items()}, default=encode).replace("<", "\\u003c")
html, stylesheet_count = re.subn(
    r'<link rel="stylesheet" href="/static/fasal/planner\.css(?:\?v=[^"]+)?">',
    lambda _: f"<style>\n{css}\n</style>", html,
)
if stylesheet_count != 1:
    raise RuntimeError("Expected one planner stylesheet")
html = re.sub(r'<input type="hidden" name="csrfmiddlewaretoken" value="[^"]*">', "", html)
html = replace_once(html, '<form id="shipment-form" method="post" action="/transport/#results">', '<form id="shipment-form" action="#results">')
html = replace_once(html, '<a class="brand" href="/"', '<a class="brand" href="#home"')
html = replace_once(html, '<a href="/transport/#planner">Reset example</a>', '<a href="#planner" id="offline-reset">Reset example</a>')
html = replace_once(html, 'id="results" aria-labelledby=', 'id="results" tabindex="-1" aria-labelledby=')
html = replace_once(html, '<p class="sale-weight">', '<div id="offline-summary" aria-live="polite"><p class="sale-weight">')
html = replace_once(html, 'outside this estimate.</p>', 'outside this estimate.</p></div>')
html = replace_once(html, "Fictional demo. Example only. Routes, available capacity and shared rates are fictional. No bookings are made.",
                    "Offline demo. Routes, available capacity and shared rates are fictional. No bookings are made.")
html = replace_once(html, '<script src="/static/fasal/contact.js" defer></script>', f"<script>\n{contact}\n</script>")
reveal = (PROJECT / "fasal/static/fasal/reveal.js").read_text(encoding="utf-8-sig")
html, reveal_count = re.subn(
    r'<script src="/static/fasal/reveal\.js(?:\?v=[^"]+)?" defer></script>',
    lambda _: f"<script>\n{reveal}\n</script>", html,
)
if reveal_count != 1:
    raise RuntimeError("Expected one reveal script")
practice = (PROJECT / "fasal/static/fasal/practice.js").read_text(encoding="utf-8")
html = replace_once(html, '<script src="/static/fasal/practice.js" defer></script>', f'<script id="practice-guide">\n{practice}\n</script>')
html = replace_once(html, "</body>", f'<script type="application/json" id="demo-trips">{fixtures}</script>\n<script type="application/json" id="demo-cases">{cases}</script>\n<script id="offline-planner">\n{script}\n</script>\n</body>')
output = PROJECT / "Open Fasal Ki Raah.html"
html = re.sub(r"(?m)^[ \t]+(?=\r?$)", "", html)
output.write_text(html, encoding="utf-8")
print(f"Created {output.name} ({output.stat().st_size} bytes)")
