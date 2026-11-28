# Changelog

## V8.5 (pairwise title and attribute evidence)
- Remove mandatory family-specific no-code acceptance and single-component type whitelist. Preserve taxonomy as an optional synonym/disambiguation aid, not a prerequisite for matching.
- Compare normalized substantive titles, verified brand, manufacturer-scoped codes, fitment, count and structured technical fields. Retain unmatched modifiers for review; title similarity is an audit metric, not a calibrated probability.
- Correct negative fitment wording, count expressions, reordered brake-shoe titles, and standard dimensions versus manufacturer identifiers.
- Preserve title-only first-five search, first accepted candidate, offline replay, alternative reports, pricing and network delay. Fewer premature rejections may require additional candidate details in new searches; no additional search queries or AI calls.
- Add title similarity and residual evidence columns. Replace two obsolete whitelist-specific tests with generic evidence regressions; 77 tests pass. New database required for replay.

## V8.4 (full catalog taxonomy)
- Extend leading component aliases from all 11,781 unique URLs in the supplied catalog snapshot, regardless of listing stock; 531 defined types, 513 observed in that snapshot. All supplied titles classified (coverage, not certified classification accuracy).
- Keep components, repair kits and assemblies distinct; retain unknown for ambiguous future titles rather than forcing a match.
- Put full-catalog additions in `catalog_taxonomy.py`; use the existing shared classifier for both stores. No SKU or title lookup table and no raw catalog data committed.
- Keep manufacturer-scoped identity, no-code acceptance requirements, search depth, pricing and request policy unchanged.
- New decision database required for offline replay. 71 offline regression tests passed.

## V8.3 (taxonomy)
- Expand the component taxonomy using all 1,000 available catalog titles and saved marketplace title variants.
- Extract type matching into `part_taxonomy.py`, using the longest explicit leading alias rather than matching embedded accessory names.
- Separate components, assemblies, accessories and kits; do not infer a type for ambiguous or unseen labels.
- Export source/target type and matched alias for auditing.
- Keep identity, manufacturer-scoped codes, pricing, five-result search and request policies unchanged. New families do not automatically qualify for code-less acceptance.
- Require a new decision database when replaying earlier runs.

## V8.2
- Add component-family identity rules, scoped to matching manufacturer, vehicle compatibility, technical configuration and pack evidence.
- Correct whole-word set detection and distinguish explicit alloy, lens, pump, fan, mounting and dimensional evidence; retain uncertain brands and target-only versions for review.
- Separate manufacturer-local numbers from standardized belt/bearing dimensions.
- Expose other-brand and related-version evidence independently of exact-match status; aggregate comparable observed seller offers, separating technical signatures and pack evidence.
- Improve unrelated-component recognition and bounded absence leads.
- Combine read-only replay of prior sources with a fixed number of new URLs (`--add-new`), preserving request audit and resume.
- Add regression tests for family signatures, incompatible variants, missing details in mixed replay and alternative reports.

## V8.1
- Scope part-number comparison to independently matched manufacturer brands; separate technical specifications from codes.
- Improve explicit model codes, single-component evidence, localized negative fitment and configuration checks.
- Record other-brand candidates and related versions with existing seller-price evidence, without extra detail requests.
- Replay saved title-search snapshots from earlier databases offline, preserving original data.
- Add decision evidence, alternative price ranges and replay request counters.

## V8.0
- One title-only search with five organic results; no model requests.
- Conservative deterministic identity rules, sequential detail lookup, early stop on a supported match.
- Separate bounded-search absence leads from unverified or alternative products.
- Export candidate evidence, offers, and network/cache audit; support exclusion of earlier pilot sources.
- Preserve previous snapshots and require at least one second between network request starts.

## V7.1
- Default entry point runs a standalone search-only comparison; no model requests or automatic matches.
- Preserve top-five ranks for both title and filtered queries; deduplicate detail collection and export unverified candidates for review.
- Log network attempts, cache reuse, and completed work. Keep earlier pipeline code and databases unchanged.

