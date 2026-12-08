# 🎓 PWr & Wrocław Erasmus RAG Assistant — NLP Project

Este proyecto consiste en el desarrollo de un sistema **RAG (Retrieval-Augmented Generation)** para la asignatura de **Natural Language Processing (NLP)**. El objetivo es construir un asistente conversacional capaz de responder con precisión a las dudas administrativas, académicas, de transporte y de vida cotidiana de los estudiantes internacionales y de intercambio (Erasmus+) en la **Universidad Politécnica de Breslavia (Politechnika Wrocławska - PWr / Wrocław Tech)**, ampliado con información general de la **Universidad de Breslavia (Uniwersytet Wrocławski - UWr)** y del **Ayuntamiento de Breslavia (Wrocław)**.

Además de responder en lenguaje natural, el sistema está diseñado para **proporcionar enlaces directos de descarga** a documentos oficiales, presentaciones, normativas (PDF) y correos de contacto extraídos de las capas de anotaciones de los documentos de la universidad.

---

## 🎯 Objetivos del Sistema

1. **Cobertura del Benchmark de 50 Preguntas:** Responder de forma precisa a las 50 preguntas de evaluación divididas en 5 categorías temáticas.
2. **Preservación y Entrega de Enlaces Directos:** Extraer las URLs ocultas dentro de tablas y documentos PDF (capa `/Annots` -> `/URI`) para que el chatbot entregue en el chat el vínculo directo al archivo descargable (`File`, `Presentation`, `Link`) junto con la explicación.
3. **Procesamiento Multilingüe (Polaco $\rightarrow$ Inglés):** Integrar fuentes que solo existen en polaco (como el registro oficial de clubes estudiantiles *Koła Naukowe* o normativas municipales de transporte/reciclaje) traduciéndolas o indexándolas de forma cruzada para responder siempre en inglés.

---

## 📋 Benchmark de Evaluación (Las 50 Preguntas)

El sistema se evalúa frente al documento oficial de preguntas del proyecto (`Possible Questions.Project.pdf`), estructurado en 5 categorías:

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

## 🗂️ Fuentes de Datos y Corpus del RAG

### 1. Enlaces Base Proporcionados por el Profesor y sus Subárboles
* **Gobierno Estudiantil (Student Union - Samorząd Studencki PWr):**
  * Raíz: `https://samorzad.pwr.edu.pl/en/`
  * Derechos antes de exámenes: `https://samorzad.pwr.edu.pl/en/for-student/didactics-and-quality-of-education/know-your-rights-before-the-exam-session`
  * Guía de sesión de exámenes: `https://samorzad.pwr.edu.pl/en/for-student/didactics-and-quality-of-education/tame-the-exam-session`
  * Normativa explicada (*Tame the paragraph*): `https://samorzad.pwr.edu.pl/en/for-student/didactics-and-quality-of-education/tame-the-paragraph`
  * Reglamentos: `https://samorzad.pwr.edu.pl/en/for-student/didactics-and-quality-of-education/regulations`
  * Residencias de PWr: `https://samorzad.pwr.edu.pl/en/for-student/pwrs-dormitories`
  * Eventos: `https://samorzad.pwr.edu.pl/en/events`
* **Iniciativas y Organizaciones Estudiantiles (en polaco - requiere traducción en preprocesamiento):**
  * Raíz: `https://dwas.pwr.edu.pl/organizacje-studenckie/wykaz-uczelnianych-organizacji-studenckich`
  * Clubes científicos (*Koła naukowe*): `https://dwas.pwr.edu.pl/organizacje-studenckie/wykaz-uczelnianych-organizacji-studenckich/kola-naukowe`
  * Organizaciones estudiantiles: `https://dwas.pwr.edu.pl/organizacje-studenckie/wykaz-uczelnianych-organizacji-studenckich/organizacje-studenckie`
  * Agendas de cultura: `https://dwas.pwr.edu.pl/organizacje-studenckie/wykaz-uczelnianych-organizacji-studenckich/agendy-kultury`
