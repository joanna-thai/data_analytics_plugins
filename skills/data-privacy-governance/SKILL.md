---
name: data-privacy-governance
description: >-
  Handle personal and sensitive data (PII, PHI, PCI, special-category data)
  safely during analysis: classify data, minimise columns, aggregate with
  small-cell suppression thresholds, pseudonymise with salted/keyed hashing,
  understand anonymisation vs pseudonymisation and k-anonymity, apply quick
  GDPR / UK GDPR / CCPA-CPRA / HIPAA guidance (not legal advice), least-privilege
  access, masking policies in warehouses, lineage and documentation, and never
  paste row-level sensitive data into prompts or reports. Includes a PII scanner
  for CSV/text files. Use when data contains customer, patient, employee or
  payment details; when the user asks to anonymise, mask, de-identify, hash or
  share data; before exporting or publishing results; or when asked about GDPR,
  HIPAA, PII, PHI, PCI, consent or data retention in an analysis.
---

# Data privacy & governance for analysts

Get the analysis done with the **least sensitive data necessary**, and make
sure nothing identifying leaves the governed environment — including into the
agent's own context window.

## Project context first

Read the **Sensitive data** section of `DATA_CONTEXT.md` (classes present,
aggregation thresholds, where outputs may go) and any data-classification tags
in the warehouse or dbt `meta`. If the section is empty and the data looks
personal, ask before proceeding and suggest `/da-setup` to record the rules.
This guidance is general, not legal advice — the organisation's DPO / privacy /
compliance team has the final word.

## Workflow

1. **Discover & classify** before analysing.
   ```bash
   python3 <this-skill-dir>/scripts/pii_scan.py path/to/extract.csv     # masked samples only
   ```
   In the warehouse, classify by column metadata instead of reading values:
   Snowflake `SYSTEM$CLASSIFY` / `EXTRACT_SEMANTIC_CATEGORIES`, BigQuery/Dataplex
   sensitive data protection (DLP), Databricks Unity Catalog tags, Purview for
   Microsoft stacks. Classify each column using the table in
   [references/privacy-techniques.md](references/privacy-techniques.md#classification).
2. **Minimise.** Select only the columns the question needs. Replace direct
   identifiers with keys; generalise quasi-identifiers (birth date → age band,
   postcode → district/region, timestamp → date or week). Filter to the needed
   population and period.
3. **Process in place.** Run heavy aggregation inside the warehouse; pull
   aggregates, not rows, into notebooks, spreadsheets, or the agent's context.
4. **Pseudonymise** identifiers that must be kept for joins with a **keyed hash**
   (HMAC-SHA-256 with a secret held in a secret manager), not a plain or
   unsalted hash. Keep the key out of code, notebooks and `DATA_CONTEXT.md`.
5. **Protect outputs.** Apply small-cell suppression (default: suppress or
   combine cells with < 10 individuals unless the context file sets another
   threshold), round where needed, check for re-identification via differencing
   (two overlapping tables that subtract to a small group).
6. **Document**: purpose, data used, legal basis/approval reference, retention,
   where outputs are stored, and who has access. Add lineage (dbt docs, catalogue).
7. **Clean up** local extracts when done; don't leave PII in `/tmp`, notebook
   outputs, git history or chat transcripts.

## Rules for the agent

* **Never paste, print or echo row-level sensitive values** into the conversation,
  commit messages, reports or logs. Inspect with counts, distributions, null
  rates, and masked samples (`pii_scan.py`, `LEFT(col,1) || '***'`).
* Prefer `SELECT COUNT(*), COUNT(DISTINCT x)` and schema queries over `SELECT *`
  on tables with personal data; use `LIMIT` with masked columns when you must look.
* Don't send personal data to external services or APIs (including other LLMs,
  pastebins, public notebooks) unless the user confirms it is approved.
* Never commit credentials, extracts or `.env` files; check `.gitignore`.
* When the user requests something that looks like re-identification, profiling
  of individuals without a clear lawful purpose, or circumventing access
  controls, stop and ask about authorisation.

## Key concepts (short)

