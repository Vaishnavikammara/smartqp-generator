# SmartQP – Final Review Speaker Guide (10 minutes)

Deck: `SmartQP_Final_Review_AIR_v2.pptx` (36 slides)

## 0. Time plan (read this first)

There are 36 slides and only 10 minutes, so you cannot speak on every slide. Spend your time on the problem, the method, the architecture and the results, and move quickly through the rest.

| Slides | Section | Time | Running total |
|---|---|---|---|
| 1–2 | Title, Agenda | 0:30 | 0:30 |
| 3–5 | Introduction, Problem, Motivation | 1:15 | 1:45 |
| 6–8 | Literature, Research Gap | 1:00 | 2:45 |
| 9–10 | Objectives, Scope | 0:45 | 3:30 |
| 11–13 | Methodology, Algorithms, Formulas | 2:00 | 5:30 |
| 14–15 | Architecture, Workflow | 1:15 | 6:45 |
| 16–19 | Dataset, Database, Modules, Question engine | 1:00 | 7:45 |
| 20–22 | Screens | 0:30 | 8:15 |
| 23–24 | Results, Comparison | 1:00 | 9:15 |
| 25–28 | Discussion, Contributions, Conclusion, Future | 0:45 | 10:00 |
| 29–36 | References, Questions, Thank you | 0:00 | click through |

**Rule:** if you are behind at slide 11, cut the screens (20–22) to a single sentence. Never cut slides 11, 14 or 23: they hold the marks.

---

## 1. Slide-by-slide script

Text in quotes is what to say. "Explain" is background for you, so you understand it well enough to answer questions; don't read it aloud.

### Slide 1 – Title (15 s)
> "Good morning, respected panel. I am Kammara Vaishnavi, 20252AIE0016. My dissertation is **SmartQP: generating multiple unique, syllabus-based exam papers with retrieval-augmented generation and faculty-defined constraints**, under the guidance of Dr. Zafar Ali Khan N, Professor and HOD, AIR."

### Slide 2 – Agenda (15 s)
> "I'll cover the problem and literature, then the method and the system, then the results, and end with the conclusion."

Don't read the 14 items aloud.

### Slide 3 – Introduction (25 s)
> "Every semester faculty set CA-1, CA-2 and End Term papers. Each paper has to match the course plan, modules, marks, Course Outcomes and Bloom's levels, and that is done by hand. When we need extra sets for retakes or parallel sections, the work is repeated and questions start to overlap. SmartQP reads the faculty's course plan and generates complete question papers. RAG keeps every question inside the syllabus, and the faculty stays in control of the pattern, review, moderator approval and export."

**Explain:** RAG (retrieval-augmented generation) means we first *retrieve* the relevant syllabus text and then give only that text to the generator, so the model writes from the syllabus rather than from its general knowledge.

### Slide 4 – Problem statement (25 s)
> "The problem has five parts. Questions must come only from the syllabus. Faculty must control total marks, marks per question and module distribution. Several sets must not repeat questions. Every paper must be checked against the pattern before approval. And it must export in the institution's format, with the syllabus kept confidential. Existing tools solve only parts of this."

### Slide 5 – Motivation (25 s)
> "Research has shown that questions can be generated from text, but almost all of it produces single questions or MCQs, not a complete paper you can print. A teacher needs whole papers, aligned to modules and COs, in several sets. SmartQP also adds a moderator step, like a real examination cell."

### Slides 6–7 – Literature review (40 s for both)
> "I surveyed recent work from 2023 to 2026. My base paper is **eBloomDQG** [1], which aligns generated questions with Bloom's cognitive level and improves BERTScore by about 25 percent, but it works best on narrative text. CQELedu [2] uses LangChain, GPT-4o mini and RAG, but sends content to external servers. Other work covers MCQ surveys, few-shot QA, retrieval and hallucination. The review by Woesle [9] found that only 8.8 percent of systems fully integrate a hallucination check, and that is why SmartQP validates every paper."

Point at the table; don't read every row.

### Slide 8 – Research gap (30 s)
> "From this survey I found five gaps. Solutions are fragmented: one MCQ or one answer, not a complete paper. No system gives the teacher full control of marks, module counts, Bloom level and CO together. Multi-set generation either reshuffles a bank or doesn't guarantee unique sets. There's little validation before approval. And institutional rules like CO-matched internal choice and moderator approval are ignored."