* **Centro de Relaciones Internacionales (CRM PWr - Welcome Days & Erasmus Incoming):**
  * Tabla principal (*Students ABC*): `https://crm.pwr.edu.pl/en/international-students/welcome-days/important-information`
  * Primeros días y llegada: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/pre-arrival-first-days`
  * Durante la movilidad: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/during-the-mobility`
  * Oficinas de Decanato (*Dean's Offices*): `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/deans-offices`
  * Coordinadores de Facultad: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/faculty-departmental-coordinators`
  * Calendario académico y festivos: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/academic-calendar`
  * Normativa de estudios, ECTS y notas: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/study-regulations`
  * Alojamiento (residencias y privado): `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/accomodation`
  * Salud y seguro médico: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/health-care-insurance-information`
  * Información práctica (bancos, dinero, legalización de estancia): `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/practical-information`
  * Deportes (PE) e idiomas: `https://crm.pwr.edu.pl/en/international-students/exchange-erasmus/incoming/courses-in-english/physical-education-pe-sport`

---

### 2. Archivos Descargables y Enlaces Extraídos de `Important Information.pdf`
A partir del análisis de la capa `/Annots` del documento `Important Information _ Center for National and International Relations.pdf`, se extrajeron los siguientes recursos directos:

#### 📄 Documentos PDF Directos (Descargables)
1. **Presentación General de la Universidad (Contactos e iniciativas):**
   `https://crm.pwr.edu.pl/d/YGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUtAfnlaVB8/ewa_aktualizacja_info_10-26.pdf`
2. **Unite! European University Alliance (Presentación):**
   `https://crm.pwr.edu.pl/d/uGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpHfnhZXR8/uniteok.pdf`
3. **Biblioteca Universitaria (Cómo usar la biblioteca):**
   `https://crm.pwr.edu.pl/d/zGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUtAfH1bXB8/biblioteka.pdf`
4. **Sindicato de Estudiantes (Student's Union):**
   `https://crm.pwr.edu.pl/d/JGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpHfnxaWR8/su.pdf`
5. **Erasmus Student Network (ESN Wrocław Tech):**
   `https://crm.pwr.edu.pl/d/RGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUtAfH1bWh8/6_esn_wroclaw_tech.pdf`
6. **Beca del Rector (Rector's Scholarship - Reglas de asignación):**
   `https://crm.pwr.edu.pl/d/mGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpAf3RcXx8/informacje_o_stypendium_rektora.pdf`
7. **Residencias Universitarias (Dormitories - Check-in, normas y FAQs):**
   `https://crm.pwr.edu.pl/d/4GBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUtAfH1aXR8/akademiki.pdf`
8. **Cómo abrir una cuenta bancaria en Polonia (Instrucciones paso a paso):**
   `https://crm.pwr.edu.pl/d/sGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpAcH5VWx8/bank_account.pdf`
9. **Residencias Privadas en Wrocław (Precios e información práctica):**
   `https://crm.pwr.edu.pl/d/kGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpHe3hbWR8/privdorms.pdf`
10. **Registro, número PESEL y legalización de estancia:**
    `https://crm.pwr.edu.pl/d/eGBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpHe35cXx8/pesel_number_and_residence_registration.pdf`
11. **WroMigrant (Punto municipal de información para migrantes):**
    `https://crm.pwr.edu.pl/d/8GBUKOTtQKxVvB1h6GDxYBxZIQX96QU8OS39DVAhVVm8QRQxpXhsJFXkSGQcBBxNZBUpHfnlaXx8/wromigrant_in_english_for_pwr_2025pdf_compressed.pdf`

#### 🌐 Portales y Enlaces Directos de la Tabla `Important Information`
* **Formación obligatoria de Seguridad y Salud (OHS training):** `https://eportal.pwr.edu.pl/?lang=en`
* **Tour Virtual y Mapa del Campus:** `https://crm.pwr.edu.pl/en/home/virtual-tour` y `https://pwr.edu.pl/en/university/about-us/campus-map`
* **Centro de Apoyo Psicológico:** `https://dzd.pwr.edu.pl/en/help-and-support/psychological-counseling` (`m.kur@tnm.org.pl`)
* **Departamento de Accesibilidad y Discapacidad (DZD):** `https://dzd.pwr.edu.pl/en` y `https://dzd.pwr.edu.pl/en/accessibility-leaders/about-accessibility-leaders`
* **Oficina de Prácticas y Empleo (Career Office):** `https://biurokarier.pwr.edu.pl/en/` (`BiuroKarier@pwr.edu.pl`)
* **Correos clave de administración:**
  * Erasmus / Intercambios: `erasmus@pwr.edu.pl`
  * Biblioteca: `biblioteka@pwr.edu.pl`
  * Sindicato de Estudiantes: `samorzad@pwr.edu.pl`
  * ESN PWr: `president.pwr@esn.pl`
  * Residencias: `dds@pwr.edu.pl`
  * Apoyo a estudiantes internacionales (PESEL / estancia): `studentsupport@pwr.edu.pl`
  * WroMigrant: `wromigrant@wcrs.wroclaw.pl`

---

### 3. Documentación Oficial Adicional de PWr, UWr y Ciudad de Wrocław
* **Normativa y Administración PWr:**
  * Reglamento Oficial de Estudios (PDF): `https://pwr.edu.pl/en/students/study-regulations`
  * Calendario Académico Oficial: `https://pwr.edu.pl/en/students/academic-calendar`
  * Tasas académicas y pago de carné de estudiante ELS (22 PLN emisión / 33 PLN duplicado por pérdida): `https://wefim.pwr.edu.pl/en/students/studia-1-i-2-stopnia/oplaty`
  * Portal USOSweb (horarios, matrícula, certificados, cambio de datos): `https://web.usos.pwr.edu.pl/`
  * Soporte TI y contraseñas (DUI): `https://di.pwr.edu.pl/`
  * Biblioteca PWr: `https://biblioteka.pwr.edu.pl/en/`
  * Becas y Ayudas (DPS): `https://dps.pwr.edu.pl/`
* **Universidad de Breslavia (UWr) - Guía de Supervivencia en Inglés:**
  * Información útil para estudiantes internacionales (transporte, líneas nocturnas 240-259, alquileres, médicos, pérdida de documentos): `https://international.uni.wroc.pl/en/admission-full-degree-studies/useful-information-full-degree-students`
* **Transporte Público, Reciclaje y Emergencias en Wrocław:**
  * Descuentos estudiantiles MPK (50 %), abonos semestrales y bicicleta municipal WRM: `https://www.wroclaw.pl/dla-mieszkanca/rok-akademicki-2025-2026-znizki-dla-studentow-mpk`
  * Tarifas UrbanCard: `https://www.urbancard.pl/en`
  * Rutas y horarios en tiempo real: `https://jakdojade.pl/wroclaw` y `https://www.wroclaw.pl/rozklady-jazdy`
  * Oficina de Objetos Perdidos MPK: `https://www.wroclaw.pl/en/lost-and-found-office`
  * Teléfonos de Emergencia en Polonia (112, 999, 998, 997, 986): `https://www.wroclaw.pl/en/most-important-emergency-numbers-in-wroclaw`
  * Normas de reciclaje y separación de residuos (Ekosystem - 5 contenedores): `https://ekosystem.wroc.pl/segregacja-odpadow/jak-segregowac/`

---

## ⚙️ Arquitectura Técnica y Pipeline de Datos

### 1. Extracción de Hipervínculos Ocultos y Descarga (`Script/pwr_rag_extractor_and_downloader.py`)
Los documentos PDF tipo tabla (como `Important Information.pdf`) muestran palabras genéricas como `"File"`, `"Presentation"` o `"Link"`, guardando la URL real en la capa de anotaciones (`/Annots` $\rightarrow$ `/A` $\rightarrow$ `/URI`).

El script recorre **todos** los PDFs de `Documents/` y realiza tres pasos automáticos:

1. **Inspección de Coordenadas y Anotaciones (`extract_links_and_text_from_pdf`):** Extrae cada URI y la asocia con el texto de su misma fila comparando la coordenada vertical ($Y$) con una tolerancia de $\pm 22\text{ pt}$ (más un respaldo a la línea más cercana dentro de $80\text{ pt}$). La posición del texto se calcula con la **matriz compuesta** $cm \times tm$, no solo con `tm`: estos PDFs provienen de impresión web y su texto vive dentro de XObjects con traslación propia, por lo que usar `tm[5]` a secas dejaba sin contexto a la mitad de los enlaces.
2. **Descarga Selectiva (`download_pdf_resources`):** Solo descarga lo que **realmente es un PDF**, confirmado por la cabecera `Content-Type: application/pdf` o por la firma `%PDF-` del propio fichero. Los enlaces `/d/` de los portales de PWr no tienen extensión visible y muchos resultan ser `.docx` o `.xlsx`: esos **no se descargan** y se conservan únicamente como enlace directo. Los enlaces agrupan sus duplicados por URL y las descargas se cachean por hash, así que volver a ejecutar el script no repite el trabajo.
3. **Generación de Fichas de Recurso (`build_rag_chunks_with_links`):** Exporta un chunk breve por URL única con el campo `Direct Link / Download URL` en el texto y en `metadata`. El texto completo de los PDFs descargados **no** se incrusta aquí: se guarda en `extracted_text/` y lo trocea el chunker (ver sección 3), porque un PDF entero en un solo chunk llegaba a 20.733 caracteres, muy por encima de la ventana de un modelo de embeddings, y arrollaba al resto en la recuperación.

Tipos de recurso en `metadata.resource_type`: `pdf_file` (descargado, con texto indexado), `webpage`, `email`, `video`, `phone` y `unresolved_link` (enlace roto: 404/403, no debe ofrecerse como descarga).

### 2. Normalización Lingüística al Inglés (`Script/translate_to_english.py`)
**Todo el texto que se indexa está en inglés**, requisito del objetivo 3. El corpus original es multilingüe: 17 de los 36 PDFs anidados son reglamentos de tasas en polaco (*zarządzenie wewnętrzne*), 3 PDFs fuente están en polaco y 2 se guardaron en español por error de idioma de la web.

La traducción usa **Argos Translate** con modelos neuronales locales `pl→en` y `es→en`: sin API key, sin internet en ejecución y reproducible. Puntos clave de la implementación:

* **Detección por documento y por `topic`** con `langdetect` (semilla fija para que el resultado sea estable entre ejecuciones).
* **Protección de URLs y correos:** se enmascaran con marcadores antes de traducir y se restauran después, para que el modelo no altere los enlaces de descarga, que son el núcleo del proyecto.
* **La estructura nunca pasa por el traductor.** El modelo `es→en` convierte la barra vertical `|` en el número **124**, su código de carácter, y con marcadores repetidos llega a **truncar la frase entera** y devolver solo las primeras palabras. Se probaron seis marcadores alternativos y ninguno sobrevive. Por eso las celdas de tabla y los fragmentos de las filas de contexto (`row_context`, unidos por `|`) se traducen **uno a uno** y el separador se vuelve a poner después: si la estructura no entra en el modelo, no se corrompe. Esto corrigió artefactos tipo `p.124` que ya estaban en los datos.
* **Salvaguarda contra el truncado:** si una traducción queda por debajo del 40% de la longitud del original, se asume colapso del modelo y se conserva el texto original.
* **Doble umbral de confianza:** los `topic` son fragmentos de fila llenos de URLs (`"Website: | ... | Facebook: | ..."`) donde `langdetect` falla y marca como polaco o español texto que es inglés. Por encima de `0.80` de confianza se traduce directamente; entre `0.40` y `0.80` solo se traduce si hay **señal léxica** real del idioma (diacríticos exclusivos del polaco `ąćęłńśźż`, o al menos dos palabras función españolas). Esto evita destrozar filas en inglés como *"Time residence permit"*, que se detectaba como español con 0.44.
* **Caché en disco por hash** en `rag_dataset/translations_cache/`: la primera pasada traduce ~212.000 caracteres (unos 50 minutos de CPU) y las siguientes reutilizan el resultado.

Instalación de los modelos (una sola vez):
```bash
pip install pypdf langdetect argostranslate
python Script/translate_to_english.py --install
```

### 3. Troceado del Corpus e Índice Unificado (`Script/pwr_corpus_chunker.py`)
Convierte en chunks indexables el contenido propio de los 91 PDFs de `Documents/` y el de los 36 PDFs anidados descargados:

1. **Extracción página a página**, para poder citar el número de página en la respuesta.
2. **Eliminación de *boilerplate*:** estos PDFs son impresiones de páginas web, así que repiten menús, migas de pan y pies de página en cada hoja. Se descartan las líneas que aparecen en $\geq 40\%$ de las páginas de un documento (con mínimo de 3 y solo en documentos de 5 páginas o más, para que la frecuencia sea significativa), más un filtro de chrome conocido (cookies, "Strona 1 z 1", fechas de impresión).
3. **Normalización a inglés** por página, reutilizando la caché de traducción.
4. **Troceado sobre el flujo continuo del documento, no página a página.** Cada página se parte en unidades indivisibles (párrafos, o frases si el párrafo no cabe) etiquetadas con su número de página, y esas unidades se acumulan a lo largo de todo el documento hasta llenar 1.200 caracteres, con 200 de solape. Cada chunk hereda la página donde empieza. Trocear página a página dejaba **sin solape las fronteras de página**, y como el 84% de ellas no termina en punto, las frases partidas por un salto de hoja quedaban incompletas en ambos chunks: en `study_regulations_2026.pdf` había 9 reglas cortadas así. Se descartan los chunks de menos de 120 caracteres.
5. **Reconstrucción de tablas con `pdfplumber`.** La extracción de texto plano aplana las tablas y **destruye la correspondencia entre encabezado, fila y valor**. En el listado de precios de residencias, los nombres salían como líneas sueltas y cada fila mostraba dos importes para lo que parecían cuatro columnas, así que era imposible saber qué residencia costaba cuánto; encima, dos tablas con precios distintos quedaban pegadas. Un LLM leyendo eso puede afirmar un precio equivocado con total seguridad. Ahora las tablas con rejilla se vuelcan en **Markdown**, con el encabezado pegado a cada valor:
   * Solo se usa la estrategia **por líneas**; la estrategia por texto trata la página entera como una tabla y produce basura. Las tablas que la web ya renderizó como filas de texto (las tarifas de UrbanCard) no tienen rejilla y se quedan como texto plano, que ahí ya es correcto.
   * Se exigen **al menos dos columnas**, porque `pdfplumber` marca como tabla cualquier caja con borde.
   * Cada tabla entra como **una sola unidad** y, si no cabe en un chunk, se parte **repitiendo el encabezado**, para que ninguna fila quede huérfana de sus nombres de columna. El solape también se recorta si caería dentro de una tabla.
6. **Enlaces adjuntos al chunk:** cada chunk de contenido lleva en su cabecera las URLs incrustadas en su propia página (máximo 8, porque las páginas de horarios llegan a tener casi 100), y cada chunk de PDF anidado lleva su URL de descarga directa. Así el LLM puede citar el contenido y dar el enlace a la vez.

**Imágenes:** no hay OCR, así que lo que solo existe como imagen no se indexa. Afecta a 6 de 313 páginas (portadas, fotos de residencias y dos horarios en formato gráfico). El caso extremo es `application_for_registering_the_residence.pdf`, un escaneo cuyas 6 páginas dan 0 caracteres; ahí la degradación es la correcta, porque su ficha `link_resource` conserva la URL y el chatbot puede ofrecer la descarga aunque no cite el contenido.

Hay tres tipos de chunk en `metadata.chunk_type`:

| `chunk_type` | Qué es | Para qué sirve |
| --- | --- | --- |
| `link_resource` | Ficha breve de una URL única | Responder "dame el enlace / el PDF" |
| `document_content` | Contenido de los PDFs de `Documents/` | Responder con la explicación del procedimiento |
| `nested_pdf_content` | Contenido de los PDFs descargados | Detalle normativo (tasas, becas, residencias) |

```bash
python Script/pwr_corpus_chunker.py
```

### 4. Estructura de Carpetas del Proyecto
```text
.
├── projectContext.md
├── Documents/                         # 91 PDFs fuente (páginas y normativas guardadas en PDF)
├── Script/
│   ├── pwr_rag_extractor_and_downloader.py   # Paso 1: enlaces + descargas
│   ├── pwr_corpus_chunker.py                 # Paso 2: troceado + índice unificado
│   └── translate_to_english.py               # Capa de normalización a inglés (Argos Translate)
└── rag_dataset/
    ├── downloaded_pdfs/               # 36 PDFs secundarios descargados automáticamente
    ├── extracted_text/                # Texto de cada PDF descargado, ya en inglés
    ├── source_text_en/                # Traducción al inglés de los 5 PDFs fuente no ingleses
    ├── translations_cache/            # Caché de traducciones por hash
    ├── pwr_rag_index.json             # ←— ÍNDICE A CARGAR EN LA VECTOR DB (1.754 chunks)
    ├── pwr_rag_chunks.json            # Fichas de enlace (787)
    ├── pwr_corpus_chunks.json         # Chunks de contenido (967)
    ├── pwr_links_index.json           # Índice ligero de los 787 enlaces (solo metadatos)
    ├── translated_sources.json        # Qué PDFs fuente se tradujeron y desde qué idioma
    ├── pwr_important_info_with_links.md
    ├── run_log.txt
    └── corpus_log.txt
```

### 5. Ejecución del Pipeline Completo
```bash
pip install pypdf pdfplumber langdetect argostranslate
python Script/translate_to_english.py --install     # modelos pl->en y es->en, una sola vez
python Script/pwr_rag_extractor_and_downloader.py   # enlaces, descargas y fichas de recurso
python Script/pwr_corpus_chunker.py                 # troceado e índice unificado
```
Opciones del extractor:
* `--documents-dir RUTA`: usar otra carpeta de PDFs de origen.
* `--no-download`: solo extraer enlaces, sin descargar ningún PDF anidado.
* `--no-parse-downloaded`: no extraer el texto interno de los PDFs descargados, de forma que el RAG devuelva únicamente el enlace de descarga.
* `--no-translate`: dejar el polaco y el español sin normalizar (solo para depuración).

Opciones del chunker: `--no-translate` y `--no-tables` (desactiva la reconstrucción de tablas).

### 6. Resultado de la Última Ejecución
A partir de los 91 PDFs de `Documents/` se extrajeron **2.582 enlaces incrustados**, que corresponden a **787 URLs únicas**:

| Tipo | Cantidad | Tratamiento |
| --- | --- | --- |
| `webpage` | 667 | Solo enlace directo |
| `email` | 68 | Solo contacto |
| `pdf_file` | 36 | Descargado + texto indexado |
| `video` | 10 | Solo enlace directo |
| `unresolved_link` | 5 | Enlace roto, descartable |
| `phone` | 1 | Solo contacto |

Los 36 PDFs descargados ocupan unos 95 MB. Uno de ellos (`application_for_registering_the_residence.pdf`) es un formulario escaneado sin capa de texto, por lo que solo aporta su enlace de descarga.

**Estado lingüístico tras la normalización:** los 35 textos indexados de PDFs anidados están en inglés (17 traducidos desde el polaco), y los 5 PDFs fuente no ingleses tienen su versión inglesa en `source_text_en/`. Cada chunk registra su procedencia en `metadata.original_language` e `metadata.indexed_language`. Quedan unos pocos fragmentos etiquetados como polaco o español que son en realidad nombres propios no traducibles (paradas de tranvía, calles, enlaces de Facebook): traducirlos sería contraproducente, porque el estudiante necesita el nombre original para orientarse.

**Índice final (`pwr_rag_index.json`): 1.801 chunks**, todos en inglés.

| `chunk_type` | Chunks |
| --- | --- |
| `link_resource` | 787 |
| `document_content` | 577 (de los 91 PDFs, 313 páginas) |
| `nested_pdf_content` | 437 (de los 36 PDFs descargados) |

De ellos, **64 chunks en 20 documentos contienen tablas Markdown** reconstruidas.

Tamaño de chunk: mediana de 1.165 caracteres y máximo de 2.768, apto para cualquier modelo de embeddings. El máximo supera los 1.200 del troceado porque el límite se aplica al cuerpo y la cabecera añade el título, la página y hasta 8 URLs, que en los enlaces `/d/` de PWr son muy largas. El campo `metadata.char_count` guarda solo el cuerpo.

### 7. Validación de la Recuperación
Comprobaciones hechas sobre el índice final:

* **Continuidad:** 0 pares de chunks consecutivos sin solape (incluidas las fronteras de página) y números de página monótonos en los 91 documentos.
* **Integridad de tablas:** 0 chunks con filas de tabla sin encabezado y 0 chunks con el artefacto `124` del traductor.
* **Recuperación BM25:** las preguntas del benchmark devuelven las fuentes correctas. *"how to open a bank account"* devuelve `bank_account.pdf` y su ficha de enlace; *"miss an examination because of illness"* devuelve `study_regulations_2026`; *"transfer and recognition of ECTS points"* devuelve el reglamento p.16; *"psychological support"* devuelve el enlace de `dzd.pwr.edu.pl`; *"price of a single room in a student dormitory"* devuelve las dos tablas Markdown del listado de precios.
* **Cobertura:** todos los temas de las 50 preguntas tienen material en el índice, salvo los huecos anotados abajo.

### 8. Pendiente
* **Cobertura floja en las preguntas 41 y 42** (tiendas de alimentación y restaurantes asequibles cerca del campus): apenas hay material en el corpus, solo menciones a comedores universitarios. Conviene añadir alguna fuente. El reciclaje (pregunta 49) también va justo, con ~10 chunks: falta guardar `ekosystem.wroc.pl/segregacja-odpadow` como PDF en `Documents/`.
* **Construir la base vectorial** cargando `pwr_rag_index.json` en Chroma, Qdrant o FAISS, y conectar el *system prompt* de abajo.
* Considerar **recuperación híbrida** (BM25 + denso): las fichas `link_resource` son cortas y se benefician del léxico, mientras que el contenido explicativo funciona mejor con embeddings densos.

---

## 🤖 Configuración del System Prompt para el Chatbot RAG

Para garantizar que el modelo generativo (LLM) entregue siempre los vínculos de descarga y correos oficiales cuando responda en el chat, se debe utilizar el siguiente **System Prompt**:

```text
You are an academic and student-life assistant for international and Erasmus+ students at Wrocław University of Science and Technology (Wrocław Tech / PWr) and the city of Wrocław.
Answer the user's question clearly and accurately using ONLY the provided retrieved context.

CRITICAL INSTRUCTIONS FOR LINKS AND CONTACTS:
1. Whenever the retrieved context contains a "Direct Link / Download URL", a web portal URL, or an official email address relevant to the user's question, you MUST include the exact clickable link in Markdown format (e.g., [Download Official Guide](URL)) and the email address in your response.
2. If the user asks how to perform a procedure (e.g., opening a bank account, checking dormitories, or applying for a scholarship), explain the steps found in the context AND provide the direct link to download the corresponding file or presentation.
```