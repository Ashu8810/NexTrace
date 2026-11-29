# Geographic foundation and source review

Verified on **28 November 2026** for this local educational demonstration. The machine-readable inventory is [sources.json](../data/geography/sources.json); per-asset terms are retained in [NOTICE.txt](../data/geography/NOTICE.txt). No account activity is scraped from these sources.

## Acquired assets

| Asset | Authority and version | Use and limitations |
| --- | --- | --- |
| National outline Shapefile ZIP | [Survey of India public awareness](https://surveyofindia.gov.in/pages/public-awareness); embedded metadata created 10 December 2024, ZIP members dated 16 December 2024 | Successfully downloaded from the official HTTPS link. Specific notice permits specified noncommercial purposes; SOI retains copyright/IPR. This is a restricted local reference, not an unrestricted commercial map. |
| National outline GeoJSON | Derived only from the above source | Valid MultiPolygon, 562,339 vertices; all vertices/rings/polygons retained. No simplification or boundary repair. Exact source WKT retained. Output EPSG:4326, longitude then latitude. |
| 36 state/UT names and identifiers | [LGD public listing](https://lgdirectory.gov.in/globalviewstateforcitizen.do), live listing retrieved 28 November 2026 | LGD identifiers explicitly identified as LGD, not GST/Census codes. [Copyright policy](https://lgdirectory.gov.in/copyRightPolicy.do) allows accurate, non-misleading reproduction with source acknowledgement, excluding third-party material. |
| 19 representative city points | [Wikidata structured data](https://www.wikidata.org/wiki/Wikidata:Licensing), CC0 | Each P625 statement GUID, entity revision, source precision, country claim and competing coordinate statements retained. These are city points, not surveyed centres or industrial sites. |
| Curated industrial context | Official DGT/PIB/district/state sources below | Short factual summaries with attribution; no whole publications, private data, real-company profiles or aggregate MSME statistics copied. |

The original outline is in **Lambert Conformal Conic, WGS84**, with metre coordinates, false easting/northing 4,000,000, central meridian 80°, origin 24°, and the standard parallels in its `.prj`. It is **not** assumed to be EPSG:4326 or assigned a guessed EPSG code. `prepare_geography.py` reads the source WKT, transforms with `always_xy=True`, and checks source and output validity. [boundary-validation.json](../data/geography/boundary-validation.json) records hashes, bounds and processing details. The notice describes 1:15M scale while the public-awareness page mentions 1:16M; both are recorded rather than reconciled by assumption.

The ZIP's `CODE=91` is a source property, not the project's ISO country identifier. GeoJSON uses `country_code=IN` separately. Polygons are preserved as supplied by the official source; no national-boundary geometry comes from Wikidata or an arbitrary repository.

## Investigated resources and access results

| Requested source | Actual result | Decision |
| --- | --- | --- |
| [SOI political map](https://surveyofindia.gov.in/pages/political-map-of-india) | Accessible; 13th edition 2026 English political PDF linked, scale 1:4M. The web reader could not ingest the approximately 31.8 MB PDF. | Reference URL retained; no claim that this PDF was delivered. Free download alone is not unrestricted reuse permission. |
| [SOI public awareness](https://surveyofindia.gov.in/pages/public-awareness) | Outline ZIP and specific notice downloaded with verified HTTPS. Python's CA chain failed; normal Windows curl trust succeeded without disabling TLS verification. | Original ZIP, notice and derived GeoJSON delivered in `restricted-soi/`. |
| [SOI online maps](https://onlinemaps.surveyofindia.gov.in/) | Web fetch timed out; official indexed FAQ identifies PDF and vector product families. | No login, purchase, subscription or protected download attempted. |
| [Geospatial Guidelines](https://onlinemaps.surveyofindia.gov.in/GeospatialGuidelines.aspx) | Requested endpoint timed out. Official indexed text and [SOI-hosted 15 February 2021 guidelines](https://surveyofindia.gov.in/documents/uploads/document-776-Final%20Approved%20Guidelines%20on%20Geospatial%20Data.pdf) found. | Policy is recorded; it does not establish dataset-specific copyright permission by itself. |
| [SOI ABDB](https://surveyofindia.gov.in/pages/administrative-boundary-data-base-abdb-) | Official state/district/subdistrict RAR link found; metadata ZIP inspected. State metadata identifies 2025 edition, publication 6 May 2026, LCC-WGS84, copyright access/use constraints and adherence to 2021 guidelines. | **State/UT polygon archive was not acquired or redistributed. Explicit suitable reuse permission remains unresolved.** Do not apply the national-outline notice to this different product. |
| [LGD](https://lgdirectory.gov.in/) | Web-reader timeout, but normal Windows HTTPS homepage and linked state table accessible. All 36 public state/UT rows and copyright policy verified. District page requires state selection/CAPTCHA. | Public state facts curated. No CAPTCHA submitted or bypassed; district/local-body identifiers left null. No session/CSRF tokens retained in delivered URLs. |
| [OGD LGD catalogue](https://data.gov.in/catalog/local-government-directory-lgd) | Catalogue metadata accessible, resource listing empty; fetched page included a testing/sandbox disclaimer. | No records imported from this page. Direct LGD state listing used instead. |
| [OGD root](https://www.data.gov.in/) | Accessible with maintenance banner and empty dynamic listings. | No statistical data import. |
| [GODL](https://data.gov.in/Godl) | Intermittent timeout/503 or dynamic shell; indexed official licence page found. | No blanket GODL claim for SOI, LGD, or every government page. |
| [Udyam catalogue](https://data.gov.in/catalog/udyam-registration-msme-registration) | Catalogue metadata accessible, resources empty and testing/sandbox disclaimer present. | No Udyam counts imported; synthetic account counts are never represented as MSME population statistics. |
| [MSME district profiles](https://dcmsme.gov.in/Districts_Industrial_Profiles.aspx) | Timeout. | Official alternatives used below, with their actual vintage. |
| [MSME cluster portal](https://my.msme.gov.in/MyMsme/Reg/COM_ClusterForm.aspx) | Timeout. | Official PIB MSE-CDP release used for limited cluster context. |

An unavailable web reader is distinguished from an unavailable origin: normal verified HTTPS successfully retrieved SOI and LGD public resources. No CAPTCHA, authorization, paywall, restrictions or rate limit was bypassed.

## Cities and industrial context

The reference covers Bengaluru, Mysuru, Pune, Nashik, Chennai, Coimbatore, Hosur, Hyderabad, Ahmedabad, Vadodara, Rajkot, Surat, Noida, Gurugram, Faridabad, Ludhiana, Jaipur, Kolkata and Indore across eleven states. Stable `IN-CITY-Q…` keys are project keys derived from Wikidata entity IDs, **not official city/LGD identifiers**.

Each city record separates coordinate provenance (Wikidata, CC0), administrative-code provenance (LGD), and industrial-context provenance. District names are curated geographic labels; unverified district and local-government codes remain null. They must be verified against an accessible official directory before using district IDs for production joins.

Official context sources:

- [DGT STRIVE industry cluster list](https://dgt.gov.in/sites/default/files/List%20of%20Industry%20Clusters%20identified%20under%20STRIVE.pdf): three-page table, publication date unstated. City records retain the relevant numbered rows. It supports industrial activity and selected specializations, not an exhaustive economic profile. Its source PDF is not redistributed.
- [PIB engineering clusters, 9 February 2022](https://www.pib.gov.in/PressReleasePage.aspx?PRID=1796888): Nashik engineering and Hosur engineering in Krishnagiri district.
- [PIB MSE-CDP, 7 February 2022](https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=1796145): engineering at Bhosari/Pune, pump/foundry activity at Rajkot, and oil-expeller activity at Ludhiana. Historical cluster context is not a claim of current project status.
- [Gautam Buddha Nagar district](https://gbnagar.nic.in/demography/): Noida's district and industrial context; no real firm names copied into the demo.
- [Rising Rajasthan](https://rising.rajasthan.gov.in/gems-and-jewellery): Jaipur gems/jewellery context; no reported economic totals imported.

Fictional sector assignments are scenario design informed by this context, not claims that every account reflects a region's dominant specialization. Secondary locations are explicitly simulated regional coverage. No real factory or street address is assigned. `Location.latitude/longitude` reuse V3's existing columns and contain the shared city point; the external candidate manifest maps every location ID to its geographic reference and synthetic-assignment warning.

## Rebuild and future readiness

Ordinary database generation and demonstration are entirely offline. Geographic source preparation is optional and uses the already verified downloads:

```powershell
.\.venv\Scripts\python.exe -m pip install -r enhancement\requirements-geo.txt
.\.venv\Scripts\python.exe -m enhancement.prepare_geography `
  --downloads data\geography\restricted-soi --references data\geography `
  --output data\geography_review
```

This command reconstructs the assets offline from the delivered official ZIP/notice and pinned Wikidata/LGD reference extracts. The preparer also accepts the originally verified Wikidata API exports and LGD state rows when explicitly refreshing sources. Source snapshots are pinned by delivered hashes/revisions. Refreshing them is an explicit research operation; it is not part of launching the application.

These GeoJSON assets can support a later Leaflet/MapLibre/SVG implementation, but **this milestone adds no map renderer, interface, Territory API or deployment**. State/UT polygons and any necessary commercial distribution permission remain prerequisites for a production Territory Atlas. The existing national outline and city markers are useful now within their documented terms.