## V7.0
- Bounded two-stage search with five organic results per query and early stop on the first verified candidate.
- Screen summaries before requesting details, then verify identity using the detailed record.
- Respect shared part compatibility; do not treat different vehicle names alone as a mismatch.
- Persist results, request attempts, cache reuse, progress and seller offers; export an independent audit workbook.
- Use a new database for the updated workflow; preserve earlier snapshots and reusable HTTP cache.

## V6.1
- Resolve part brands at collection time, keeping source evidence and conflicting metadata separate.
- Repair previously collected records offline with a database backup; preserve price and availability.
- Preserve upstream brand decisions during downstream normalization.

## V6 — 2026-11-27
- Read phase-2 `results(url,status,data)` read-only; retain legacy inventory/tasks support.
- Append newly available URLs to the same V6 DK snapshot, never overwrite prior results.
- Correct part brand from explicit title/specification; retain raw vehicle-brand evidence.
- Support dict-shaped specifications, structured vehicle model, conservative conflict handling, compiled alias cache.
- Preserve V5 organic search and multi-brand-ID fallback policy.
- Include short description, vehicle fields and brand provenance in independent Gemini payload; add Price_review sheet.
- Add offline import mode and phase-2 regression tests; preserve upstream phase-2 script unchanged.

## V5
- Multiple brand IDs per name, vehicle registry, organic-only results, combined filter top 5 and broader fallback.

## 8.6

- Separate search from extracted-evidence identity. Remove whole-title equality, lexical similarity and residual-title comparison entirely from matching. Component names are extracted via aliases, explicit fields or bounded noun phrases; missing taxonomy is not a rejection.
- Evaluate brand-scoped codes, component identity, fitment and shared technical attributes; keep conflicts and unresolved evidence explicit. Quantity is independent of part identity; MATCHED retains comparable sale-unit semantics. Candidate exports include identity confirmation and package evidence separately; inferred package quantity never changes source price basis.
- Default Excel export only at exit; SQLite continues to commit each completed product. Same top-five search, first accepted candidate, replay isolation and no additional requests for alternatives.

### 8.6 — incremental extension

- Add `--extend-to N` to append unseen available products directly to an existing same-policy database. Previously committed decisions, selected matches and details remain untouched. Only pending/new products run; same command resumes safely. No replay import or original replay database is required. The matching policy is unchanged.

## 8.7

- Correct vehicle-model numbers incorrectly parsed as pair quantities. Treat count/dimension tokens as non-MPN unless explicitly specified in MPN fields.
- Normalize Crouse/Crouse+ brand labels; generic/missing DK brand may be corroborated by manufacturer name in the title, not a model/design mention. Record brand evidence source; do not override a distinct non-generic brand.
- Remove extra shared-feature requirement for a known component with matching brand and fitment. Repair/standard bearing grade audit-only. Preserve explicit technical contradictions and separate package comparability.
- Add Identity_only sheet and optional --fill-missing-details for promising saved search candidates. Preserve top-five search, first accepted candidate, resume, no extra requests merely to price alternatives. No cross-SKU identity propagation.

## 8.8

- Permanent catalog defaults: `dk_catalog.sqlite` and `dk_catalog.xlsx`; default network delay 1 second. `--adopt-db` uses SQLite online backup to copy an existing V8 database with its committed WAL data, preserving the original file.
- `--rematch-unmatched` and `--rematch-all` queue stale-policy results only, archive replaced results/decisions/alternatives, and retain raw data and previous valid matches. Policy version is recorded per completed result and exported. Existing catalog upgrades get a SQLite backup. Repeating the same command resumes without reprocessing completed current-policy results.
- Combine rematch with `--extend-to N` to append unseen products after rematching queued old products. Stored searches never repeat; `--fill-missing-details` is opt-in. Match rules unchanged from 8.7. Print aggregate status every 50 products rather than per product; Excel exports at exit.

## 8.9

