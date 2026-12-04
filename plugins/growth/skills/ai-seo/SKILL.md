---
name: ai-seo
description: >-
  Use when optimizing websites, docs, or content for AI search engines and LLM
  citations (GEO / AEO: ChatGPT, Perplexity, Gemini, Claude, AI Overviews),
  including llms.txt, entity clarity, and extractable answer structure.
---

# AI SEO (GEO / AEO)

Optimize pages so AI answer engines can discover, parse, trust, and cite them accurately.

## Audit & Optimization Checklist

1. **AI Crawler Access & Machine Readability**:
   - Check `robots.txt` policy for AI crawlers (`OAI-SearchBot`, `GPTBot`, `PerplexityBot`, `ClaudeBot`, `Google-Extended`) matching business intent (search citation vs training).
   - Ensure critical content renders in initial HTML (SSR/SSG), not trapped behind client-only JS or collapsed tabs.
   - Consider `/llms.txt` (concise Markdown index of key docs, product specs, pricing, and canonical URLs).
2. **Extractable Answer Structure**:
   - Lead sections with direct 1-3 sentence answers ("answer-first"), followed by supporting detail.
   - Use question-style `<h2>`/`<h3>` headings, bulleted takeaways, and Markdown/HTML comparison tables (`<table>` with clear `<th>`).
   - Define entities explicitly early ("X is a [category] for [audience] that [core outcome]").
3. **Authority & Citability Signals**:
   - Include concrete numbers, benchmarks, specs, dates ("Updated YYYY-MM"), and primary sources.
   - Add author/organization attribution and clear About/Methodology/Pricing pages.
4. **Structured Data (JSON-LD)**:
   - Align schema (`Organization`, `SoftwareApplication`, `Product`, `FAQPage`, `HowTo`, `Article` with `dateModified` & `author`) strictly with visible page text.

## Output

Deliver: (1) Current citation-readiness gaps, (2) Rewritten "answer-first" copy/headings/tables, (3) `robots.txt` / `llms.txt` / JSON-LD snippets ready to ship.

