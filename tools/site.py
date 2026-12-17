"""Build an offline-capable interactive edition from the public profile panels."""
from pathlib import Path
import re
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "_site"
PUBLIC.mkdir(exist_ok=True)


def embed(match):
    name = match[1]
    svg = (ROOT / "assets" / (name + ".svg")).read_text(encoding="utf8")
    ElementTree.fromstring(svg)
    # Motion preferences are controlled by the page's accessible play/pause button.
    svg = re.sub(r"@media\(prefers-reduced-motion:reduce\)\{[^\n]+", "", svg)
    if name.endswith("-small"):
        svg = svg.replace('id="', 'id="narrow-').replace("url(#", "url(#narrow-")
        if name == "footer-small":
            svg = svg.replace('write', 'mobileWrite')
    if name.startswith("link-"):
        svg = svg.replace('.arrow{', f'.{name} .arrow{{').replace('.edge{', f'.{name} .edge{{')
        svg = svg.replace('<svg ', f'<svg class="{name}" ', 1)
    return svg


page = (ROOT / "tools" / "template.html").read_text(encoding="utf8")
page = re.sub(r"\{\{([a-z0-9-]+)\}\}", embed, page)
(PUBLIC / "index.html").write_text(page, encoding="utf8")
