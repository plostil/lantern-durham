# Data quality report

Real recorded crime from data.police.uk, not sample data. Independent project, not a Durham Constabulary service. Counts are recorded incidents, not risk per person.

## Summary

| Check | Result |
| --- | --- |
| Period | November 2023 to October 2026 |
| Months present | 36 of 36 |
| Rows in the Durham Constabulary files | 228,617 |
| Incidents inside the map | 20,208 (8.8%) |
| Of those, used by the default forecast | 19,573 |
| Loader against prototype | **They match**, for every crime type, month and square. |

## What happened to every row

| Outcome | Rows | Share |
| --- | ---: | ---: |
| Kept | 20,208 | 8.8% |
| Bad month | 0 | 0.0% |
| Missing crime type | 0 | 0.0% |
| Missing location | 25 | 0.0% |
| Outside the map | 208,384 | 91.1% |
| Identical row with the same crime ID | 0 | 0.0% |
| **Total** | **228,617** | 100.0% |

Most rows fall outside because the force covers all of County Durham and Darlington, while the map covers a 7 km by 7.25 km area around Durham City.

## Checks

**Missing months.** None. Missing months are left out of every total and average below, not counted as zero.

**Crime types.** All are standard police.uk categories.

**Duplicates with a crime ID.** 0 identical rows were removed from the map area (0 across the whole force). 14 crime IDs appear on more than one row with different details, such as the outcome or location (2 of them inside the map). Those rows were kept.

**Repeats without a crime ID.** 42,639 rows have no ID (type: anti-social behaviour). Of these, 12,525 look the same as an earlier row, 1,094 of them inside the map. They were kept: with only a month and a shared map point published, a true duplicate can't be told apart from a second incident.

**Resubmitted months.** Durham has resubmitted data for March 2024 (613), April 2025 (516), May 2025 (530), February 2026 (592). Incidents inside the map are in brackets; all months range from 449 (December 2024) to 708 (October 2025).

**Unusual totals.** Months far from a crime type's own median (modified z-score above 3.5), most extreme first: Bicycle theft in November 2024, 21 against a median of 3; Anti-social behaviour in October 2025, 178 against a median of 89; Bicycle theft in February 2024, 16 against a median of 3; Other crime in December 2025, 31 against a median of 14.5; Vehicle crime in April 2026, 26 against a median of 10; Violence and sexual offences in June 2026, 129 against a median of 186.5. These were kept, and the data does not say why they differ.

## Loader against prototype

Both read the same raw files. Prototype totals were read from its own page in a browser, before any duplicates were removed, for 36 months. Square counts came from its internal grid.

| View | Loader | Prototype | Months that differ | Square-months that differ |
| --- | ---: | ---: | ---: | ---: |
| All types, drugs and weapons left out | 19,573 | 19,573 | 0 | 0 |
| All types | 20,208 | 20,208 | 0 | 0 |
| Anti-social behaviour | 3,327 | 3,327 | 0 | 0 |
| Bicycle theft | 180 | 180 | 0 | 0 |
| Burglary | 785 | 785 | 0 | 0 |
| Criminal damage and arson | 1,534 | 1,534 | 0 | 0 |
| Drugs | 479 | 479 | 0 | 0 |
| Other crime | 527 | 527 | 0 | 0 |
| Other theft | 1,064 | 1,064 | 0 | 0 |
| Possession of weapons | 156 | 156 | 0 | 0 |
| Public order | 1,689 | 1,689 | 0 | 0 |
| Robbery | 122 | 122 | 0 | 0 |
| Shoplifting | 3,274 | 3,274 | 0 | 0 |
| Theft from the person | 98 | 98 | 0 | 0 |
| Vehicle crime | 403 | 403 | 0 | 0 |
| Violence and sexual offences | 6,570 | 6,570 | 0 | 0 |

## What this means for Phase 2

