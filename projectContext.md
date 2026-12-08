# PWr & Wrocław Erasmus RAG Assistant — NLP Project

This project builds a **RAG (Retrieval-Augmented Generation)** system for the **Natural Language Processing (NLP)** course. The goal is a conversational assistant that answers administrative, academic, transport, and everyday-life questions from international and exchange (Erasmus+) students at **Wrocław University of Science and Technology (Politechnika Wrocławska — PWr / Wrocław Tech)**, with additional coverage of the **University of Wrocław (Uniwersytet Wrocławski — UWr)** and the **City of Wrocław**.

Besides answering in natural language, the system is designed to **return direct download links** to official documents, presentations, regulations (PDF), and contact emails extracted from the annotation layers of university documents.

---

## System Goals

1. **Coverage of the 50-question benchmark:** Answer accurately the 50 evaluation questions across 5 thematic categories.
2. **Preserve and deliver direct links:** Extract hidden URLs inside tables and PDF documents (`/Annots` → `/URI`) so the chatbot returns the clickable download link (`File`, `Presentation`, `Link`) together with the explanation.
3. **Multilingual processing (Polish → English):** Integrate sources that exist only in Polish (e.g. the official student-club registry *Koła Naukowe*, or municipal transport/recycling rules) by translating or cross-indexing them so answers are always in English.

---

## Evaluation Benchmark (50 Questions)

The system is evaluated against the official project question list (`Possible Questions.Project.pdf`), structured in 5 categories:

### Category 1: University administration and student documentation
1. How do I obtain my student ID card at Wrocław University of Science and Technology?
2. What should I do if I lose my student ID card?
3. How can I obtain a certificate confirming that I am a student?
4. Where can I find the university's academic calendar?
5. How can I check my course registration and timetable?
6. What should I do if I have a problem registering for a course?
7. How can I contact the appropriate university administrative office?
8. How do I update my personal details in the university system?
9. What should I do if I miss an examination because of illness?
10. How can I get information about my faculty and the various offices?
11. Where can I find information about tuition fees and payment deadlines?

### Category 2: University procedures and academic support
11. How do I access the university's student portal?
12. How can I reset my student portal password?
13. Where can I find information about examination regulations?
14. How can I apply for a leave of absence from my studies?
15. What is the procedure for changing my study programme?
16. How do I pay my Academic fees?
17. How can I find information about scholarships available to students?
18. Where can I get help if I have difficulties with a course?
19. How do I access university library services?
20. How can I find information about student exchange programmes such as Erasmus+?
21. Where can I find information about student organisations and campus events?

### Category 3: Transportation and getting around Wrocław
21. How can I travel from my accommodation to Wrocław University of Science and Technology by public transport?
22. How do I find the nearest tram or bus stop to the university campus?
23. Where can I check current tram and bus timetables in Wrocław?
24. How can I buy a public transport ticket in Wrocław?
25. What public transport discounts are available to eligible university students?
26. How can I apply for or use a semester public transport ticket?
27. What should I do if I miss my tram or bus?
28. Where can I find information on bikes and scooters on campus?
29. What public transport options are available late at night?
30. How can I report a lost item on a Wrocław tram or bus?

### Category 4: Student services and campus facilities
31. Where can I find the university library, and how do I use its services?
32. How can I find computer laboratories and other study facilities on campus?
33. Where can I find information about university accommodation or student dormitories?
34. How can I contact the university's international student support office?
35. Where can I find information about student clubs, societies and extracurricular activities?
36. How can I find information about sports facilities and activities available to students?
37. Where can I find information about psychological support or student counselling?
38. How can I find information about scholarships and financial support?
39. Where can I find information about internships and career services for students?
40. How can I find accessible campus facilities and support for students with disabilities?

### Category 5: Everyday student life in Wrocław
41. Where can I find affordable grocery shops near the university campus?
42. How can I find affordable restaurants and places to eat near the university?
43. Where can I find affordable stationery, textbooks and other study materials?
44. How can I find pharmacies near my accommodation or the university?
45. Where can I find healthcare facilities and information about accessing medical services as a student?
46. How can I find information about opening a bank account in Poland as an international student?
47. Where can I find reliable websites for searching for student accommodation in Wrocław?
48. How can I compare accommodation options based on rent, location and transport access?
49. Where can I find information about waste sorting and recycling rules in Wrocław?
50. What emergency numbers and official assistance services should students know in Poland?

