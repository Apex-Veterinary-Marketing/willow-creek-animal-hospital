"""Replace the Webflow form blocks in src/ported/*.html with Gravity Forms iframes.

Usage: python -I scripts/embed-gravity-forms.py   (run from the repo root)
The form IDs are the Gravity Forms forms created for this practice on
onboarding.apexveterinarymarketing.com. The iframe is sized by the resizer in
src/components/WebflowInteractions.astro.
"""
from bs4 import BeautifulSoup

HOST = "https://onboarding.apexveterinarymarketing.com"
# page file -> (form id, form title for the iframe's accessible name)
TARGETS = {
    "footer.html": (1167, "How'd We Do? form"),
    "template__basic-setup.html": (1167, "How'd We Do? form"),
    "appointment-request.html": (1168, "Appointment Request form"),
    "general-information-request.html": (1169, "General Request form"),
}

for name, (form_id, title) in TARGETS.items():
    path = f"src/ported/{name}"
    soup = BeautifulSoup(open(path, encoding="utf-8").read(), "html.parser")
    blocks = [d for d in soup.select("div.w-form") if d.find("form")]
    for block in blocks:
        frame = soup.new_tag(
            "iframe",
            attrs={
                "class": "gfiframe",
                "src": f"{HOST}/gfembed/?f={form_id}",
                "title": title,
                "width": "100%",
                "height": "500",
                "frameborder": "0",
                "scrolling": "no",
                "style": "border:none;width:100%;",
            },
        )
        block.replace_with(frame)
    print(f"{name}: {len(blocks)} form block(s) -> form {form_id}")
    open(path, "w", encoding="utf-8", newline="\n").write(str(soup))
