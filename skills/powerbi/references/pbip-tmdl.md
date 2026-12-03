# PBIP + TMDL: Power BI as code

Power BI Desktop can save a report as a **Power BI Project** (File → Save as →
`.pbip`). With the **TMDL** format enabled (Options → Preview features /
default in recent versions — verify in your Desktop build), the semantic model is
stored as readable text files. This is the safest way for an agent to edit a model:
change text, reopen in Desktop, validate, commit.

## Layout

```
Sales.pbip                              # pointer file; open this in Desktop
Sales.SemanticModel/
├── definition.pbism
├── definition/
│   ├── database.tmdl
│   ├── model.tmdl                      # model settings, culture, ref table order
│   ├── relationships.tmdl
│   ├── expressions.tmdl                # shared M expressions & parameters
│   ├── roles/*.tmdl                    # RLS roles
│   ├── cultures/*.tmdl
│   └── tables/
│       ├── Sales.tmdl
│       ├── Date.tmdl
│       └── _Measures.tmdl
├── .pbi/localSettings.json             # user-specific → gitignore
└── .pbi/cache.abf                      # data cache → gitignore
Sales.Report/
├── definition.pbir                     # points at the semantic model
├── definition/ (PBIR format: pages/visuals as JSON)  or  report.json (legacy)
└── .pbi/localSettings.json             # gitignore
```

`.gitignore`:
```
**/.pbi/localSettings.json
**/.pbi/cache.abf
```

## TMDL syntax essentials

Indentation (tabs) defines hierarchy; properties use `key: value`; expressions
follow `=` and may span indented lines. Descriptions are `///` lines above the object.

```tmdl
table Sales
	lineageTag: 6c5f…

	/// Net revenue after refunds and discounts, excl. tax. Source: finance.fct_orders.
	measure 'Net Revenue' = SUM ( Sales[NetAmount] )
		formatString: \$#,0;(\$#,0);\$#,0
		displayFolder: Revenue

	measure 'Net Revenue YoY %' =
			VAR Cur = [Net Revenue]
			VAR Prev = CALCULATE ( [Net Revenue], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )
			RETURN DIVIDE ( Cur - Prev, Prev )
		formatString: 0.0%
		displayFolder: Revenue

	column OrderDateKey
		dataType: int64
		isHidden
		summarizeBy: none
		sourceColumn: ORDER_DATE_KEY

	column NetAmount
		dataType: decimal
		isHidden
		sourceColumn: NET_AMOUNT

	partition Sales = m
		mode: import
		source =
				let
				    Source = Snowflake.Databases(Server, Warehouse),
				    …
				in
				    Typed
```

Relationships (`relationships.tmdl`):
```tmdl
relationship 3f1d…
	fromColumn: Sales.OrderDateKey
	toColumn: Date.DateKey
```
Defaults: many-to-one, single direction. Add `crossFilteringBehavior: bothDirections`
only deliberately; `isActive: false` for role-playing dates.

RLS role (`roles/Regional Manager.tmdl`):
```tmdl
role 'Regional Manager'
	modelPermission: read

	tablePermission Region = 'Region'[ManagerEmail] = USERPRINCIPALNAME ()
```

## Agent editing rules

* Edit `.tmdl` only while Desktop has the project **closed** (or reopen after).
* Keep existing `lineageTag` values; for new objects you may omit them —
  Desktop generates them on save.
* Preserve tabs for indentation. Multi-line expressions are indented one level
  deeper than the property line.
* Add a `///` description and `formatString` to every new measure; put it in a
  `displayFolder`.
* After editing: open in Desktop → check *no errors* in the model view → refresh
  a visual using the measure → save (Desktop may normalise formatting; commit that).
* Never commit credentials; connection info belongs in parameters
  (`expressions.tmdl`), credentials stay in the service/gateway.

## CI / quality checks

* **Tabular Editor 2 CLI** (free) can load a TMDL folder and run **Best Practice
  Analyzer** rules: `TabularEditor.exe "Sales.SemanticModel/definition" -A rules.json -V`
  (Windows; verify current CLI flags).
* Lint DAX formatting with DAX Formatter (daxformatter.com API) or Tabular Editor.
* Fabric Git integration syncs PBIP folders to a workspace; deployment pipelines
  promote Dev → Test → Prod with parameter rules.
* Diff reviews: TMDL diffs are human-readable; PBIR report JSON diffs are noisy —
  review visuals in Desktop.