---

## Data Sources and RAG Corpus

### 1. Base links provided by the lecturer and their subtrees
* **Student Union (Samorząd Studencki PWr):**
  * Root: `https://samorzad.pwr.edu.pl/en/`
  * Rights before exams: `https://samorzad.pwr.edu.pl/en/for-student/didactics-and-quality-of-education/know-your-rights-before-the-exam-session`
  * Exam-session guide: `https://samorzad.pwr.edu.pl/en/for-student/didactics-and-quality-of-education/tame-the-exam-session`
  * Regulations explained (*Tame the paragraph*): `https://samorzad.pwr.edu.pl/en/for-student/didactics-and-quality-of-education/tame-the-paragraph`
  * Regulations: `https://samorzad.pwr.edu.pl/en/for-student/didactics-and-quality-of-education/regulations`
  * PWr dormitories: `https://samorzad.pwr.edu.pl/en/for-student/pwrs-dormitories`
  * Events: `https://samorzad.pwr.edu.pl/en/events`
* **Student initiatives and organisations (Polish — needs preprocessing translation):**
  * Root: `https://dwas.pwr.edu.pl/organizacje-studenckie/wykaz-uczelnianych-organizacji-studenckich`
  * Scientific clubs (*Koła naukowe*): `https://dwas.pwr.edu.pl/organizacje-studenckie/wykaz-uczelnianych-organizacji-studenckich/kola-naukowe`
  * Student organisations: `https://dwas.pwr.edu.pl/organizacje-studenckie/wykaz-uczelnianych-organizacji-studenckich/organizacje-studenckie`
  * Cultural agendas: `https://dwas.pwr.edu.pl/organizacje-studenckie/wykaz-uczelnianych-organizacji-studenckich/agendy-kultury`
* **International Relations Center (CRM PWr — Welcome Days & Erasmus Incoming):**
  * Main table (*Students ABC*): `https://crm.pwr.edu.pl/en/international-students/welcome-days/important-information`
  * Pre-arrival and first days: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/pre-arrival-first-days`
  * During the mobility: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/during-the-mobility`
  * Dean's offices: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/deans-offices`
  * Faculty / departmental coordinators: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/faculty-departmental-coordinators`
  * Academic calendar and holidays: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/academic-calendar`
  * Study regulations, ECTS and grades: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/study-regulations`
  * Accommodation (dorms and private): `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/accomodation`
  * Health care and insurance: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/health-care-insurance-information`
  * Practical information (banks, money, residence legalisation): `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/practical-information`
  * Sports (PE) and languages: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/courses-in-english/physical-education-pe-sport`

---

### 2. Downloadable files and links extracted from `Important Information.pdf`
From the `/Annots` layer of `Important Information _ Center for National and International Relations.pdf`, the following direct resources were extracted:

#### Direct PDF documents (downloadable)
1. **General university presentation (contacts and initiatives):**
   `https://crm.pwr.edu.pl/d/YGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUtAfnlaVB8/ewa_aktualizacja_info_10-26.pdf`
2. **Unite! European University Alliance (presentation):**
   `https://crm.pwr.edu.pl/d/uGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpHfnhZXR8/uniteok.pdf`
3. **University library (how to use the library):**
   `https://crm.pwr.edu.pl/d/zGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUtAfH1bXB8/biblioteka.pdf`
4. **Student's Union:**
   `https://crm.pwr.edu.pl/d/JGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpHfnxaWR8/su.pdf`
5. **Erasmus Student Network (ESN Wrocław Tech):**
   `https://crm.pwr.edu.pl/d/RGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUtAfH1bWh8/6_esn_wroclaw_tech.pdf`
6. **Rector's Scholarship (allocation rules):**
   `https://crm.pwr.edu.pl/d/mGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpAf3RcXx8/informacje_o_stypendium_rektora.pdf`
7. **University dormitories (check-in, rules and FAQs):**
   `https://crm.pwr.edu.pl/d/4GBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUtAfH1aXR8/akademiki.pdf`
8. **How to open a bank account in Poland (step-by-step):**
   `https://crm.pwr.edu.pl/d/sGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpAcH5VWx8/bank_account.pdf`
9. **Private dormitories in Wrocław (prices and practical information):**
   `https://crm.pwr.edu.pl/d/kGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpHe3hbWR8/privdorms.pdf`