- Add `--rematch-last N` to reevaluate the last N imported source rows (including matched results) in the permanent catalog. Freeze the cohort across restarts, reject unrelated pending work, archive old decisions, preserve earlier cohorts and raw data, and reuse stored title searches/details. Offline by default; optional missing-detail fetch only when explicitly requested. Default delay remains one second.
- Extract TU5P and XU7P independently of TU5 and XU7; infer the TU3/TU5 family from an explicitly identified Peugeot 206 trim when the other title/structured evidence already specifies an engine. Do not treat engine labels as manufacturer numbers or impose inferred engine requirements on engine-neutral pairs.
- Read structured wiper position, thermostat temperature, radiator-cap material, and coil channel/connector color. New temperature/material/channel/color fields reject explicit contradictions rather than missing evidence. Do not add repair-versus-standard acceptance rules.
- Record ISACO ten-digit code ending in 99 versus its eight-digit prefix as an audit hint only; no unverified code equivalence. Retain the package/price-basis separation.
- Add `Rematch_changes` sheet for the frozen cohort (old/new state and DKP, new/lost/changed matches) and ISACO hint column in `Candidates`. No new title search, AI, or similarity gate.

## 8.10

- Complete V8.9 before the next pilot. Verified exact manufacturer aliases: IREMCO/EMCO/Ettehad Motor, IBBC/Boush Iran, PSN/Paya Sanat Nahad. Generic brand may use explicit structured manufacturer evidence; contradictory known manufacturer is never overridden. No cross-brand relaxation.
- Targeted parsing of saved technical descriptions for pump head/regulator/outlets, starter solenoid screws, electrical system and fan stage count. New discriminators reject only explicit contradictions; maximum RPM is audit-only and never a stage count. Repair/standard policy unchanged.
- `Brand_diagnostics` reports distinct source-level evidence groups for all products and the frozen recent cohort; counts overlap and result policy is shown. Identity-only remains separate from comparable sale quantities. Keep recent rematch command and offline default; no new searches or AI.

## 8.11

- Extract explicit timing/accessory belt tooth counts and width from titles/structured fields. Reject contradictory or internally ambiguous tooth counts; unknown counts remain unresolved without a valid matching identifier.
- Compare compatible engine sets by intersection rather than requiring identical fitment coverage. A full, explicitly labeled same-manufacturer part number on both sides can outweigh inferred engine differences and nonoverlapping positive vehicle lists; explicit incompatibility and other conflicts remain hard rejections. Record effective fitment and override reasons. ISACO short-code patterns remain unverified audit hints.
- `--rematch-affected --extend-to N` freezes only older-policy sources affected by technical/brand corrections or promising missing details, including old matches. Archive and reevaluate from saved data, then append unseen sources. Preserve all unrelated decisions, use existing SQLite backup and resume, and export a unified workbook. Optional `--fill-missing-details` uses only saved top-five candidates; delay stays one second. `Rematch_changes` and `Brand_diagnostics` identify the affected scope. No new searches for old rows.

## 8.12

- Extract explicit bulb base, fuel compatibility, A/B idler/tensioner type, and brake nominal inch size or labeled diameter. Reject actual conflicts and ambiguous exclusive dimensions. Keep absent discriminators unresolved unless a verified full manufacturer number supports identity; no fuzzy matching or pack inference change.
- Recognize EF7P/EF7TC and M15T/M15TC as distinct engines rather than manufacturer numbers. Fuel fitment lists use intersection.
- `--resume-pending` upgrades only unfinished rows, resets stale partial decisions atomically, preserves existing completed rows/raw searches/details, freezes audit scope and refuses any missing title searches. No new imports or title searches. Optional `--fill-missing-details` fetches promising cached-search candidates only. `--repair-known` additionally queues older completed matches whose saved selected detail now fails new technical evidence. Resume same command safely.

## 8.13

- Recognize engine identifiers adjacent to Persian text (e.g. سمندEF7, موتورXU7) without matching substrings of Latin manufacturer codes. Read explicit affirmative engine fitment from structured supplemental descriptions only when primary engine evidence is absent; do not use negative statements or widen explicit fitment lists.
- Extract brake-pad/shoe quantities from named pad-count fields, including pair wording. Unknown source count stays unknown; no change to package inference or purchase price basis. Recognize تک لوله as one pump outlet and read explicitly labeled cylinder-head fuel properties.
- Existing V8.12 technical conflict guards remain active. `--rematch-last 1000` re-evaluates only the last import cohort offline and preserves earlier results, stored title searches, and detail snapshots. No new searches; no new detail calls unless explicitly requested.
