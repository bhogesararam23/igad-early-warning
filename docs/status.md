# Status and known gaps

Last reviewed 24 December 2026. Update this page when you fix or find a gap.

**In short:** the software works from end to end, and the calculations are tested. The warnings are not ready for operational use, because the thresholds are unproven, the data is refreshed by hand, and nothing is sent to anyone.

| Area | State |
| --- | --- |
| Offline API and dashboard | Working |
| Drought classification | Working, not validated against past droughts |
| Flood classification | Working, not validated against past floods |
| River data | Working for 12 of 13 river sites, at risk (gap 2) |
| Data refresh | Manual and incomplete |
| Forecast | Not built |
| Alert delivery | Not built |
| Login and operator tools | Not built |

## Most important gaps

### 1. Thresholds have not been validated

No level has been compared with a recorded drought or flood. The flood cut-offs (95th, 99th, and 99.9th percentile), the 10 mm rain minimum, and the river checks are judgement calls. A level says how rare a value is, not how harmful it will be.

Moderate drought is also common by design. In 1994–2023, sites were at moderate or worse in about 32% of months, so roughly ten drought alerts across 34 sites is an ordinary day. The [methodology](methodology.md#how-often-each-level-occurs) gives the full figures.

### 2. River data may stop being usable

On 10 December 2026 the upstream river model changed and most flows dropped overnight. The system ignores values from that day on, so the last usable river value is from 9 December. If the break remains at the next refresh, that value will be more than 10 days old and flood risk will rest on rain alone. If the upstream values recover but the bad period stays in the archive, river data stays ignored until a maintainer downloads the series again.

### 3. Refreshing the data is manual and incomplete

- The download script skips files that already exist, so running it does not bring in new days.
- Its end dates are fixed in the code.
- It cannot rebuild the seven ERA5 sites, because it only calls NASA POWER for climate.
- Nothing on the dashboard warns that the data is old. It only shows the date.

### 4. The rainfall record may drift

River records are checked for long-term drift, but rainfall records are not. Some change a lot. Mean yearly rain at Kisumu goes from about 1,760 mm in 1994–2003 to 2,790 mm in 2018–2025, while at Addis Ababa it falls from about 1,790 mm to 1,360 mm. This could be real change or a change in the source product, and it has not been investigated. If it is the source, drought is understated at sites like Kisumu and overstated at sites like Addis Ababa.

### 5. There is no forecast or delivery

The system describes the latest data day. It does not look ahead, and nobody receives an alert unless they open the dashboard.

## Data gaps

| Gap | Effect |
| --- | --- |
| Rain comes from gridded estimates, not rain gauges | Local storms can be missed or smoothed out |
| River flow is modelled, not measured | Absolute values can be far from reality; only the rank is used |
| Two climate sources: ERA5 for 7 sites, NASA POWER for 27 | Sites are not strictly comparable with each other |
| NASA POWER files have no evapotranspiration | `water_balance_mm` equals rainfall at 27 sites |
| Missing rain inside a series counts as zero | No effect today, because the archive has no missing days, but a future gap would look dry |
| Wau's modelled river fades from about 49 m³/s to 0 | Wau has no river-based flood risk |
| 34 points for eight countries | Most districts are not covered |
| No soil moisture, vegetation, crop, or exposure data | Drought means a rain deficit only |

## Method gaps

| Gap | Effect |
| --- | --- |
| Flood ranks ignore the season | An unusual dry-season rise in a river can stay low |
| SPI is weak in very dry months | In the dry season tiny amounts of rain can move the index; SPI-1 is empty for some Sudan sites |
| Early in a month SPI-3 covers little more than two months | The index reacts more to the previous two months |
| Only SPI-1 and SPI-3 are computed | Long droughts, which need SPI-6 or SPI-12, are not measured |
| No confidence value | A level looks equally certain at every site |

## Dashboard gaps

| Gap | Effect |
| --- | --- |
| Rain and river flow share one axis | Rain looks flat beside a large river |
| The latest SPI point is not marked as an unfinished month | It can be read as a full month |
| Alerts are not sorted by severity and have no filter | The most serious alert can be far down the list |
| Counts ignore the country filter | They always show the whole region |
| Map dots cannot be reached by keyboard | Keyboard users need the site list |
| No accessibility review, English only | Limits who can use it |
| Phone layout works but is not designed for phones | Long scrolling |
| No automated frontend tests or linting | Only the build is checked |
| Bundle is over 500 kB | Slower first load; the build prints a warning |
| Map area is fixed | A site outside the region would not appear |

## Backend and operations gaps

| Gap | Effect |
| --- | --- |
| No login, rate limiting, or production deployment guide | Do not expose the API to the internet as it is |
| No logging, metrics, or backups | Problems are only visible in the console |
| `/overview` runs one query per site | Fine for 34 sites, slow for thousands |
| `/alerts` returns no total | Clients cannot tell if more alerts exist |
| The analysis endpoint has no response schema | Its shape is not checked or shown in the API docs |
| The interactive page at `/docs` loads files from a public CDN | That page alone needs a network connection |
| Data files are cached until restart | Rebuilt data needs an API restart |
| Dependencies have minimum versions, not exact ones | A future release could break a fresh install |
| `.env.sample` uses a relative database path | It works only when the API starts from `backend/` |
| `pyyaml` and `numpy` are listed but not imported directly | Slightly larger install |

## Recently fixed

- Unfinished months are compared with the same days in earlier years. Massawa and Kisumu had each been one level too high.
- Flood scores are true percentile ranks. The previous method put Malakal and Juba on flood watch on almost half of all days.
- River points for Gode, Semera, Gambela, Mandera, and Kismayo were moved onto the real channel.
- River values are ignored after a change in the upstream model, when they are too old, or when the record drifts.
- Corrected results replace stored ones on restart, and alerts from earlier snapshots are hidden by default.
- South Sudan is back on the map.
- Continuous integration runs the backend tests and the frontend build.

## Older documentation

Early revisions describe a version with PostgreSQL, Docker, live weather calls, and Gemini-written alerts. It was replaced by the offline design in December 2026. Ignore its setup steps.