10. **Registration, PESEL number and residence legalisation:**
    `https://crm.pwr.edu.pl/d/eGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpHe35cXx8/pesel_number_and_residence_registration.pdf`
11. **WroMigrant (municipal information point for migrants):**
    `https://crm.pwr.edu.pl/d/8GBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpHfnlaXx8/wromigrant_in_english_for_pwr_2025pdf_compressed.pdf`

#### Portals and direct links from the `Important Information` table
* **Mandatory OHS training:** `https://eportal.pwr.edu.pl/?lang=en`
* **Virtual tour and campus map:** `https://crm.pwr.edu.pl/en/home/virtual-tour` and `https://pwr.edu.pl/en/university/about-us/campus-map`
* **Psychological counselling center:** `https://dzd.pwr.edu.pl/en/help-and-support/psychological-counseling` (`m.kur@tnm.org.pl`)
* **Accessibility and Disability Department (DZD):** `https://dzd.pwr.edu.pl/en` and `https://dzd.pwr.edu.pl/en/accessibility-leaders/about-accessibility-leaders`
* **Career Office:** `https://biurokarier.pwr.edu.pl/en/` (`BiuroKarier@pwr.edu.pl`)
* **Key administration emails:**
  * Erasmus / exchanges: `erasmus@pwr.edu.pl`
  * Library: `biblioteka@pwr.edu.pl`
  * Student Union: `samorzad@pwr.edu.pl`
  * ESN PWr: `president.pwr@esn.pl`
  * Dormitories: `dds@pwr.edu.pl`
  * International student support (PESEL / residence): `studentsupport@pwr.edu.pl`
  * WroMigrant: `wromigrant@wcrs.wroclaw.pl`

---

### 3. Additional official documentation from PWr, UWr and the City of Wrocław
* **PWr regulations and administration:**
  * Official Study Regulations (PDF): `https://pwr.edu.pl/en/students/study-regulations`
  * Official academic calendar: `https://pwr.edu.pl/en/students/academic-calendar`
  * Academic fees and ELS student ID payment (22 PLN issue / 33 PLN duplicate if lost): `https://wefim.pwr.edu.pl/en/students/studia-1-i-2-stopnia/oplaty`
  * USOSweb portal (timetables, registration, certificates, personal data): `https://web.usos.pwr.edu.pl/`
  * IT support and passwords (DUI): `https://di.pwr.edu.pl/`
  * PWr Library: `https://biblioteka.pwr.edu.pl/en/`
  * Scholarships and aid (DPS): `https://dps.pwr.edu.pl/`
* **University of Wrocław (UWr) — English survival guide:**
  * Useful information for international students (transport, night lines 240–259, rentals, doctors, lost documents): `https://international.uni.wroc.pl/en/admission-full-degree-studies/useful-information-full-degree-students`
* **Public transport, recycling and emergencies in Wrocław:**
  * MPK student discounts (50%), semester passes and municipal bike WRM: `https://www.wroclaw.pl/dla-mieszkanca/rok-akademicki-2025-2026-znizki-dla-studentow-mpk`
  * UrbanCard fares: `https://www.urbancard.pl/en`
  * Live routes and timetables: `https://jakdojade.pl/wroclaw` and `https://www.wroclaw.pl/rozklady-jazdy`
  * MPK Lost-and-Found Office: `https://www.wroclaw.pl/en/lost-and-found-office`
  * Emergency numbers in Poland (112, 999, 998, 997, 986): `https://www.wroclaw.pl/en/most-important-emergency-numbers-in-wroclaw`
  * Waste sorting and recycling rules (Ekosystem — 5 bins): `https://ekosystem.wroc.pl/segregacja-odpadow/jak-segregowac/`

---

## Technical Architecture and Data Pipeline

### 1. Hidden hyperlink extraction and download (`Script/pwr_rag_extractor_and_downloader.py`)
Table-like PDF documents (such as `Important Information.pdf`) show generic words like `"File"`, `"Presentation"` or `"Link"`, while the real URL lives in the annotation layer (`/Annots` → `/A` → `/URI`).

The script walks **all** PDFs in `Documents/` and performs three automatic steps:

