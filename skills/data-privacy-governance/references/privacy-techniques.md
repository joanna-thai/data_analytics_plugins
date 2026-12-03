# Privacy techniques — snippets & checklists

General guidance, not legal advice.

## Classification

| Class | Examples | Default handling in analysis |
|-------|----------|------------------------------|
| **Restricted – credentials/secrets** | passwords, API keys, tokens | never in analytics; remove |
| **Restricted – PCI** | full card number (PAN), CVV, track data | never in analytics; tokens or last-4 only |
| **Restricted – special category / PHI** | diagnoses, treatments, ethnicity, religion, sexual orientation, biometrics, genetic data | approved purpose only; aggregate; strict thresholds |
| **Confidential – direct identifiers** | name, email, phone, address, government ID, account number, device/ad IDs, IP | drop or keyed-hash; never display |
| **Confidential – quasi-identifiers** | DOB, postcode, gender, precise location, job title, rare attributes | generalise (bands, regions), check k-anonymity |
| **Internal** | behavioural events keyed by pseudonymous ID, transactions | aggregate for sharing; access-controlled |
| **Public** | published figures, reference data | no restriction |

## Keyed hashing (pseudonymisation)

Python (stdlib):

```python
import hashlib, hmac, os

KEY = os.environ["PSEUDONYM_KEY"].encode()          # from a secret manager, never hard-coded

def pseudonymise(value: str | None) -> str | None:
    if value is None:
        return None
    normalised = value.strip().lower()                # normalise so joins match
    return hmac.new(KEY, normalised.encode(), hashlib.sha256).hexdigest()

df["customer_key"] = df["email"].map(pseudonymise)
df = df.drop(columns=["email"])
```

SQL:

```sql
-- Postgres (pgcrypto)
SELECT encode(hmac(lower(trim(email)), current_setting('app.pseudonym_key'), 'sha256'), 'hex') AS customer_key
FROM customers;

-- Databricks: secret from a secret scope
SELECT sha2(concat(lower(trim(email)), secret('privacy', 'pseudonym_salt')), 256) AS customer_key FROM customers;

-- Snowflake (salt held in a secured object / passed as a session variable; prefer a tokenisation service)
SELECT SHA2(LOWER(TRIM(email)) || $pseudonym_salt, 256) AS customer_key FROM customers;

-- BigQuery: deterministic encryption with a keyset (reversible with the key)
SELECT TO_HEX(DETERMINISTIC_ENCRYPT(KEYS.KEYSET_CHAIN(@kms_key, @wrapped_keyset), email, '')) AS customer_key FROM customers;
```

Salted SHA-256 with a secret salt is acceptable when HMAC is unavailable; an
unsalted hash is not. Rotate keys per project/sharing context to prevent
linking datasets that shouldn't be linked.

## Generalisation

```sql
SELECT
  CASE
    WHEN DATEDIFF('year', birth_date, CURRENT_DATE) < 18 THEN '<18'
    WHEN DATEDIFF('year', birth_date, CURRENT_DATE) < 25 THEN '18-24'
    WHEN DATEDIFF('year', birth_date, CURRENT_DATE) < 35 THEN '25-34'
    WHEN DATEDIFF('year', birth_date, CURRENT_DATE) < 50 THEN '35-49'
    WHEN DATEDIFF('year', birth_date, CURRENT_DATE) < 65 THEN '50-64'
    ELSE '65+' END                                      AS age_band,
  LEFT(postcode, 3)                                     AS postcode_district,   -- country-specific!
  DATE_TRUNC('week', event_ts)                          AS event_week
FROM ...
```

(`DATEDIFF('year', …)` counts year boundaries, not exact age — fine for bands near
boundaries only if documented; compute exact age when it matters.)

## Small-cell suppression

```sql
WITH agg AS (
  SELECT region, diagnosis_group, COUNT(DISTINCT patient_key) AS n_patients
  FROM visits GROUP BY 1, 2
)
SELECT region, diagnosis_group,
       CASE WHEN n_patients < 10 THEN NULL ELSE n_patients END       AS n_patients,      -- primary suppression
       CASE WHEN n_patients < 10 THEN '<10' ELSE CAST(n_patients AS VARCHAR) END AS n_display
FROM agg;
```

* Also apply **secondary suppression**: if a row/column total is published, a
  single suppressed cell can be recovered by subtraction — suppress a second
  cell or publish ranges.
* Rates/percentages on tiny denominators leak too — suppress when the
  denominator is below threshold.
* Thresholds commonly used: 5, 10 or 11 (e.g. CMS uses 11); follow the
  organisation's rule in `DATA_CONTEXT.md`.

pandas:

```python
THRESH = 10
out = df.groupby(["region", "segment"], as_index=False).agg(n=("person_key", "nunique"))
out["n"] = out["n"].mask(out["n"] < THRESH)        # NaN = suppressed
```

## k-anonymity check

```sql
-- Equivalence classes smaller than k on the chosen quasi-identifiers
SELECT age_band, gender, postcode_district, COUNT(*) AS class_size
FROM release_candidate
GROUP BY 1, 2, 3
HAVING COUNT(*) < 5          -- k = 5
ORDER BY class_size;
```

```python
qi = ["age_band", "gender", "postcode_district"]
sizes = df.groupby(qi).size()
k = int(sizes.min())
risky_share = (df.groupby(qi)[qi[0]].transform("size") < 5).mean()
print(f"k = {k}; {risky_share:.1%} of rows in classes smaller than 5")
```

Fix by further generalising or suppressing rare records. Also check
**l-diversity**: within each class, a sensitive attribute should have ≥ l distinct
values (otherwise everyone in the class shares the diagnosis).

## Inspecting data without exposing it

```sql
SELECT
  COUNT(*)                                     AS n_rows,
  COUNT(email)                                 AS n_email_non_null,
  COUNT(DISTINCT email)                        AS n_email_distinct,
  AVG(LENGTH(email))                           AS avg_len,
  SUM(CASE WHEN email LIKE '%@%' THEN 1 ELSE 0 END) AS n_email_like
FROM customers;

-- Masked peek
SELECT LEFT(email, 1) || '***@' || SPLIT_PART(email, '@', 2) AS email_masked, country
FROM customers LIMIT 5;
```

## Output review checklist (before sharing)

- [ ] No direct identifiers, tokens or free text in the output
- [ ] All cells / rates meet the minimum group size; secondary suppression done
- [ ] No differencing attack possible with other published tables
- [ ] Quasi-identifiers generalised; k-anonymity checked for row-level releases
- [ ] Charts/tooltips/pivot caches/notebook outputs contain only aggregates
- [ ] Destination approved (DATA_CONTEXT.md → "Where outputs go")
- [ ] Purpose, data sources, and retention documented
- [ ] Local extracts deleted or stored in an approved location
