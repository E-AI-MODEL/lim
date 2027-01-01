# Public repeat panels

LIM's first intake collected software release declarations and reported execution receipts. Those records retain provenance, but retrieving historical versions in order cannot demonstrate live longitudinal drift. Repeat panels introduce a separate observation model and deliberately move outside software.

| Family | Stable comparison scope | Capture cadence (UTC) | Projected information |
|---|---|---|---|
| U.S. Geological Survey | One earthquake event ID, USGS-origin network `us` only | Hourly | Published magnitude, depth, coordinates, review status, magnitude type |
| NOAA CO-OPS | One water-level station ID | Daily | Published station configuration flags and coordinates |
| U.S. Treasury Fiscal Data | One accounting record date, within latest 100 published rows | Daily | Three published debt amounts as exact decimal strings |

The USGS 24-hour feed is a rolling convenience view. An event falling out of the window is not a deletion or a failure; the absence of a comparable consecutive observation remains a gap. The NOAA listing is not a water-level measurement, and the Treasury rows are not recommendations or inferred finance outcomes. The Treasury date is an identity, not an asserted precise publication timestamp. No source-specific numerical tolerance or inferred drift claim is imposed.

## Source and reuse

- [USGS GeoJSON feed format](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php), [USGS copyright and credits](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits).
- [NOAA CO-OPS Metadata API](https://api.tidesandcurrents.noaa.gov/mdapi/prod/), [National Ocean Service public information policy](https://oceanservice.noaa.gov/disclaimer.html).
- [Treasury Debt to the Penny](https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/), [Treasury API documentation](https://fiscaldata.treasury.gov/api-documentation/), [Fiscal Data reuse terms](https://fiscaldata.treasury.gov/about-us/).

Attribution is embedded in the approved registry. Only allowlisted factual fields and non-personal public institution/event identifiers are published, never full source payload, third-party descriptions, authors or links. No third-party content is executed. All three endpoints are fixed HTTPS GETs, at most one per source per due bucket. No keys, inference API or arbitrary crawl. A source schema/access error fails closed; other valid independent sources can proceed.

## Independent observation identity

The `scope` is source plus exact entity, rather than a whole mixed feed. `document_key=snapshot:<UTC bucket>:<entity>` admits at most one capture per entity per bucket; each distinct capture retains its own full retrieved SHA-256, observation timestamp and separate publisher source time if available. The 40-character revision is the prefix of this digest for these adapters; it is **not** a publisher commit. Same-bucket replays are skipped without another request when the source has a recorded capture. An unchanged later capture is a real repeat measurement, but not a new unique entity or changed state. Archive and index reuse exact vectors when states match.

## Reproduce the comparison

```sh
python -m unittest -q
python benchmark_panel.py
python ingestion.py --archive ../lim-data/archive panel-report
```

The report separates number of captures, unique entities, repeats, comparable adjacent pairs, known changed fields, unchanged pairs, unknown field pairs and cadence gaps. A missing field is not a known comparison; a missing bucket is not imputed. No cross-entity or cross-method comparison is allowed. Known changes may exist with unknown other fields. Five fully observed consecutive captures are counted as a sufficient opportunity for further longitudinal analysis, **not** a finding of drift, causality or a scientific anomaly.

## First validated intake

Three real responses gave 411 public projections (9 events, 302 stations, 100 debt records). The verified local copy of the pre-existing 1,236-record archive rebuilt all 1,647 records. This was the initial observation; there were no longitudinal pairs yet. [Actual evidence](panel-evidence/initial-live.json), [source examples](panel-evidence/source-examples.json).

A separate controlled test used those three actual seed records, creating 300 synthetic pairs across equal, changed, unknown, missing-bucket and different-entity cases. All 300 matched predetermined labels, with 0 false-positive changes and 0 missed known changes under these controlled conditions. It is not independent external validation, and no fabricated captures are added to the archive. [Benchmark](panel-evidence/controlled-benchmark.json).

The next independent check is the real scheduled collection after each eligible UTC capture period. Data-source differences, changing physical phenomena, revisions of reported quantities and process drift are not interchangeable.
