# Status and known gaps

Last reviewed 25 December 2026. Update this page when you fix or find a gap.

**In short:** the software works from end to end, the calculations are tested, and the levels have been compared with real events. Drought levels are a fair match. Flood levels are weak, but each rain warning now says whether a second rain source agrees, and the ones that agree are more reliable. A flood outlook for the next five days separates floods better than the level does, but still misses most of them. The system is not ready for operational use, because of that weakness, because fresh data must be fetched by the user, and because nothing is sent to anyone.

| Area | State |
| --- | --- |
| Offline API and dashboard | Working |
| Drought classification | Working, fair match with vegetation, weak match with declared emergencies |
| Flood classification | Working, weak match with recorded floods; confirmed warnings are about twice as common around floods |
| River data | Out of use since the upstream model changed (gap 2) |
| Data refresh | Daily and automatic, on a separate branch |
| Flood outlook, next five days | Working, fair match with recorded floods, misses about seven in ten |
| Drought forecast | Not built |
| Alert delivery | Not built |
| Login and operator tools | Not built |

## Most important gaps

### 1. Flood levels are a weak guide on their own

Against 245 recorded floods, the flood score separates flood periods from ordinary ones with a score of 0.68, where 0.50 is a coin toss and 1.00 is perfect. Look at the label next to the level: warnings confirmed by a second rain source are about twice as common around floods as in ordinary weeks, and unconfirmed ones are no more common. About one ordinary period in four still has a confirmed warning.

