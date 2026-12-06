import re
from urllib.parse import urljoin


CSS_URL = re.compile(r"""url\(\s*(['"]?)(.*?)\1\s*\)""", re.IGNORECASE)


def find_css_references(css_text: str, stylesheet_url: str) -> list[str]:
    references = []
    for match in CSS_URL.finditer(css_text):
        value = match.group(2).strip()
        if value and not value.startswith(("data:", "#")):
            references.append(urljoin(stylesheet_url, value))
    return references