### Slide 9 – Objectives (25 s)
> "So the main objective is a faculty-controlled system that generates multiple unique syllabus-based papers with RAG and validates them before approval. Specifically: configurable marks, types, modules, Bloom and CO; RAG over the syllabus; up to four sets with minimum duplicates; automatic validation; moderator approval with PDF and DOCX export; and a configurable similarity threshold."

### Slide 10 – Scope (20 s)
> "The scope covers the whole life of a paper in six blocks: syllabus understanding, exam pattern design, question generation, multiple unique sets, validation and review, and approval and output."

### Slide 11 – Proposed methodology (50 s) ★ important
> "The method is an eight-stage pipeline. One, the course plan is uploaded as PDF, DOCX, PPTX or text, with OCR for scanned pages. Two, rule-based parsing extracts course details, COs, modules and topics. Three, the faculty sets the constraints. Four, hybrid retrieval finds the relevant syllabus text. Five, constrained generation with Gemini or the offline engine. Six, the multi-set uniqueness check. Seven, eight automatic validation rules. Eight, faculty review, moderator decision and export.
>
> Three rules define a valid paper. First, the number of questions times their marks, summed over categories, must equal the total marks. Second, the module-by-category matrix must add up to each category's question count. Third, every new question's similarity to earlier questions must stay below the threshold θ = 0.78; otherwise we replace it up to four times and then flag it."

**Explain with an example:** Total T = 60. Part A: 5 questions × 2 marks = 10. Part B: 5 × 10 = 50. 10 + 50 = 60 ✔ (rule 3.1). If Part A has 5 questions spread over modules as 2 + 2 + 1 = 5 ✔ (rule 3.2). The wizard checks these live, so the faculty cannot submit an invalid pattern.

### Slide 12 – Algorithms (35 s)
> "Four algorithms. First, chunking: module text is split into chunks of about 250 words, with a 50-word overlap so a concept isn't cut in half. Second, hybrid retrieval: each chunk is scored with TF-IDF and Sentence-BERT, and the top 4 chunks, trimmed to 1,200 characters each, become the only allowed source. Third, generate-and-check: if a new question's similarity is at or above 0.78, we generate a replacement, up to 4 times; if it's still similar, it's saved with a review flag. Fourth, every question uses exactly one Bloom action verb from the faculty's verb table, and the paper passes eight rule checks."

**Explain:** Why overlap? If a definition starts at the end of one chunk, the 50-word overlap means the next chunk still contains it. Why top-4 and 1,200 characters? Enough context for the generator while keeping the prompt short and focused, which reduces off-syllabus content.

### Slide 13 – Formulas (35 s)
> "TF-IDF gives keyword weight: a word that appears often in a chunk but rarely across chunks gets a high weight. Cosine similarity measures the angle between two vectors. The hybrid score combines 35 percent keyword match with 65 percent meaning match from Sentence-BERT. For evaluation we use accuracy and precision, plus recall and F1, from true and false positives and negatives on duplicate pairs."

**Explain each formula:**
- **TF-IDF:** `w = (1 + ln tf) × idf`. The `ln` (sublinear tf) stops a word repeated 20 times from dominating. `idf = ln((1+N)/(1+df)) + 1` (the scikit-learn smoothed form). The +1 avoids division by zero and keeps idf positive.
- **Cosine:** 1 = same direction (same meaning), 0 = unrelated. It ignores length, so a long and a short question can still match.
- **Hybrid 0.35 / 0.65:** TF-IDF catches exact technical terms ("backpropagation"). SBERT catches paraphrases ("how errors flow backwards"). Meaning matters more, so it gets the larger weight. The weights were chosen empirically, not learned. Be honest about that if asked.
- **Recall** = TP / (TP + FN); **F1** = 2PR / (P + R). These aren't written on the slide but appear in Table 5, so know them.

