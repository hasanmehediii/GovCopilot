# GovCopilot: three-minute voice script

Read only the narration paragraphs. The headings and delivery cues are not spoken. The script contains 352 words, about 117 words per minute.

| Phase | Time | Slides |
|---|---|---|
| Problem | 0:00–0:30 | 1 |
| Solution | 0:30–1:00 | 2 |
| Demo / Concept Flow | 1:00–2:00 | 3–5 |
| AI Approach | 2:00–2:30 | 6 |
| Impact & Next Step | 2:30–3:00 | 7–8 |

## Slide 1: Problem (0:00–0:30)

Imagine a government officer surrounded by files. A colleague needs one answer: who qualifies for an internship? The rule may sit in a circular, a scan, or an amendment. Finding the wrong clause risks a wrong decision. GovCopilot helps Bangladesh’s public servants find policy evidence in Bangla, and check the original source before acting.

*Delivery cue: Start with the stressed officer image. Pause briefly after “one answer.” Let the document labels appear as you describe the search problem.*

## Slide 2: Solution (0:30–1:00)

GovCopilot turns an official document collection into a local AI assistant. Ask in Bangla or English, receive a concise answer, and open the exact source page. Our distinction is the whole evidence chain: reviewed documents, local models, citation checks, and officer verification. We have implemented this foundation as PolicyLens, using Next.js, FastAPI, LangGraph, and MCP.

*Delivery cue: Sound more confident as the solution appears. Emphasize “the whole evidence chain.”*

## Slide 3: Demo / question (1:00–1:20)

In this walkthrough, the officer selects the Internship Policy and asks about minimum educational qualification in Bangla. Document filtering keeps retrieval inside that policy. The goal is specific: find the relevant passage and make its source available for the officer to verify.

*Delivery cue: Read the explanation in English. The Bangla question stays on screen. This is a concept walkthrough.*

## Slide 4: Demo / verification (1:20–1:40)

The system retrieves passages, generates a response, and checks its citations. The officer sees supporting quotations and can open the original PDF page. If evidence is missing or validation fails, the system returns an explicit status. The officer always decides.

*Delivery cue: Follow the diagram left to right. Stress “The officer always decides.”*

## Slide 5: Demo / evidence (1:40–2:00)

Our recorded baseline used six official sources and thirty Bangla questions. It retrieved the expected page for nineteen of twenty answerable questions and abstained on all ten unanswerable questions. Eight answerable cases passed grounding checks. Human correctness review remains pending.

*Delivery cue: State the recorded results calmly. Pause before the human-review qualification.*

## Slide 6: AI approach (2:00–2:30)

This is retrieval-augmented generation. Native extraction or OCR turns PDFs into page-preserving chunks. BGE-M3 embeddings and keyword search retrieve evidence through MCP, with reciprocal rank fusion combining rankings. LangGraph controls retrieval and generation. Qwen runs through Ollama, followed by citation and claim checks. After provisioning, indexed Q&A can run offline. We next compare stronger models and evaluate clause-aware retrieval.

*Delivery cue: Use the animated pipeline as a guide. Say “retrieval-augmented generation” clearly.*

## Slide 7: Impact and business (2:30–2:45)

Our first customer would be a public office. The proposed business model combines local deployment, corpus preparation, training, and annual support. Pilot measures will include verified completion, answer correctness, and lookup time.

*Delivery cue: Keep the business idea concrete. These are proposed customers and revenue, not existing contracts.*

## Slide 8: Next step (2:45–3:00)

Next, we need one partner office and two officers to validate the workflow. Then come secure access, cited summaries, policy comparison, and approval workflows. Bangladesh first, with wider institutional potential.

*Delivery cue: Look at the camera for the final sentence. End confidently at three minutes.*

## Before recording

- Open the revised deck in PowerPoint desktop with slide timings enabled and rehearse once. The intended schedule totals 180 seconds. Native playback has not been verified in this environment.
- Slides 3–4 show a concept walkthrough. If you replace them with an actual app recording, keep the same 1:00–1:40 window.
- The evaluation is the recorded 6 November development baseline. Grounding checks are not independent proof of answer correctness.
- AI details and recorded results come from the project README, architecture, demo script and evaluation report. Source details remain in the deck’s speaker notes. Business and future features remain proposals.