1. **Coordinate and annotation inspection (`extract_links_and_text_from_pdf`):** Extracts each URI and pairs it with the text on the same row by comparing the vertical coordinate ($Y$) with a tolerance of $\pm 22\text{ pt}$ (plus a fallback to the nearest line within $80\text{ pt}$). Text position is computed with the **composed matrix** $cm \times tm$, not `tm` alone: these PDFs come from web printing and text lives inside XObjects with their own translation, so using bare `tm[5]` left about half of the links without context.
2. **Selective download (`download_pdf_resources`):** Downloads only what is **really a PDF**, confirmed by `Content-Type: application/pdf` or the `%PDF-` file signature. PWr portal `/d/` links often have no visible extension and many turn out to be `.docx` or `.xlsx`: those are **not downloaded** and are kept only as direct links. Duplicates are grouped by URL and downloads are cached by hash, so re-running the script does not repeat work.
3. **Resource card generation (`build_rag_chunks_with_links`):** Exports a short chunk per unique URL with `Direct Link / Download URL` in the text and in `metadata`. Full text of downloaded PDFs is **not** embedded here: it is stored in `extracted_text/` and chunked by the chunker (see section 3), because a whole PDF in one chunk reached 20,733 characters, far above a typical embedding-model window, and overwhelmed retrieval.

`metadata.resource_type` values: `pdf_file` (downloaded, with indexed text), `webpage`, `email`, `video`, `phone`, and `unresolved_link` (broken link: 404/403; must not be offered as a download).

### 2. Linguistic normalization to English (`Script/translate_to_english.py`)
**All indexed text is in English**, as required by goal 3. The original corpus is multilingual: 17 of the 36 nested PDFs are Polish fee regulations (*zarządzenie wewnętrzne*), 3 source PDFs are Polish, and 2 were saved in Spanish due to a website language error.

Translation uses **Argos Translate** with local neural models `pl→en` and `es→en`: no API key, no internet at runtime, and reproducible. Implementation highlights:

* **Detection per document and per `topic`** with `langdetect` (fixed seed for stable results across runs).
* **URL and email protection:** masked with placeholders before translation and restored afterwards, so the model does not alter download links, which are central to the project.
* **Structure never enters the translator.** The `es→en` model turns the vertical bar `|` into the number **124** (its character code) and, with repeated markers, can **truncate the whole sentence** to the first words. Six alternative markers were tried; none survive. Therefore table cells and context-row fragments (`row_context`, joined by `|`) are translated **one by one** and the separator is reattached afterwards: if structure never enters the model, it cannot be corrupted. This fixed `p.124`-style artefacts already present in the data.
* **Truncation safeguard:** if a translation is shorter than 40% of the original length, model collapse is assumed and the original text is kept.
* **Two-level confidence threshold:** `topic` values are often row fragments full of URLs (`"Website: | ... | Facebook: | ..."`) where `langdetect` fails and labels English as Polish or Spanish. Above `0.80` confidence, translate directly; between `0.40` and `0.80`, translate only if there is real **lexical signal** (Polish-only diacritics `ąćęłńśźż`, or at least two Spanish function words). This avoids destroying English rows such as *"Time residence permit"*, which was detected as Spanish at 0.44.
* **On-disk cache by hash** in `rag_dataset/translations_cache/`: the first pass translates ~212,000 characters (~50 minutes of CPU); later runs reuse the cache.

Install the models once:
```bash
pip install pypdf langdetect argostranslate
python Script/translate_to_english.py --install
```

### 3. Corpus chunking and unified index (`Script/pwr_corpus_chunker.py`)
Turns the content of the 91 PDFs in `Documents/` and the 36 downloaded nested PDFs into indexable chunks:

