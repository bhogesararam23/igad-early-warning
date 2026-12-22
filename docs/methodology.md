# Methodology

## Drought

Drought is a rainfall deficit relative to the local climate, not a high daily rainfall total. For each site:

1. Daily precipitation is summed to calendar months.
2. For each calendar month, a gamma distribution is fitted to 1994–2023 totals, with a separate probability of zero rainfall.
3. SPI-1 uses the latest month. SPI-3 uses the latest three-month total.
4. Classes follow common SPI practice:
   - SPI > -0.5: low
   - -1.0 < SPI ≤ -0.5: moderate
   - -1.5 < SPI ≤ -1.0: high
   - SPI ≤ -1.5: extreme

Consecutive dry days and 30-day rainfall are reported as supporting indicators.

## Flood

A single regional rainfall threshold is misleading in the IGAD region. Lodwar and Kisumu do not share a climate. Flood watch therefore uses each site's own 1994–2023 distribution:

- daily rainfall relative to the local 95th and 99th percentiles
- 3-day rainfall relative to the local 95th and 99th percentiles
- river discharge relative to the local 90th, 95th, and 99th percentiles, when a GloFAS cell can be snapped to a channel

The flood score is the stronger of the rainfall and river signals. Classes:

- score < 0.45: low
- 0.45–0.70: moderate
- 0.70–0.88: high
- ≥ 0.88: extreme

## Combined status

The location status is the more severe of the drought and flood classes. Alerts are issued for moderate, high, and extreme drought or flood.

## Limits

This is a monitoring and watch system built from open reanalysis and a global hydrological model. It is not a substitute for national meteorological services, river gauges, or official warnings. GloFAS cells can miss small rivers, and ERA5 rainfall is a 25 km product.
