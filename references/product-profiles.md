# Proportional product documentation

Use during bootstrap, adoption or a material scope change. Inspect the brief, screens, existing sources and code first. Classify the requested surface by the user's intended outcome. Ask only if ambiguity changes a consequential decision. Use the user's language, one recommendation and its practical trade-off.

| Product | Start with | Check before selecting |
| --- | --- | --- |
| Application | Blueprint, PRD, FRD, tech stack, security, roadmap | Actors, permissions, data lifecycle, failure paths, release boundaries |
| Website | Blueprint, UI/UX, tech stack | Page inventory, navigation, ownership, accessibility, rendering, public search |
| Landing page | Blueprint and UI/UX | One audience, offer, main CTA, supportable claims, trust, mobile order, speed and conversion path |
| Utility | Blueprint and tech stack | Inputs, outputs, invocation, installation and error behavior |

For a hybrid, evaluate each surface and combine responsibilities once. Prefer the standing canonical file for a subject. For a small task, record only relevant decisions inline. Explicit full-catalog requests and existing project constraints still apply.

Run `python3 "$SUITE_ROOT/scripts/daw.py" profile landing-page --has copy --has public-search --has form --has integration` with **observed** flags. The CLI reports candidates and their triggers. If Python is unavailable apply this table directly.

| Capability | Additional coverage |
| --- | --- |
| `ui`, `copy`, `public-search` | UI/UX with [copywriting](supplements/copywriting.md) when requested, [SEO](supplements/seo.md) in the blueprint for public search |
| `analytics` | [Analytics](supplements/analytics.md) in PRD, security and QA |
| `integration` | [Integration](supplements/integration.md) in tech stack, FRD, security and QA |
| `form`, `accounts` | FRD, security and QA for processing, permissions, privacy and failure behavior |
| `persistence` | Model the domain in ERD, FRD, tech stack and security. Reuse an adequate model |
| `deployment` | Deployment, runbook and security. A release still needs scoped authorization |

## Selection and review

1. Capture the product, facts, proposed owners, reused paths, and omissions with reasons. Never let a profile suppress an actual risk, an ERD trigger or a required approval.
2. Confirm the set at the existing interview checkpoint. “Ikuti rekomendasi” applies to the stated choices only. Record an unresolved decision with owner, impact and next check.
3. Place each triggered supplement in the owning template's appropriate section. Link existing material. Keep the 14 canonical kinds, quality rubric, document transitions and validation intact. Omit untriggered sections.
4. At review, link each acceptance check to a requirement and evidence. Revisit triggers if the scope changes. Preserve historical decisions and mark superseded entries.