- **Few distinct locations.** Published locations are moved to shared map points. Inside the map there are only 661 points, in 256 of 812 squares. The other 556 squares recorded nothing in any month, so scores should also be reported on the active squares alone.
- **The simple average will be hard to beat.** Over the whole period, the busiest 41 squares (5%) hold 70.0% of default-forecast incidents. The ten busiest map points alone hold 27.3% of all incidents inside the map.
- **Some busy points are institutions.** The most common location labels are Parking Area (1,133), Nightclub (956), Back Wynyard Grove (830), Prison (723), Station Bank (698), Hospital (655). Where a label is a site such as a prison or hospital, its count may say more about that site than about the streets around it.
- **Drugs and weapons stay out by default.** The clean data keeps 635 of these records, flagged, so the choice can be tested.
- **Short history.** With 12 months of look-back, 24 months remain for training and testing.

## Limits

- British Transport Police publish separately and are not loaded, so crimes they recorded at Durham station may be missing.
- The data gives the month, not the day or time.
- Recorded crime is not all crime: it depends on what people report and how it is recorded.

## Incidents inside the map

| Crime type | Total | Monthly average | Lowest month | Highest month |
| --- | ---: | ---: | ---: | ---: |
| Violence and sexual offences | 6,570 | 182.5 | 129 | 221 |
| Anti-social behaviour | 3,327 | 92.4 | 49 | 178 |
| Shoplifting | 3,274 | 90.9 | 58 | 122 |
| Public order | 1,689 | 46.9 | 28 | 66 |
| Criminal damage and arson | 1,534 | 42.6 | 25 | 61 |
| Other theft | 1,064 | 29.6 | 18 | 42 |
| Burglary | 785 | 21.8 | 2 | 54 |
| Other crime | 527 | 14.6 | 6 | 31 |
| Drugs * | 479 | 13.3 | 6 | 23 |
| Vehicle crime | 403 | 11.2 | 4 | 26 |
| Bicycle theft | 180 | 5.0 | 0 | 21 |
| Possession of weapons * | 156 | 4.3 | 0 | 11 |
| Robbery | 122 | 3.4 | 0 | 9 |
| Theft from the person | 98 | 2.7 | 0 | 7 |

\* Left out of the default forecast.

| Month | Incidents | Default forecast |
| --- | ---: | ---: |
| November 2023 | 560 | 537 |
| December 2023 | 512 | 487 |
| January 2024 | 498 | 491 |
| February 2024 | 538 | 520 |
| March 2024 | 613 | 583 |
| April 2024 | 597 | 575 |
| May 2024 | 562 | 549 |
| June 2024 | 624 | 596 |
| July 2024 | 563 | 543 |
| August 2024 | 547 | 531 |
| September 2024 | 557 | 540 |
| October 2024 | 647 | 627 |
| November 2024 | 537 | 523 |
| December 2024 | 449 | 436 |
| January 2025 | 594 | 571 |
| February 2025 | 453 | 438 |
| March 2025 | 477 | 456 |
| April 2025 | 516 | 494 |
| May 2025 | 530 | 516 |
| June 2025 | 568 | 548 |
| July 2025 | 593 | 570 |
| August 2025 | 573 | 559 |
| September 2025 | 582 | 558 |
| October 2025 | 708 | 693 |
| November 2025 | 638 | 628 |
| December 2025 | 561 | 547 |
| January 2026 | 493 | 470 |
| February 2026 | 592 | 577 |
| March 2026 | 589 | 570 |
| April 2026 | 579 | 562 |
| May 2026 | 598 | 580 |
| June 2026 | 514 | 499 |
| July 2026 | 570 | 562 |
| August 2026 | 544 | 535 |
| September 2026 | 494 | 486 |
| October 2026 | 638 | 616 |

## Source

Street-level crime, Durham Constabulary, [data.police.uk](https://data.police.uk/data/), zip downloaded 2026-12-26. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). File checksums are in `raw_manifest.json`.
