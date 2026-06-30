# 🔍 AI Due Diligence Copilot

> An agentic AI system that reads a startup pitch deck and produces a VC-grade due diligence report in under 90 seconds.

---

## Why I Built This

Every week, venture capitalists and angel investors receive dozens of pitch decks. Before any investment decision, they spend 4–8 hours manually reading, cross-checking financials, researching competitors, and writing due diligence reports.

I wanted to see how far a well-engineered agentic AI pipeline could go in automating that grunt work — not just summarising the deck, but actually reasoning over it the way an analyst would.

This is the result.

---

## What It Does

Upload a startup pitch deck PDF. The system:

1. **Parses the document** — handles both digital and scanned PDFs (OCR fallback)
2. **Extracts structured data** — company info, financials, market claims, team, traction, risks
3. **Runs an agentic analysis** — a LangGraph supervisor agent calls tools autonomously:
   - Calculates burn rate and runway from financial figures
   - Sanity-checks market size claims
   - Detects contradictions and unverifiable claims
   - Searches the live web for real comparable companies
4. **Generates a due diligence report** — 8 structured sections with a final verdict
5. **Exports a downloadable PDF** — professional layout, ready to share

---

## Live Demo

🔗 **[Live demo coming soon]**

*(Will be deployed on Streamlit Cloud — link to be added here)*

---

## Sample Output

**Tested on the Uber 2010 pitch deck:**