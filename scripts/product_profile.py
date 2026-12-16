"""Select proportional documentation from declared product facts. No writes or discovery."""
import argparse
import json

BASES = {
    "application": ("blueprint", "prd", "frd", "techstack", "security", "roadmap"),
    "website": ("blueprint", "ui-ux", "techstack"),
    "landing-page": ("blueprint", "ui-ux"),
    "utility": ("blueprint", "techstack"),
}
CAPABILITIES = {
    "ui": ("ui-ux",),
    "public-search": ("blueprint",),
    "copy": ("ui-ux",),
    "analytics": ("prd", "security", "qa"),
    "integration": ("techstack", "security", "frd", "qa"),
    "form": ("frd", "security", "qa"),
    "accounts": ("frd", "security", "qa"),
    "persistence": ("erd", "security", "frd", "techstack"),
    "deployment": ("deployment", "runbook", "security"),
}
SUPPLEMENTS = {
    "public-search": ("seo", "blueprint"),
    "copy": ("copywriting", "ui-ux"),
    "analytics": ("analytics", "prd"),
    "integration": ("integration", "techstack"),
}


def profile(product: str, capabilities: list[str]) -> dict:
    reasons = {doc: [product] for doc in BASES[product]}
    sections = []
    for fact in sorted(set(capabilities)):
        for doc in CAPABILITIES[fact]:
            reasons.setdefault(doc, []).append(fact)
        if fact in SUPPLEMENTS:
            name, owner = SUPPLEMENTS[fact]
            sections.append({"template": f"references/supplements/{name}.md", "owner": owner})
    return {"product": product, "candidates": reasons, "sections": sections, "advisory": True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product", choices=BASES)
    parser.add_argument("--has", action="append", default=[], choices=CAPABILITIES,
                        help="Repeat for each observed capability.")
    args = parser.parse_args(argv)
    print(json.dumps(profile(args.product, args.has), indent=2))
    return 0