1. **Page-by-page extraction**, so answers can cite page numbers.
2. **Boilerplate removal:** these PDFs are prints of web pages, so menus, breadcrumbs and footers repeat on every sheet. Lines that appear on $\geq 40\%$ of a document’s pages are dropped (minimum count 3, and only for documents with 5+ pages so frequency is meaningful), plus a filter for known web chrome (cookies, "Strona 1 z 1", print dates).
3. **Normalization to English** per page, reusing the translation cache.
4. **Chunking on the continuous document stream, not page by page.** Each page is split into indivisible units (paragraphs, or sentences if a paragraph does not fit) tagged with their page number; units accumulate across the whole document up to 1,200 characters with 200 overlap. Each chunk inherits the page where it starts. Page-by-page chunking left **no overlap at page boundaries**, and because 84% of pages do not end with a period, sentences split by a page break were incomplete in both chunks: `study_regulations_2026.pdf` had 9 rules cut that way. Chunks shorter than 120 characters are discarded.
5. **Table reconstruction with `pdfplumber`.** Plain-text extraction flattens tables and **destroys the header / row / value correspondence**. In the dormitory price list, names appeared as loose lines and each row showed two amounts that looked like four columns, so it was impossible to know which dorm cost what; two tables with different prices were also glued together. An LLM reading that can state a wrong price with full confidence. Grid tables are now dumped as **Markdown**, with the header attached to each value:
   * Only the **line** strategy is used; the text strategy treats the whole page as a table and produces garbage. Tables already rendered as text rows (UrbanCard fares) have no grid and stay as plain text, which is correct there.
   * At least **two columns** are required, because `pdfplumber` marks any bordered box as a table.
   * Each table enters as **one unit** and, if it does not fit in a chunk, is split while **repeating the header**, so no data row loses its column names. Overlap is also trimmed if it would fall inside a table.
6. **Links attached to the chunk:** each content chunk carries in its header the URLs embedded on its own page (max 8, because timetable pages can have almost 100), and each nested-PDF chunk carries its direct download URL. The LLM can therefore cite content and give the link together.

**Images:** there is no OCR, so content that exists only as an image is not indexed. This affects 6 of 313 pages (covers, dorm photos, and two graphic timetables). The extreme case is `application_for_registering_the_residence.pdf`, a scan whose 6 pages yield 0 characters; degradation is correct there because its `link_resource` card still keeps the URL and the chatbot can offer the download even without citing body text.

Three chunk types in `metadata.chunk_type`:

| `chunk_type` | What it is | What it is for |
| --- | --- | --- |
| `link_resource` | Short card for a unique URL | Answer “give me the link / the PDF” |
| `document_content` | Content from `Documents/` PDFs | Answer with the procedure explanation |
| `nested_pdf_content` | Content from downloaded PDFs | Regulatory detail (fees, scholarships, dorms) |

```bash
python Script/pwr_corpus_chunker.py
```

### 4. Project folder structure
```text
.
├── projectContext.md
├── requirements.txt
├── .env.example
├── Documents/                         # 91 source PDFs (pages and regulations saved as PDF)
├── Script/
│   ├── pwr_rag_extractor_and_downloader.py   # Step 1: links + downloads
│   ├── pwr_corpus_chunker.py                 # Step 2: chunking + unified index
│   └── translate_to_english.py               # English normalization layer (Argos Translate)
├── app/                               # FastAPI RAG backend
│   ├── main.py                        # Serves StudentLife + POST /api/ask
│   └── rag/                           # Chroma + BM25 hybrid retrieval + Groq
├── studentlife/                       # Static multi-page frontend
└── rag_dataset/
    ├── downloaded_pdfs/               # 36 secondary PDFs downloaded automatically
    ├── extracted_text/                # Text of each downloaded PDF, already in English
    ├── source_text_en/                # English translations of the 5 non-English source PDFs
    ├── translations_cache/            # Translation cache by hash
    ├── chroma/                        # Persistent Chroma vectors (local, regenerable)
    ├── pwr_rag_index.json             # ← INDEX TO LOAD INTO THE VECTOR DB (1,801 chunks)
    ├── pwr_rag_chunks.json            # Link cards (787)
    ├── pwr_corpus_chunks.json         # Content chunks (967)
    ├── pwr_links_index.json           # Lightweight index of the 787 links (metadata only)
    ├── translated_sources.json        # Which source PDFs were translated and from which language
    └── pwr_important_info_with_links.md
```

