---
name: seo-audit
description: >-
  Use when auditing a website, web app, or codebase for technical SEO,
  crawlability, indexability, Core Web Vitals, on-page optimization, or structured
  data issues.
---

# SEO Audit

Diagnose technical and on-page SEO issues from source code, build output, or live URLs.

## Audit Sequence

1. **Crawlability & Indexation**:
   - Verify `robots.txt` (no accidental `Disallow: /` on prod, sitemap pointer present).
   - Verify XML `sitemap.xml` (valid URLs, canonicals only, 200 status, fresh `lastmod`).
   - Check `<meta name="robots">` / `X-Robots-Tag` (no unintended `noindex`/`nofollow`).
   - Confirm self-referencing `<link rel="canonical">` and clean 301 vs 302 redirects (no chains/loops).
2. **On-Page Structure**:
   - Unique `<title>` (50-60 chars) and `<meta name="description">` (120-160 chars) per indexable route.
   - Single logical `<h1>` per page; clean `h1 -> h2 -> h3` hierarchy.
   - Descriptive URL slugs, internal links with meaningful anchor text, zero orphan key pages.
   - Open Graph (`og:*`) and Twitter card tags on shareable pages.
3. **Structured Data & Internationalization**:
   - Valid JSON-LD (`Organization`, `WebSite`, `Article`, `Product`, `FAQPage`, `BreadcrumbList` matching visible content).
   - `hreflang` bidirectional tags + `x-default` if multi-language/region.
4. **Performance & Mobile (CWV)**:
   - LCP image preloaded / eager, explicit width/height (avoid CLS), minimal render-blocking JS/CSS, SSR/SSG for indexable content.

## Output Format

1. **Summary Scorecard** (Crawl/Index, On-Page, Performance, Schema).
2. **Prioritized Fixes** (`High` / `Medium` / `Low` impact) with exact file/route, cause, and concrete patch.