### Slide 14 – System architecture (45 s) ★ important
> "Read the diagram in three rows. Row 1 is generation: the React user interface, input processing, knowledge extraction, question generation with LLM and RAG, and multi-set uniqueness, with the external services Gemini, Sentence-BERT and e-mail on the right. Row 2 is checking: the validation engine, the faculty who owns the paper, and the moderator. Row 3 is the outcome: the moderator decides to approve, send back or reject; everything is stored in the database; and approved sets are exported as PDF, DOCX or one ZIP. The orange arrow is the send-back loop to the faculty."

### Slide 15 – Workflow (30 s)
> "In user terms it's twelve steps: login with OTP, upload, processing, extraction, the faculty confirms the extracted details, sets the exam pattern, the system generates the sets and validates them, the faculty reviews, the moderator evaluates and decides, and the final sets are exported. There are two loops: regeneration at step 7, up to four times, and send-back at step 11 with the moderator's comments."

Point out step 5: the faculty **confirms** the extracted syllabus before generation, so a parsing mistake never reaches a question.

### Slides 16–19 – Dataset, DB, modules, engine (60 s total)
**Slide 16 (20 s):**
> "The data is the course plan itself, optional module notes, the Bloom verb table L1 to L6, and a labelled evaluation set: 6 modules, 12 questions and 10 question pairs, 5 duplicate and 5 distinct. The stack is FastAPI and SQLAlchemy in Python, React with TypeScript, Gemini 2.5 Flash with an offline fallback engine, and Sentence-BERT all-MiniLM-L6-v2."

**Slide 17 (10 s):**
> "The database has ten tables. A user owns course plans, a plan has modules, modules have chunks, a paper has sets, sets have questions, and validation logs record every check."

**Slide 18 (10 s):**
> "These are the eleven modules, from OTP authentication to export. Only approved papers can be exported."

**Slide 19 (20 s):**
> "In the question engine every question uses exactly one Bloom verb at its configured level, for example 'define' for L1 or 'design' for L6. 2-mark questions stay short, 10-mark questions are never plain recall, and a new paper avoids questions from the last five papers."

### Slides 20–22 – Screens (30 s total)
> "These are the working application screens: role-based login, OTP, admin and faculty dashboards, the upload-and-pattern wizard, generation progress, review with validation badges, side-by-side set comparison, and the moderator's evaluation page."

If you have a live demo slot, say "I'll show this live" instead.

### Slide 23 – Results (45 s) ★ important
> "For duplicate detection I compared methods on the labelled pairs. The earlier word-based method had F1 0.33: it missed reworded duplicates. The improved word-based method reached 0.89. Sentence-BERT reached F1 1.00 between thresholds 0.70 and 0.80. Above that it becomes too strict: reworded duplicates score between 0.80 and 0.87, so at 0.85 recall drops to 60 percent and at 0.90 to 20 percent. So I chose **0.78**, which catches every duplicate with no false alarm and leaves a safety margin below 0.80."

**Explain:** Precision is 100% in every row because no distinct pair was ever wrongly called a duplicate. What changes is recall, meaning how many true duplicates are caught.

### Slide 24 – Comparison (20 s)
> "Compared with the existing systems, based on what each paper reports, SmartQP is the only one that covers all eight capabilities: question writing, RAG, a full paper, marks pattern, module coverage, CO mapping, unique multiple sets and automatic checking."

### Slides 25–28 – Discussion, contributions, conclusion, future (45 s)
> "**Strengths:** full faculty control and one system from extraction to export. **Limitations:** I'm open about them. The benchmark has only 10 labelled pairs, questions still need faculty review, Bloom and CO tags follow the configuration and aren't independently verified, and there are no answer keys yet.
>
> **To conclude,** SmartQP turns a course plan into several complete, unique, validated question-paper sets under the faculty's rules, with 100 percent duplicate-detection accuracy on the benchmark, and all objectives are met. **In future** I plan answer-key generation, a larger benchmark, faculty usability studies, more question types and a locally hosted LLM for privacy. Thank you. I'm happy to take questions."

Go straight to slide 35 ("Any Questions"); skip the reference slides.

---

## 2. Concepts you must be able to explain