### 5. Running the full pipeline
```bash
pip install -r requirements.txt
pip install pypdf pdfplumber langdetect argostranslate
python Script/translate_to_english.py --install     # pl->en and es->en models, once
python Script/pwr_rag_extractor_and_downloader.py   # links, downloads and resource cards
python Script/pwr_corpus_chunker.py                 # chunking and unified index
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Extractor options:
* `--documents-dir PATH`: use another source PDF folder.
* `--no-download`: only extract links, without downloading nested PDFs.
* `--no-parse-downloaded`: do not extract body text from downloaded PDFs, so the RAG returns only the download link.
* `--no-translate`: leave Polish and Spanish unnormalized (debugging only).

Chunker options: `--no-translate` and `--no-tables` (disable table reconstruction).

### 6. Result of the latest run
From the 91 PDFs in `Documents/`, **2,582 embedded links** were extracted, corresponding to **787 unique URLs**:

| Type | Count | Handling |
| --- | --- | --- |
| `webpage` | 667 | Direct link only |
| `email` | 68 | Contact only |
| `pdf_file` | 36 | Downloaded + text indexed |
| `video` | 10 | Direct link only |
| `unresolved_link` | 5 | Broken link, discardable |
| `phone` | 1 | Contact only |

The 36 downloaded PDFs occupy about 95 MB. One of them (`application_for_registering_the_residence.pdf`) is a scanned form with no text layer, so it only contributes its download link.

**Language status after normalization:** all 35 indexed nested-PDF texts are in English (17 translated from Polish), and the 5 non-English source PDFs have English versions in `source_text_en/`. Each chunk records provenance in `metadata.original_language` and `metadata.indexed_language`. A few fragments remain labelled Polish or Spanish that are actually non-translatable proper names (tram stops, streets, Facebook links): translating them would be counterproductive, because students need the original name to navigate.

**Final index (`pwr_rag_index.json`): 1,801 chunks**, all in English.

| `chunk_type` | Chunks |
| --- | --- |
| `link_resource` | 787 |
| `document_content` | 577 (from the 91 PDFs, 313 pages) |
| `nested_pdf_content` | 437 (from the 36 downloaded PDFs) |

Of these, **64 chunks across 20 documents contain reconstructed Markdown tables**.

Chunk size: median 1,165 characters and max 2,768, suitable for any embedding model. The max exceeds the 1,200 chunking limit because the limit applies to the body while the header adds title, page and up to 8 URLs, and PWr `/d/` links are very long. `metadata.char_count` stores body length only.

### 7. Retrieval validation
Checks on the final index:

* **Continuity:** 0 pairs of consecutive chunks without overlap (including page boundaries) and monotonic page numbers across the 91 documents.
* **Table integrity:** 0 chunks with header-less table rows and 0 chunks with the translator `124` artefact.
* **BM25 retrieval:** benchmark questions return the right sources. *"how to open a bank account"* returns `bank_account.pdf` and its link card; *"miss an examination because of illness"* returns `study_regulations_2026`; *"transfer and recognition of ECTS points"* returns the regulations p.16; *"psychological support"* returns the `dzd.pwr.edu.pl` link; *"price of a single room in a student dormitory"* returns both Markdown price tables.
* **Coverage:** all 50 question topics have material in the index, except the gaps noted below.

### 8. Online RAG application
* Hybrid retrieval is implemented in `app/rag/`: **20** Chroma candidates + **20** BM25 candidates fused with **RRF**, then the top **6** chunks are sent to Groq (`openai/gpt-oss-120b` by default).
* FastAPI serves the StudentLife frontend from `studentlife/` and answers `POST /api/ask` with JSON `{ answer, answer_html, sources, error }`.
* Weak coverage remains on questions **41 and 42** (affordable groceries and restaurants near campus): the corpus mostly mentions university canteens. Recycling (question 49) is also thin (~10 chunks): consider saving `ekosystem.wroc.pl/segregacja-odpadow` as a PDF in `Documents/`.

---

## System Prompt Configuration for the RAG Chatbot

To ensure the generative model (LLM) always returns official download links and emails when answering in chat, use the following **system prompt** (also defined in `app/rag/generate.py`):

```text
You are an academic and student-life assistant for international and Erasmus+ students at Wrocław University of Science and Technology (Wrocław Tech / PWr) and the city of Wrocław.
Answer the user's question clearly and accurately using ONLY the provided retrieved context.

CRITICAL INSTRUCTIONS FOR LINKS AND CONTACTS:
1. Whenever the retrieved context contains a "Direct Link / Download URL", a web portal URL, or an official email address relevant to the user's question, you MUST include the exact clickable link in Markdown format (e.g., [Download Official Guide](URL)) and the email address in your response.
2. If the user asks how to perform a procedure (e.g., opening a bank account, checking dormitories, or applying for a scholarship), explain the steps found in the context AND provide the direct link to download the corresponding file or presentation.
3. If the context is insufficient, say so briefly and point to any related official link found in the context. Do not invent URLs, emails, fees, or deadlines.
4. Answer in English.
```
