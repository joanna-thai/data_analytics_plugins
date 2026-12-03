# Industry profiles

Starter material for `DATA_CONTEXT.md`. Use it to propose entities and metrics,
then **confirm definitions with the user** — every company bends these. Each
profile lists: core entities · key metrics (definition) · typical sources ·
common analyses · pitfalls.

Contents: [E-commerce & retail](#e-commerce--retail) · [B2B SaaS](#b2b-saas) ·
[Consumer apps & gaming](#consumer-apps--gaming) · [Marketplaces](#marketplaces) ·
[Fintech & banking](#fintech--banking) · [Insurance](#insurance) ·
[Healthcare & life sciences](#healthcare--life-sciences) ·
[Manufacturing & supply chain](#manufacturing--supply-chain) · [Logistics](#logistics) ·
[Telecom](#telecom) · [Media, advertising & marketing](#media-advertising--marketing) ·
[Energy & utilities](#energy--utilities) · [Public sector & education](#public-sector--education)

---

## E-commerce & retail

**Entities:** customer, session, order, order line, product/SKU, category, store, promotion, return, inventory snapshot.

| Metric | Definition |
|--------|-----------|
| Gross merchandise value (GMV) | Σ item price × qty for placed orders, before returns/discounts; state tax/shipping treatment |
| Net revenue | GMV − discounts − returns/refunds − cancellations; excl. tax |
| Conversion rate | orders ÷ sessions (or purchasing users ÷ visiting users) — pick one and name it |
| Average order value (AOV) | net revenue ÷ orders |
| Units per transaction | units ÷ orders |
| Return rate | returned units (or value) ÷ sold units (or value), attributed to **sale** date |
| Repeat purchase rate | customers with ≥2 orders in window ÷ customers with ≥1 |
| Sell-through | units sold ÷ (units on hand at start + units received) |
| Like-for-like (comp) sales | growth for stores/channels open in both periods |
| Gross margin % | (net revenue − COGS) ÷ net revenue |

**Sources:** Shopify/Magento/SFCC, POS, GA4/Segment/Snowplow, ERP (SAP, NetSuite), WMS, loyalty/CRM.
**Analyses:** funnel drop-off, basket/affinity, cohort LTV, promo uplift & cannibalisation, price elasticity, RFM segmentation, assortment, demand forecasting.
**Pitfalls:** returns arrive weeks later (recent periods look better); bots inflate sessions; order edits/split shipments duplicate rows; currency conversion date; comp-store definitions; marketplace (3P) vs 1P revenue.

## B2B SaaS

**Entities:** account, user/seat, subscription, plan, invoice, opportunity, lead, product event, support ticket.

| Metric | Definition |
|--------|-----------|
| MRR / ARR | normalised monthly recurring subscription revenue (ARR = 12 × MRR); exclude one-offs, usage overage unless contracted |
| MRR movements | new + expansion − contraction − churn (+ reactivation) |
| Gross revenue retention (GRR) | (start MRR − contraction − churn) ÷ start MRR for a cohort, capped at 100% |
| Net revenue retention (NRR) | (start MRR + expansion − contraction − churn) ÷ start MRR |
| Logo churn rate | accounts lost in period ÷ accounts at start |
| CAC | sales + marketing spend ÷ new customers (state fully-loaded vs paid) |
| CAC payback (months) | CAC ÷ (new MRR per customer × gross margin %) |
| Pipeline coverage | open pipeline in quarter ÷ remaining quota |
| Win rate | won opps ÷ (won + lost) opps closed in period |
| Activation / product-qualified | % of new accounts reaching an activation event within N days |

**Sources:** Stripe/Chargebee/Zuora, Salesforce/HubSpot, product analytics (Amplitude, Mixpanel, Segment), Zendesk, finance GL.
**Analyses:** cohort retention, churn drivers & propensity, expansion signals, funnel (lead→MQL→SQL→won), sales velocity, pricing/packaging, health scores.
**Pitfalls:** booking vs billing vs revenue recognition (ASC 606); annual prepay distorts cash vs MRR; mid-month upgrades/proration; account hierarchies (parent/child) double count; trial accounts in denominators; FX.

## Consumer apps & gaming

**Entities:** user/device, install, session, event, purchase (IAP), subscription, ad impression, campaign.

| Metric | Definition |
|--------|-----------|
| DAU / WAU / MAU | distinct users with a qualifying active event in day / trailing 7 / trailing 28-30 days |
| Stickiness | DAU ÷ MAU (average over the month) |
| Day-N retention | users active on day N after install ÷ installs in cohort (classic) — or "on or after" (rolling); state which |
| ARPDAU | revenue ÷ DAU |
| ARPPU | revenue ÷ paying users |
| Payer conversion | paying users ÷ active users in period |
| LTV (Dn) | cumulative revenue per install by day N |
| CPI / ROAS | spend ÷ installs; cohort revenue (Dn) ÷ spend |
| Session length / sessions per DAU | median duration; sessions ÷ DAU |

**Sources:** Firebase/GA4, Amplitude, AppsFlyer/Adjust (MMP), App Store/Play consoles, RevenueCat, ad networks.
**Analyses:** retention curves, monetisation funnels, economy balancing, LiveOps event impact, A/B tests, UA channel ROAS.
**Pitfalls:** device vs user identity (reinstalls, logins); store revenue is gross of platform fee (15–30%) and refunds lag; time zone of "day"; attribution windows (SKAN, privacy thresholds); whales dominate means — use medians/percentiles.

## Marketplaces

**Entities:** buyer, seller/supplier, listing, search, match/booking/order, transaction, review, payout.

| Metric | Definition |
|--------|-----------|
| GMV | total transaction value between buyers and sellers |
| Take rate | net revenue (fees + commissions) ÷ GMV |
| Liquidity / match rate | % of listings (or searches/requests) that transact within time window |
| Fill rate | fulfilled requests ÷ requests |
| Search-to-book conversion | bookings ÷ searching users (or searches) |
| Active buyers / sellers | distinct parties transacting in trailing window |
| Buyer & seller retention | cohort-based, separately per side |
| Time to first transaction | median days from signup to first transaction |

**Sources:** core transactional DB, search logs, payments (Stripe Connect, Adyen), CRM, review system.
**Analyses:** supply–demand balance by geo/time, pricing & surge, ranking/search quality, cross-side network effects, fraud/collusion.
**Pitfalls:** cancellations and refunds after booking date; double counting GMV across legs; geography mismatches between buyer and seller; one side's growth hiding the other's churn.

## Fintech & banking

**Entities:** customer (KYC), account, card, transaction, loan/application, payment, merchant, chargeback, credit bureau record.

| Metric | Definition |
|--------|-----------|
| Active accounts | accounts with ≥1 customer-initiated transaction in 30/90 days |
| Total payment volume (TPV) | Σ value of settled transactions (exclude reversals) |
| Interchange / revenue per account | revenue ÷ active accounts |
| Approval rate | approved applications ÷ decisioned applications |
| Delinquency rate (30+/90+ DPD) | balance (or count) ≥30/90 days past due ÷ total outstanding |
| Charge-off / net loss rate | net charge-offs (annualised) ÷ average receivables |
| Fraud rate (bps) | fraud loss value ÷ TPV × 10,000 |
| Chargeback rate | chargebacks ÷ transactions (by count, network thresholds ~0.9–1%) |
| Net interest margin (NIM) | (interest income − interest expense) ÷ average earning assets |

**Sources:** core banking ledger, card processor (Marqeta, Galileo), LOS, bureau data, AML/fraud tools, GL.
**Analyses:** vintage curves (loss by origination month), roll-rate matrices, credit score cut-off/PD models, fraud detection, AML alert tuning, customer profitability.
**Pitfalls:** loss outcomes are **right-censored** — compare vintages at equal months-on-book; authorisation vs settlement vs reversal states; regulatory model governance (SR 11-7, fair lending / disparate impact); heavy PII/PCI controls.

## Insurance

**Entities:** policy, policyholder, coverage, premium transaction, exposure, claim, claim payment/reserve, agent/broker.

| Metric | Definition |
|--------|-----------|
| Gross written premium (GWP) | premium on policies written in period |
| Earned premium | portion of written premium for coverage time elapsed in period |
| Loss ratio | incurred losses (paid + change in reserves, incl. IBNR) ÷ earned premium |
| Expense ratio | underwriting expenses ÷ written (or earned) premium |
| Combined ratio | loss ratio + expense ratio (< 100% = underwriting profit) |
| Claim frequency | claims ÷ exposure units (e.g. per 100 car-years) |
| Claim severity | incurred losses ÷ claims |
| Retention / renewal rate | renewed policies ÷ policies up for renewal |
| Quote-to-bind | bound policies ÷ quotes |

**Sources:** policy admin (Guidewire, Duck Creek), claims system, billing, actuarial reserving, telematics, bureau/external rating data.
**Analyses:** loss development triangles (chain-ladder), pricing/GLM relativities, frequency–severity models, fraud scoring, retention/price elasticity.
**Pitfalls:** **claim lags/IBNR** make recent periods look profitable; use accident-year vs calendar-year consistently; earned vs written premium; catastrophe events distort averages; regulatory rating-factor restrictions.

## Healthcare & life sciences

**Entities:** patient/member, encounter/visit, admission, diagnosis (ICD-10), procedure (CPT/HCPCS), claim, provider, facility, prescription, lab result; trials: subject, site, visit, adverse event.

| Metric | Definition |
|--------|-----------|
| Average length of stay (ALOS) | Σ inpatient days ÷ discharges |
| 30-day readmission rate | discharges followed by unplanned readmission ≤30 days ÷ eligible index discharges (CMS rules define exclusions) |
| Bed occupancy | occupied bed-days ÷ available bed-days |
| PMPM cost | total allowed (or paid) cost ÷ member-months |
| Claim denial rate | denied claims ÷ submitted claims |
| No-show rate | missed appointments ÷ scheduled appointments |
| Days in A/R | accounts receivable ÷ average daily charges |
| Trial enrolment rate | subjects enrolled ÷ planned, per site per month |
| Medication adherence (PDC) | days covered ÷ days in period; ≥80% = adherent |

**Sources:** EHR (Epic Clarity/Caboodle, Cerner), claims (837/835), HL7/FHIR feeds, pharmacy, OMOP CDM, EDC (Medidata) for trials.
**Analyses:** utilisation and cost drivers, risk adjustment (HCC), readmission prediction, care-gap/quality measures (HEDIS), survival analysis, trial site performance.
**Pitfalls:** **PHI/HIPAA** — minimum necessary, de-identification (Safe Harbor or expert determination); claims run-out (3–6 months) makes recent cost low; coding changes (ICD versions); case-mix adjustment before comparing providers; censoring in survival.

## Manufacturing & supply chain

**Entities:** plant, line, machine/asset, work order, batch/lot, BOM, material/SKU, supplier, purchase order, shipment, quality inspection.

| Metric | Definition |
|--------|-----------|
| OEE | availability × performance × quality |
| Yield / first-pass yield | good units without rework ÷ units started |
| Scrap rate | scrapped units (or cost) ÷ units produced |
| Throughput | good units per hour (or per shift) |
| MTBF / MTTR | operating time ÷ failures; total repair time ÷ repairs |
| Inventory turns | COGS ÷ average inventory value |
| Days of supply | on-hand inventory ÷ average daily demand |
| Supplier OTIF | PO lines delivered on time **and** in full ÷ PO lines due |
| Forecast accuracy | 1 − WMAPE (Σ|actual − forecast| ÷ Σ actual) |
| Schedule adherence | production completed as scheduled ÷ scheduled |

**Sources:** ERP (SAP, Oracle), MES, SCADA/historians (OSIsoft PI), QMS, CMMS (Maximo), APS/demand planning.
**Analyses:** downtime Pareto, SPC/control charts, root cause of defects, predictive maintenance, demand forecasting, safety-stock optimisation, supplier scorecards.
**Pitfalls:** sensor time series need resampling and clock alignment; unit-of-measure conversions; BOM explosion double counting; planned vs unplanned downtime definitions; survivorship in failure data.

## Logistics

**Entities:** shipment, parcel, order, route, stop, vehicle, driver, hub/depot, carrier, tracking event.

| Metric | Definition |
|--------|-----------|
| On-time delivery (OTD) | delivered by promised date/time window ÷ delivered |
| OTIF | orders delivered on time and in full ÷ orders |
| Cost per shipment / per stop / per km | total cost ÷ units |
| Vehicle utilisation | used capacity (weight/volume) ÷ available |
| First-attempt delivery rate | delivered on first attempt ÷ delivery attempts' parcels |
| Dwell time | time between arrival and departure at facility |
| Order cycle time | order placed → delivered (median, p90) |
| Damage / loss rate | damaged or lost parcels ÷ parcels |

**Sources:** TMS, WMS, telematics/GPS, carrier EDI (214/210), tracking events, ERP.
**Analyses:** route optimisation, lane profitability, carrier performance, ETA prediction, capacity planning, network design.
**Pitfalls:** tracking events arrive out of order/duplicated; time-zone of promise vs scan; "in full" at line vs unit level; censored in-transit shipments when measuring cycle time.

## Telecom

**Entities:** subscriber, line/SIM, plan, usage record (CDR/xDR), cell/site, device, bill, ticket, port-in/out.

| Metric | Definition |
|--------|-----------|
| ARPU | service revenue ÷ average subscribers |
| Churn rate | disconnects (voluntary/involuntary split) ÷ average subscribers, monthly |
| Net adds | gross adds − disconnects |
| Data usage per sub | GB ÷ active subscribers |
| Network availability | uptime ÷ total time per site/cell |
| Dropped call rate | dropped ÷ established calls |
| Customer lifetime | 1 ÷ monthly churn |
| First-contact resolution | tickets resolved on first contact ÷ tickets |

**Sources:** BSS/OSS, billing (Amdocs), CDR mediation, network performance counters, CRM.
**Analyses:** churn prediction, plan migration, network quality vs churn, capacity planning, roaming revenue assurance.
**Pitfalls:** prepaid "active" definitions (top-up vs usage); multi-line accounts; CDR volumes demand partition-aware queries; regulatory retention limits on usage data.

## Media, advertising & marketing

**Entities:** user/visitor, content item, view/stream, impression, click, campaign, ad group, creative, conversion, touchpoint.

| Metric | Definition |
|--------|-----------|
| Impressions / reach / frequency | ad serves; unique people reached; impressions ÷ reach |
| CTR | clicks ÷ impressions |
| CPM / CPC / CPA | cost ÷ impressions × 1000; cost ÷ clicks; cost ÷ conversions |
| ROAS | attributed revenue ÷ ad spend (state attribution model & window) |
| Incremental lift / iROAS | conversions (revenue) caused by ads from holdout/geo test ÷ spend |
| Watch time / completion rate | minutes viewed; completed views ÷ starts |
| Subscriber churn (media) | cancels ÷ subscribers at start |
| Fill rate / eCPM (publisher) | filled ad requests ÷ requests; revenue ÷ impressions × 1000 |
| MQL→SQL conversion | SQLs ÷ MQLs (B2B marketing) |

**Sources:** ad platforms (Google Ads, Meta, DV360, TikTok), GA4, MMP, CRM/marketing automation (HubSpot, Marketo), CDP, ad server.
**Analyses:** attribution (rule-based vs data-driven), marketing mix modelling (Robyn, Meridian, PyMC-Marketing), incrementality testing, budget allocation, content performance, audience segmentation.
**Pitfalls:** platform-reported conversions overlap (sum > truth); attribution ≠ causation; cookie/consent loss; view-through windows; spend currency/time zone per platform.

## Energy & utilities

**Entities:** customer/premise, meter, meter read (interval), tariff, asset (transformer, line), outage, generation unit, market price.

| Metric | Definition |
|--------|-----------|
| Consumption | kWh (or m³) per premise per interval; normalise for weather (degree days) |
| Load factor | average load ÷ peak load |
| SAIDI / SAIFI | customer-minutes interrupted ÷ customers served; interruptions ÷ customers served |
| Non-technical losses | energy delivered − energy billed (theft/metering), % of delivered |
| Capacity factor | actual generation ÷ (nameplate × hours) |
| Bad-debt / arrears rate | overdue balance ÷ billed revenue |
| Forecast error (load) | MAPE of day-ahead load forecast |

**Sources:** MDM/AMI (smart meters), SCADA, OMS, billing (SAP IS-U), weather data, market operator feeds.
**Analyses:** load forecasting, demand response evaluation, outage root cause, asset health / failure prediction, tariff design.
**Pitfalls:** estimated vs actual reads; daylight-saving gaps/duplicates in interval data; weather normalisation; very large interval tables — aggregate in warehouse.

## Public sector & education

**Entities:** citizen/case, service request, application, benefit payment, program; education: student, enrolment, course, assessment, attendance, staff.

| Metric | Definition |
|--------|-----------|
| Case processing time | median (p90) days from application to decision |
| Backlog | open cases older than SLA |
| Service-level attainment | requests resolved within SLA ÷ resolved |
| Payment accuracy / improper payment rate | improper payment value ÷ total payments |
| Enrolment / retention (education) | enrolled at census ÷ applicants; returning students ÷ eligible |
| Attendance rate | days attended ÷ days enrolled |
| Graduation / completion rate | completers within 150% time ÷ entering cohort |
| Attainment gap | difference in outcome between subgroups |

**Sources:** case management systems, ERP/finance, student information systems (SIS), LMS (Canvas, Moodle), census and open data.
**Analyses:** demand forecasting, equity/subgroup analysis, program evaluation (difference-in-differences, RDD), fraud detection, early-warning (at-risk students).
**Pitfalls:** small-cell suppression for publication (often n < 5 or < 10); policy changes break time series; FERPA/GDPR and open-data publication rules; cohort vs snapshot definitions.