| Term | One-line answer |
|---|---|
| **RAG** | Retrieve relevant syllabus chunks first, then generate only from them. This prevents off-syllabus or hallucinated questions. (Lewis et al., 2020 [41]) |
| **TF-IDF** | Keyword importance: frequent in this chunk, rare across all chunks. |
| **Sentence-BERT** | A BERT model trained with siamese networks to turn a sentence into a vector (384-dimensional for MiniLM), so that similar meanings get close vectors. (Reimers & Gurevych 2019 [42]) |
| **all-MiniLM-L6-v2** | A small, fast SBERT model with 6 layers. It runs on CPU, which suits a college server. |
| **Cosine similarity** | Angle between vectors; 1 means the same meaning. |
| **Threshold θ = 0.78** | Above this, two questions count as duplicates. Chosen from the benchmark. |
| **Bloom's taxonomy** | L1 Remember, L2 Understand, L3 Apply, L4 Analyze, L5 Evaluate, L6 Create (revised by Anderson & Krathwohl, 2001). |
| **CO** | Course Outcome: what a student should be able to do after the course. Each question is mapped to one. |
| **Internal choice** | For example, Q11 OR Q12. Both are on the same CO, with mirrored (a)/(b) parts, so either choice is fair. |
| **OTP** | 6-digit e-mail code, valid 5 minutes, maximum 5 attempts. |
| **JWT** | Signed login token (HS256), valid 24 hours. |
| **bcrypt** | Slow, salted password hashing; passwords are never stored in plain text. |
| **Offline examiner engine** | Works without Gemini: a built-in question library plus templates built from the confirmed topics, and Python-checked numericals. |

### The eight validation rules (from `backend/app/services/validator.py`)
1. Total Marks Verification
2. Question Count & Pattern
3. Cross-Set Uniqueness & Similarity
4. Module Syllabus Coverage
5. Bloom's Taxonomy Balance
6. Difficulty Level Balance
7. Structural Equivalence Across Sets
8. Internal Choice Pair Uniqueness (CO-matched choice)

The code also adds Set Equivalence and a Bloom Distribution check.

---

## 3. Likely panel questions with answers

**Q1. What is new in your work? Isn't this just calling ChatGPT/Gemini?**
> No. The LLM is only one of eight stages. What's new is the complete pipeline around it: syllabus extraction, faculty-defined constraints (marks, module matrix, CO, Bloom), hybrid retrieval that limits the source text, cross-set uniqueness with automatic replacement, eight validation rules, and moderator approval. It even works with no LLM, using the offline engine.

**Q2. Why RAG and not fine-tuning?**
> Every course plan is different and changes every semester. Fine-tuning needs a large labelled dataset and retraining for each subject. RAG only needs the uploaded document, so it's cheaper, it updates instantly, and we can trace each question back to the chunk it came from.

**Q3. Why hybrid retrieval? Why 0.35 and 0.65?**
> TF-IDF is good at exact technical terms; SBERT is good at paraphrases. Combining them covers both. I gave meaning the larger weight because questions are usually phrased differently from the syllabus. The weights were set empirically. Tuning them on a larger dataset is future work.

**Q4. Why threshold 0.78?**
> From Table 5. Between 0.70 and 0.80, F1 was 1.00. Reworded duplicates scored 0.80 to 0.87, so a threshold above 0.80 starts missing them. 0.78 sits safely inside the perfect range, with a small margin below 0.80.

**Q5. 100% accuracy on only 10 pairs. Isn't that too small?**
> Yes, and I list it as a limitation. 10 pairs proves the method works and lets me compare thresholds, but not that it generalises. A larger labelled question set is my first future-work item. The more important point is the relative improvement: from F1 0.33 to 0.89 to 1.00.

**Q6. How do you prevent hallucination or off-syllabus questions?**
> Three layers: (1) the generator gets only the top 4 syllabus chunks as its allowed source; (2) a quality gate checks module and topic grounding and rejects banned stems; (3) the faculty reviews and the moderator approves. In addition, the faculty confirms the extracted syllabus before any generation.

**Q7. How do you ensure the sets are unique?**
> Every new question is compared with all earlier questions in all sets using Sentence-BERT cosine. If similarity ≥ 0.78, it's regenerated up to 4 times; if it's still similar, it's flagged for the faculty. Validation rule 3 checks this again on the final sets. New papers also avoid questions from the last five papers.

**Q8. How do you ensure the sets are equally difficult (fair)?**
> The same pattern, module matrix, Bloom counts and CO marks apply to every set. Later sets follow the first set's Bloom band slot by slot, and "Structural Equivalence Across Sets" checks this.

