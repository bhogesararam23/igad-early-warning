# User guide

This guide covers the dashboard at `http://localhost:5173`. To start it, follow the [quick start](../README.md#quick-start). Screenshots show the snapshot of 20 December 2026.

## Risk levels

| Level | Drought: recent rain is | Flood: today's rain or river flow is |
| --- | --- | --- |
| Low | near or above normal | within the usual range |
| Moderate | somewhat below normal | higher than on 95% of past days |
| High | well below normal | higher than on 99% of past days |
| Extreme | far below normal | higher than on 99.9% of past days |
| Unknown | not enough data to tell | not used |

"Normal" always means normal for that site. For drought it also means normal for that time of year. The overall level is the worse of drought and flood.

Drought levels match past events fairly well and flood levels only weakly. See [Validation](methodology.md#validation). A level says how unusual conditions are. It does not predict damage, and it is not a forecast. The [flood outlook](#flood-outlook) is.

## Overview

![Regional overview](images/overview.webp)

- **Notice:** appears when the data is more than a week old.
- **Counts** at the top cover the sites shown.
- **Flood outlook:** how many of the sites shown have a raised outlook, and until when.
- **Map:** each dot is a site, coloured by its overall level. Hover for the name and click to open the site, or move through the dots with Tab and press Enter. Brown countries are IGAD members and grey ones are neighbours.
- **Site list:** shows both hazard levels, the [label of a flood warning](#flood-warning-labels), a mark if the flood outlook is raised, SPI-3 and its last month, and the date of the flood data.

The menu at the top right limits the map, list, and counts to one country.

![Overview filtered to South Sudan](images/overview-country-filter.webp)

## Site page

![Gambela site page](images/site-gambela.webp)

| Item | Meaning |
| --- | --- |
| Flood outlook | Whether the coming five days look unusually wet, and the rain expected. |
| 3-month rain | Rain over the last three complete months, and the normal amount for those months. |
| SPI-3 / 6 / 12 | Rain over the last 3, 6, and 12 months compared with normal. 0 is normal, negative is drier. SPI-3 sets the drought level. A low SPI-12 means the shortage has lasted a long time. |
| Vegetation | How green the district is, as a share of normal for that month. If drought is high and vegetation is normal, check local conditions. |
| Dry days | Days in a row, up to the data date, with less than 1 mm of rain. |
| Daily and 3-day rain | Totals ending on the flood data date. They come from a different source than the drought rain. |
| Second rain source | Three-day rain within 100 km from another satellite product, and whether the recent rain is unusual for the site. |
| River flow | Modelled flow and its date, which can be earlier than the rain date. |

The charts show the last 12 months of rain, the last 12 months of river flow where it is usable, and SPI for the last three years. Long stretches below −1 mark dry periods.

### Flood warning labels

| Label | What to do with it |
| --- | --- |
| Confirmed | A second rain source agrees. Such warnings are about twice as common around floods as in ordinary weeks. Take it seriously. |
| Not confirmed | The second source saw nothing unusual. Such warnings were as common in ordinary weeks as around floods. Check local conditions first. |
| River flow | River flow sets the level, so rain data cannot confirm it. |
| Not checked | The second source lacks some of the last three days. |

The label never changes the level. No label means there is no flood warning.

### Flood outlook

| Text | What it means |
| --- | --- |
| Raised | Forecast rain and wet ground together are higher than in 95% of past forecasts for the site. This is about 2.6 times as common before floods as at other times. Prepare, and follow the national forecast. |
| Not raised | Nothing unusual is expected. About seven in ten recorded floods still came without a raised outlook, so this is not an all-clear. |
| Ended | The five days are over. The data needs a refresh. |
| No recent forecast | The forecast or the measured rain before it is missing. |

The outlook covers rain only, not rivers. It never changes a level and creates no alert.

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

There is an alert for every site at moderate or above, one per hazard. Each gives the level, the numbers behind it, a suggested action, and the data date. A drought alert also says whether vegetation agrees. The list shows current alerts only, most severe first, and the menus filter it by country, hazard, and level.

The suggested actions are general advice by level. They are not tailored to a site and do not replace instructions from local authorities.

## Methodology page

![Methodology page](images/methodology.webp)

A short explanation of the rules, how well past levels matched real events, and source citations. The full version is in [methodology.md](methodology.md).

## Common problems

| Problem | Fix |
| --- | --- |
| "Could not load the offline early-warning snapshot" | The API is not running. Start it on port 8000. |
| Results did not change after rebuilding the data | Restart the API. It reads the files once at startup. |
| The date looks old | Your copy holds an older snapshot. Get the newest data as described in [Automatic refresh](data.md#automatic-refresh). |
