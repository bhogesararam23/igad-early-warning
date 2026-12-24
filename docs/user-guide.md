# User guide

This guide covers the dashboard at `http://localhost:5173`. To start it, follow the [quick start](../README.md#quick-start). Screenshots show the snapshot of 15 December 2026.

## Risk levels

| Level | Drought: recent rain is | Flood: today's rain or river flow is |
| --- | --- | --- |
| Low | near or above normal | within the usual range |
| Moderate | somewhat below normal | higher than on 95% of past days |
| High | well below normal | higher than on 99% of past days |
| Extreme | far below normal | higher than on 99.9% of past days |
| Unknown | not enough data to tell | not used |

"Normal" always means normal for that site. For drought it also means normal for that time of year. The overall level is the worse of drought and flood.

A level says how unusual conditions are. It does not predict damage, and it is not a forecast.

## Overview

![Regional overview](images/overview.webp)

- **Counts** at the top cover all 34 sites.
- **Map:** each dot is a site, coloured by its overall level. Hover for the name and click to open the site. Brown countries are IGAD members and grey ones are neighbours.
- **Site list:** shows both hazard levels, SPI-3, rain over the last 30 days, and the data date.

The menu at the top right limits the map and list to one country. The counts stay regional.

![Overview filtered to South Sudan](images/overview-country-filter.webp)

## Site page

![Gambela site page](images/site-gambela.webp)

| Item | Meaning |
| --- | --- |
| SPI-3 | Rain over the last three calendar months compared with normal. 0 is normal, negative is drier, and −1.5 or below is extreme. |
| Dry days | Days in a row, up to the data date, with less than 1 mm of rain. |
| Daily, 3-day, 30-day rain | Totals ending on the data date. |
| River flow | Modelled flow and its date, which can be earlier than the rain date. |

The first chart shows the last 12 months of rain and river flow. The second shows SPI for the last three years, where long stretches below −1 mark dry periods.

> [!NOTE]
> Rain and river flow share one vertical axis. Next to a large river, the rain lines look flat even in wet weeks. Use the rain figures above the chart.

### When river data is not used

Some sites have a river but no usable data. The page then gives the reason and flood risk is based on rain alone.

![Wau site page showing that the river record is not used](images/site-wau.webp)

| Message | Reason |
| --- | --- |
| No river series | The site has no river in the archive. |
| Not used: no real channel in the model | The model point carries almost no water. |
| Not used: model record is unreliable | Flow in the model changes too much over the years to be compared. |
| Not used: no recent value | The last good value is more than 10 days older than the rain data. |

## Alerts

![Regional alerts](images/alerts.webp)

There is an alert for every site at moderate or above, one per hazard. Each gives the level, the numbers behind it, a suggested action, and the data date. The list shows current alerts only, and it is not sorted by severity, so read the whole list.

The suggested actions are general advice by level. They are not tailored to a site and do not replace instructions from local authorities.

## Methodology page

![Methodology page](images/methodology.webp)

A short explanation of the rules with source citations. The full version is in [methodology.md](methodology.md).

## Common problems

| Problem | Fix |
| --- | --- |
| "Could not load the offline early-warning snapshot" | The API is not running. Start it on port 8000. |
| Results did not change after rebuilding the data | Restart the API. It reads the files once at startup. |
| The date looks old | The archive is updated by hand. See [Data](data.md#rebuild-steps). |