**Q9. How do you know the Bloom level is correct?**
> The level comes from the faculty's configuration, and the question is worded with exactly one verb from the faculty's verb table at that level. There's also a classifier that assigns L1–L6 with a reason. I'm honest that this isn't an independent expert check, which is listed in Discussion.

**Q10. What if Gemini is down or there's no API key?**
> The system falls back to the offline examiner engine automatically on any failed or malformed reply. *(Be honest if pressed: the results in this report were produced in offline mode, because no API key was configured on the demo laptop; the live Gemini path is tested with a simulated client.)*

**Q11. Data privacy: you send syllabus to Gemini?**
> Only the retrieved syllabus chunks are sent, not student data or the papers. Gemini is optional; the offline engine keeps everything local. A locally hosted LLM is planned as future work. The papers themselves are protected by OTP login, role-based access and approval-only export.

**Q12. How does extraction handle different course-plan formats?**
> The document is read into typed blocks (headings, paragraphs, tables), and each block is labelled with its section (outcomes, content, lesson plan, and so on). COs are taken only from the outcomes section and modules only from the content section. Scanned PDFs go through OCR: Tesseract, then RapidOCR. On the two real course plans, extraction reached 100% precision and recall for COs, modules, topics and subtopics.

**Q13. Why 250-word chunks with 50-word overlap?**
> 250 words is about one topic: big enough for context, small enough to stay focused. The overlap makes sure a concept split across a boundary still appears whole in one chunk.

**Q14. Why SQLite?**
> It's simple for a single-department deployment and testing. Through SQLAlchemy the same code runs on PostgreSQL (Docker) for production.

**Q15. How did you test the system?**
> With a pytest/unittest suite using FastAPI's test client: extraction tests on real and synthetic course plans (merged cells, Roman-numeral units, scanned PDF), end-to-end flow tests, OTP tests, and the duplicate-detection benchmark.

**Q16. What does the moderator actually do?**
> They see the paper with its validation results, check syllabus relevance, marks, CO and Bloom coverage and duplicates, then approve, send it back with comments, or reject it. Only approved papers can be exported.

**Q17. Difference from your base paper eBloomDQG?**
> eBloomDQG generates single questions aligned to a Bloom level using an encoder-decoder model. SmartQP takes the idea of Bloom alignment and extends it to complete papers: multiple sets, marks constraints, CO mapping, retrieval from the syllabus, validation and approval.

**Q18. What are the limitations?**
> Small benchmark (10 pairs); faculty review is still needed; Bloom and CO tags aren't independently verified; no answer keys; relying on external Gemini raises privacy concerns; offline quality is best for subjects with a built-in question library (deep learning, image processing); and SmartQP flags "diagram required" questions but does not draw diagrams.

**Q19. Can it generate MCQs or answer keys?**
> Not yet. Both are in Future Enhancements.

**Q20. How long does it take to generate a paper?**
> Answer with a figure you have timed yourself. Run one generation before the review and note the time. Don't guess.

---

## 4. Small issues in the slides to fix (or be ready for)

- **Figure numbers repeat:** "Figure 2" appears on slides 11 and 14, "Figure 4" on slides 15 and 20, and Figure 16 is missing on slide 22. A careful examiner may notice, so renumber them if you can.
- **Slide 13** is titled "Accuracy, Precision" but Table 5 also shows Recall and F1. Know those formulas (see slide 13 above).
- **Slide 6 notes** say "25 papers", but the reference list has 42 entries. If asked: 25 papers were surveyed for the literature review, and the rest are foundational references (Bloom, RAG, SBERT) and related work.
- **Slide 26** says "composite-score duplicate detection", while the results talk about Sentence-BERT. If asked: SBERT cosine is the main score, and word-based cosine plus Dice are the fallback when SBERT isn't available.

## 5. Delivery tips

- Practise once with a timer. Aim for 9:30 so you have a buffer.
- Speak slowly on slides 11, 14 and 23, and point at the diagram while you talk.
- If you don't know an answer, say: "That's a good point. I haven't evaluated that yet; it's a good direction for future work." Don't invent numbers.
- Keep the app open in a browser tab in case they ask for a demo.