| Concept | Meaning | Still personal data? |
|---------|---------|----------------------|
| Direct identifier | name, email, phone, government ID, account number | yes |
| Quasi-identifier | DOB, postcode, gender, job title — identifying in combination | yes |
| Pseudonymisation | identifiers replaced by tokens/keyed hashes; re-linkable with the key | **yes** (GDPR Art. 4(5)) |
| Anonymisation | individuals not identifiable by any reasonably likely means | no — but hard to achieve |
| Aggregation | counts/sums over groups; safe if groups are large and not differencable | usually not, with thresholds |
| k-anonymity | every quasi-identifier combination shared by ≥ k records | reduces linkage risk; weak vs attribute disclosure (add l-diversity) |
| Differential privacy | calibrated noise bounding any individual's influence | strongest formal guarantee; needs a privacy budget |

## Quick regulatory guide (not legal advice)

* **GDPR / UK GDPR**: lawful basis and purpose limitation; data minimisation;
  storage limitation; special categories (health, ethnicity, religion, sexual
  orientation, biometrics, union membership) need extra conditions; DPIA for
  high-risk processing; data-subject rights (access, erasure) affect retained
  extracts; cross-border transfer rules.
* **CCPA/CPRA (California)**: notice at collection, right to know/delete/correct,
  opt-out of sale/sharing, "sensitive personal information" limits; de-identified
  data must have technical + contractual safeguards.
* **HIPAA (US health)**: PHI used/disclosed under the *minimum necessary*
  standard; de-identify via **Safe Harbor** (remove 18 identifiers, incl. all
  date elements except year, and ZIP codes beyond the first 3 digits — which may
  be kept only if that 3-digit area has > 20,000 people) or **Expert
  Determination**; limited data sets require a data use agreement; BAAs for vendors.
* **PCI DSS**: never store full card numbers (PAN) or CVV in analytics; use
  tokens; truncated PAN (first 6/last 4 max) only.
* Others to check when relevant: LGPD (Brazil), PIPEDA (Canada), PDPA
  (Singapore/Thailand), APPI (Japan), DPDP Act (India), FERPA (US education),
  GLBA (US finance).

## Techstack variants

* **Snowflake** — dynamic data masking & row access policies, tags + tag-based
  masking, secure views, `SYSTEM$CLASSIFY`; `SHA2(CONCAT(col, salt))` is weaker than
  HMAC — prefer an external tokenisation function or a secret-salted UDF.
* **BigQuery** — policy tags (column-level security), data masking, authorized
  views, `KEYS.KEYSET` + `AEAD` / `DETERMINISTIC_ENCRYPT` for reversible tokens,
  DLP/Sensitive Data Protection inspection.
* **Databricks** — Unity Catalog column masks and row filters, tags, `sha2()`,
  `aes_encrypt()`; dynamic views for older workspaces.
* **SQL Server / Azure / Fabric** — Dynamic Data Masking, Row-Level Security,
  Always Encrypted, Purview classification.
* **Postgres** — views + column privileges, row-level security policies,
  `pgcrypto` (`hmac(col, key, 'sha256')`), `anon` extension.
* **Python** — keyed hashing: `hmac.new(key, value.encode(), hashlib.sha256).hexdigest()`
  with `key` from env/secret manager; drop columns early (`usecols=` in
  `read_csv`); avoid printing DataFrames with PII (`df.head()` shows rows!).
* **Power BI / Excel / Tableau** — RLS roles, sensitivity labels, don't embed
  row-level PII in extracts or pivot caches shared externally.

## Pitfalls

* Plain `MD5(email)` is **not** anonymisation — emails are guessable and
  rainbow tables exist. Use keyed hashing and treat the output as personal data.
* Free-text fields (notes, support tickets) leak PII — exclude or scan them.
* Rare combinations (a 97-year-old in a small town) re-identify even without names.
* Small cells in cross-tabs, and **differencing** across overlapping tables.
* Notebook outputs, charts with tooltips and pivot caches keep row-level data.
* Logs, temp files and query histories retain sensitive literals.
* Test/dev environments copied from production without masking.

## References

* [references/privacy-techniques.md](references/privacy-techniques.md) — classification table,
  SQL/Python snippets for keyed hashing, generalisation, small-cell suppression,
  k-anonymity checks, and a privacy review checklist for outputs.
* `scripts/pii_scan.py` — heuristic PII scanner for CSV/TSV/text (masked output;
  `--fail-on-find` for CI or hooks).