Replacing the rain source and adding soil wetness, seasons, or upstream rain were all tested and did not hold up ([details](methodology.md#changes-that-were-tested-and-rejected)). The likely reasons are that local rain is not the rain that fills a river, a single wet day is common in the rainy season, and gridded rain misses local storms. Treat a flood level as "unusually wet", not as "a flood is likely".

Drought levels do better, 0.77 against vegetation. Moderate drought is common by design, though: sites were at moderate or worse in about 33% of months in 1994–2023, so roughly eleven drought alerts across 34 sites is an ordinary month. All figures and their limits are in the [methodology](methodology.md#validation).

### 2. River data is out of use

On 10 December 2026 the upstream river model changed and most flows dropped overnight. The system ignores values from that day on. The last usable value, from 9 December, is now more than 10 days old, so **no site uses river flow and flood levels rest on rain alone**. The upstream values were still low at the refresh on 25 December. If they recover but the bad period stays in the archive, river data stays ignored until a maintainer downloads the series again.

### 3. Fresh data needs a step by the user

New data is published every day on a separate branch ([how to get it](data.md#automatic-refresh)). A running dashboard does not load it by itself. The files on `main` end on 20 December 2026 for daily data and in November for monthly data. The dashboard warns when data is more than a week old. The refresh depends on free services: Open-Meteo limits requests per network address, so some sites can miss a day, and nobody is told about a failed run except through GitHub.

### 4. The daily rain source drifts

Yearly rain in the daily files changes by more than 1.5 times between 1994–2003 and 2018–2025 at 11 of 34 sites. Drought no longer uses these files, but the flood level and dry-day count still do. Where the source became wetter over time, recent rain ranks too high. The second rain source drifts less, but Khartoum and Kassala are still more than 1.5 times wetter in 2014–2023 than in 1994–2003, so warnings there are confirmed too easily.

### 5. The outlook is short-lived and nothing is delivered

The flood outlook covers five days, so it is only useful with [fresh data](data.md#automatic-refresh). Otherwise the dashboard says that no current forecast exists. The outlook creates no alert, it does not cover rivers, and there is no drought forecast. Nobody receives anything unless they open the dashboard.

## Data gaps

| Gap | Effect |
| --- | --- |
| Rain comes from gridded estimates, only partly corrected with rain gauges | Local storms can be missed or smoothed out |
| River flow is modelled, not measured | Absolute values can be far from reality; only the rank is used |
| Two daily sources: ERA5 for 7 sites, NASA POWER for 27 | Flood levels are not strictly comparable between sites |
| NASA POWER files have no evapotranspiration | `water_balance_mm` equals rainfall at 27 sites |
| Missing rain inside a series counts as zero | No effect today, because the archive has no missing days, but a future gap would look dry |
| Wau's modelled river fades from about 49 m³/s to 0 | Wau has no river-based flood risk |
| 34 points for eight countries | Most districts are not covered |
| Five sites have no vegetation data | Their drought level has no second opinion |
| Vegetation covers a whole district | It can differ from conditions at the site |
| No soil moisture, crop, or exposure data | The drought level means a rain deficit only |
| ARC2 has 62 days without data since 1994, 18 of them in 2024 | They count as dry; the check is skipped when more than 2 of the last 10 days are missing |
| News floods cluster in large cities and recent years | The flood validation says more about Nairobi than about small towns |

## Method gaps

| Gap | Effect |
| --- | --- |
| Flood ranks ignore the season | An unusual dry-season rise in a river can stay low. Season-aware rain ranks were tested and did not help |
| River-led flood warnings cannot be confirmed | There were too few to measure how reliable they are |
| SPI is weak in very dry months | In the dry season tiny amounts of rain can move the index; SPI-1 can be empty for desert sites |
| Drought covers complete months only | The newest weeks are not included, and the level can be up to two months behind |
| Long droughts do not raise the level | El Fasher, Nyala, Khartoum, Kassala, and Gulu have SPI-12 below −2, which is only shown as a number |
| Dry seasons are not marked | A drought level in a normally dry season matters less, and the dashboard does not say so |

## Dashboard gaps

| Gap | Effect |
| --- | --- |
| No accessibility review, English only | Limits who can use it |
| Phone layout works but is not designed for phones | Long scrolling |
| Only the sorting, filtering, and counting logic has tests, and there is no linting | Page layout is checked by eye |
| Bundle is over 500 kB | Slower first load; the build prints a warning |
| Map area is fixed | A site outside the region would not appear |

## Backend and operations gaps

| Gap | Effect |
| --- | --- |
| No login, rate limiting, or production deployment guide | Do not expose the API to the internet as it is |
| No logging, metrics, or backups | Problems are only visible in the console |
| `/alerts` returns no total | Clients cannot tell if more alerts exist |
| The analysis endpoint has no response schema | Its shape is not checked or shown in the API docs |
| The interactive page at `/docs` loads files from a public CDN | That page alone needs a network connection |
| Data files are cached until restart | Rebuilt data needs an API restart |
| Dependencies have minimum versions, not exact ones | A future release could break a fresh install |
| `.env.sample` uses a relative database path | It works only when the API starts from `backend/` |
| `pyyaml` is listed but not imported directly | Slightly larger install |

## Recently fixed

- New data is downloaded, tested, and published every day.
- A tested flood outlook covers the next five days.
- Flood warnings say whether a second rain source agrees.
- The flood check uses 245 recorded floods instead of 139.
- Drought uses CHIRPS v3, which drifts far less than the daily files and matches vegetation better. The earlier source had Gambela at extreme and missed Gulu.
- Levels are compared with recorded floods, drought emergencies, and vegetation, and the results are published.
- Vegetation is shown as a second opinion, and SPI-6 and SPI-12 are reported.
- The download scripts extend existing files and cover all sources.
- Only complete months are used for drought.
- The dashboard sorts and filters alerts, separates rain from river flow, warns about old data, and has a map that works with a keyboard.
- Flood scores are true percentile ranks. The previous method put Malakal and Juba on flood watch on almost half of all days.
- River points for Gode, Semera, Gambela, Mandera, and Kismayo were moved onto the real channel.
- River values are ignored after a change in the upstream model, when they are too old, or when the record drifts.
- Corrected results replace stored ones on restart, and alerts from earlier snapshots are hidden by default.
- South Sudan is back on the map.
- Continuous integration runs the backend tests and the frontend build.

## Older documentation

Early revisions describe a version with PostgreSQL, Docker, live weather calls, and Gemini-written alerts. It was replaced by the offline design in December 2026. Ignore its setup steps.
