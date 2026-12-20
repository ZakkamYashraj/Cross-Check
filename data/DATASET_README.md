# Road accidents in India: states, cities, causes, Tamil Nadu

Official Indian road-accident statistics, as tables. Who gets hurt and how (road user, hitting vehicle, age), why (speeding, drunk driving, wrong side, phone use, red-light jumping), where (state, 50+ big cities including Chennai, junction type, near schools or homes, road condition and potholes), when (hour of day, month, year) and in what weather. Years range from 1993 (Tamil Nadu) to 2023 (state totals). India does not publish one row per crash, so every file here is a count.

## Source and licence

**Real.** Two Government of India series, both under the Government Open Data License - India (GODL-India): the Ministry of Road Transport & Highways (MoRTH) yearly report *Road Accidents in India*, and the National Crime Records Bureau (NCRB) report *Accidental Deaths & Suicides in India* (ADSI). Taken from these Kaggle copies of the report tables: [zsinghrahulk/road-accidents-india-2017-2020](https://www.kaggle.com/datasets/zsinghrahulk/road-accidents-india-2017-2020) (CC0), [manugupta/road-accidents-in-india](https://www.kaggle.com/datasets/manugupta/road-accidents-in-india), [dxtnikhil/acc-mode](https://www.kaggle.com/datasets/dxtnikhil/acc-mode) (CC0), [nidzsharma/cities-wise-road-accident-2019](https://www.kaggle.com/datasets/nidzsharma/cities-wise-road-accident-2019) (CC0), [aryakittukrishnasai/road-accidents-in-india](https://www.kaggle.com/datasets/aryakittukrishnasai/road-accidents-in-india) (MoRTH 2019 state tables, CC0), [ravat1920/road-accident-india](https://www.kaggle.com/datasets/ravat1920/road-accident-india) (only its MoRTH 2019-2023 state table; we did not use its synthetic records), [greeshmagirish/road-accidents-in-india-20142017](https://www.kaggle.com/datasets/greeshmagirish/road-accidents-in-india-20142017) (road condition), [doctri/accidental-deaths-suicides-in-india-adsi2019](https://www.kaggle.com/datasets/doctri/accidental-deaths-suicides-in-india-adsi2019) (NCRB 2019, CC0), [shalininair13/study-of-road-accidents-in-india20172019](https://www.kaggle.com/datasets/shalininair13/study-of-road-accidents-in-india20172019) (NCRB 2017-2018) and [mkbamcspsgct/tamilnadu-road-accident-1993-2018](https://www.kaggle.com/datasets/mkbamcspsgct/tamilnadu-road-accident-1993-2018) (Tamil Nadu). We checked them against the published reports (for example 2019: 4,49,002 accidents in India; Tamil Nadu 57,228 accidents and 10,525 deaths; Chennai 6,871 accidents and 1,252 deaths; 3,19,028 accidents from over-speeding; Tamil Nadu 2023: 67,213 accidents). We reshaped the tables to one row per state (or city), year and category, gave each state and city one spelling, and blanked the All-India 'share of deaths' (the source has 87.2% for 2020, which is wrong).

## Files

### `india_states_2017_2020.csv` (148 rows, 6 KB)

MoRTH. One row per state / UT per year.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or Union Territory ('All India' = national total) | 37 distinct, e.g. Andhra Pradesh |  |
| `year` | Year | 2017 to 2020 |  |
| `accidents` | Road accidents (2017 not in the source table) | 1 to 467044 | 26% |
| `killed` | Persons killed | 0 to 151417 | 1% |
| `injured` | Persons injured | 1 to 470975 | 1% |
| `accidents_per_lakh_population` | Accidents per 1,00,000 people | 0 to 189.4 | 3% |
| `killed_per_lakh_population` | Deaths per 1,00,000 people | 0 to 23.2 | 3% |
| `share_of_india_deaths_pct` | This state's share of all road deaths in India, % | 0 to 15 | 3% |

### `india_states_accidents_2019_2023.csv` (190 rows, 4 KB)

MoRTH 2023 report. Road accidents per state per year, 2019-2023.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or UT | 38 distinct, e.g. Andhra Pradesh |  |
| `year` | Year | 2019 to 2023 |  |
| `accidents` | Road accidents | 0 to 480583 | 3% |

### `tamil_nadu_1993_2018.csv` (26 rows, 2 KB)

Tamil Nadu, one row per year, 1993-2018, by how bad the accident was.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `year` | Year | 1993 to 2018 |  |
| `fatal_accidents` | Accidents where someone died | 6528 to 16092 |  |
| `killed` | Persons killed | 7349 to 17218 |  |
| `grievous_injury_accidents` | Accidents with grievous (serious) injury | 3562 to 7388 |  |
| `grievously_injured` | Persons grievously injured | 5100 to 9400 |  |
| `minor_injury_accidents` | Accidents with minor injury only | 17957 to 46908 |  |
| `minor_injured` | Persons with minor injuries | 27226 to 73742 |  |
| `non_injury_accidents` | Accidents where no one was hurt | 1211 to 8352 |  |
| `total_accidents` | All accidents | 34925 to 71431 |  |
| `total_killed_or_injured` | Persons killed + injured | 39675 to 99381 |  |

### `india_states_by_violation_2019.csv` (222 rows, 11 KB)

MoRTH 2019. Accidents by the traffic rule broken, per state.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or UT | 37 distinct, e.g. Andhra Pradesh |  |
| `year` | Year | 2019 to 2019 |  |
| `violation` | Over-speeding, Drunk driving / drugs, Driving on wrong side, Jumping red light, Using mobile phone, Other | Driving on wrong side, Drunk driving / drugs, Jumping red light, Other, Over-speeding, Using mobile phone |  |
| `accidents` | Accidents | 0 to 319028 |  |
| `killed` | Persons killed | 0 to 101723 |  |
| `grievously_injured` | Persons grievously injured | 0 to 123176 |  |
| `minor_injured` | Persons with minor injuries | 0 to 203674 |  |
| `injured` | All injured | 0 to 326850 |  |

### `india_states_by_road_user_2019.csv` (370 rows, 19 KB)

MoRTH 2019. Accidents and casualties by type of road user (pedestrian, cyclist, two-wheeler, car...), per state.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or UT | 37 distinct, e.g. Andhra Pradesh |  |
| `year` | Year | 2019 to 2019 |  |
| `road_user` | Pedestrian, Bicycle, Two-wheeler, Auto-rickshaw, Car / taxi / van / LMV, Truck or lorry, Bus, E-rickshaw / other non-motorised, Other, Total | 10 distinct, e.g. Pedestrian |  |
| `accidents` | Accidents | 0 to 449002 |  |
| `killed` | Persons killed | 0 to 151113 |  |
| `killed_male` | Men killed | 0 to 129317 |  |
| `killed_female` | Women killed | 0 to 21796 |  |
| `grievously_injured` | Persons grievously injured | 0 to 184136 |  |
| `minor_injured` | Persons with minor injuries | 0 to 267225 |  |

### `india_states_killed_by_hitting_vehicle_2019.csv` (666 rows, 30 KB)

MoRTH 2019. Pedestrians and two-wheeler riders killed, by the vehicle that hit them, per state.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or UT | 37 distinct, e.g. Andhra Pradesh |  |
| `year` | Year | 2019 to 2019 |  |
| `victim` | Pedestrian or Two-wheeler rider | Pedestrian, Two-wheeler rider |  |
| `hit_by` | Vehicle that hit them (Total = all) | 9 distinct, e.g. Bicycle |  |
| `killed` | Persons killed | 0 to 56136 |  |

### `india_states_pedestrians_killed_by_age_2019.csv` (259 rows, 7 KB)

MoRTH 2019. Pedestrians killed by age group and sex, per state.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or UT | 37 distinct, e.g. Andhra Pradesh |  |
| `year` | Year | 2019 to 2019 |  |
| `age_group` | Under 18, 18-25, 25-35, 35-45, 45-60, 60+, Age not known | 18-25, 25-35, 35-45, 45-60, 60+, Age not known, Under 18 |  |
| `killed_male` | Men / boys killed | 0 to 4377 |  |
| `killed_female` | Women / girls killed | 0 to 1164 |  |

### `india_states_by_weather_2019.csv` (185 rows, 8 KB)

MoRTH 2019. Accidents by weather at the time, per state.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or UT | 37 distinct, e.g. Andhra Pradesh |  |
| `year` | Year | 2019 to 2019 |  |
| `weather` | Sunny / clear, Rainy, Foggy / misty, Hail / sleet, Others | Foggy / misty, Hail / sleet, Others, Rainy, Sunny / clear |  |
| `accidents` | Accidents | 0 to 330295 |  |
| `killed` | Persons killed | 0 to 103765 |  |
| `grievously_injured` | Persons grievously injured | 0 to 132184 |  |
| `minor_injured` | Persons with minor injuries | 0 to 207452 |  |
| `injured` | All injured | 0 to 339636 |  |

### `india_states_by_traffic_control_2019.csv` (222 rows, 11 KB)

MoRTH 2019. Accidents by how the junction or road was controlled, per state.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or UT | 37 distinct, e.g. Andhra Pradesh |  |
| `year` | Year | 2019 to 2019 |  |
| `traffic_control` | Traffic light, Police controlled, Stop sign, Flashing signal / blinker, Uncontrolled, Others | Flashing signal / blinker, Others, Police controlled, Stop sign, Traffic light, Uncontrolled |  |
| `accidents` | Accidents | 0 to 323504 |  |
| `killed` | Persons killed | 0 to 111385 |  |
| `grievously_injured` | Persons grievously injured | 0 to 133295 |  |
| `minor_injured` | Persons with minor injuries | 0 to 201481 |  |
| `injured` | All injured | 0 to 334776 |  |

### `india_states_by_road_condition_2014_2016.csv` (1,184 rows, 58 KB)

MoRTH 2014 and 2016. Accidents by road condition, per state. In 2014 each accident is counted once in each `classification` (so add up within one classification only); 2016 uses one list of road features.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or UT | 37 distinct, e.g. Andhra Pradesh |  |
| `year` | 2014 or 2016 | 2014 to 2016 |  |
| `classification` | 2014: Road type, Dry or wet, Surface, Curve, Slope. 2016: Road feature | Curve, Dry or wet, Road feature, Road type, Slope, Surface |  |
| `road_condition` | e.g. Kutcha (unpaved) road, Wet road, Rutted / potholes, Potholes, Speed breaker, Sharp curve | 29 distinct, e.g. Surfaced road |  |
| `accidents` | Accidents | 0 to 404654 | 2% |
| `killed` | Persons killed | 0 to 117856 |  |
| `injured` | Persons injured | 0 to 411393 | 2% |

### `india_states_by_hour_2001_2014.csv` (490 rows, 26 KB)

MoRTH. Accidents by time of day, one row per state per year.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or UT | 35 distinct, e.g. Andaman & Nicobar Islands |  |
| `year` | Year | 2001 to 2014 |  |
| `hrs_00_03` | Accidents 00:00-03:00 | 0 to 6020 |  |
| `hrs_03_06` | 03:00-06:00 | 0 to 6545 |  |
| `hrs_06_09` | 06:00-09:00 | 0 to 8241 |  |
| `hrs_09_12` | 09:00-12:00 | 0 to 14568 |  |
| `hrs_12_15` | 12:00-15:00 | 0 to 11089 |  |
| `hrs_15_18` | 15:00-18:00 | 0 to 13789 |  |
| `hrs_18_21` | 18:00-21:00 | 0 to 13927 |  |
| `hrs_21_24` | 21:00-24:00 | 0 to 10364 |  |
| `total` | All accidents that year | 0 to 75480 |  |

### `india_states_by_month_2001_2014.csv` (490 rows, 33 KB)

MoRTH. Accidents by month, one row per state per year.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or UT | 35 distinct, e.g. Andaman & Nicobar Islands |  |
| `year` | Year | 2001 to 2014 |  |
| `jan` | January | 0 to 9062 |  |
| `feb` | February | 0 to 8705 |  |
| `mar` | March | 0 to 9205 |  |
| `apr` | April | 0 to 9006 |  |
| `may` | May | 0 to 9330 |  |
| `jun` | June | 0 to 5915 |  |
| `jul` | July | 0 to 5719 |  |
| `aug` | August | 0 to 5936 |  |
| `sep` | September | 0 to 5777 |  |
| `oct` | October | 0 to 5516 |  |
| `nov` | November | 0 to 5367 |  |
| `dec` | December | 0 to 5562 |  |
| `total` | All accidents that year | 0 to 75480 |  |

### `india_deaths_by_mode_2001_2014.csv` (4,910 rows, 143 KB)

Road deaths by the vehicle or road user involved, one row per state, year and mode.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `state` | State or UT | 36 distinct, e.g. Andaman & Nicobar Islands |  |
| `year` | Year | 2001 to 2014 |  |
| `mode` | Bicycle, Bus, Car, Jeep, Pedestrian, Three Wheeler, Truck/Lorry, Two Wheeler, Other Motor Vehicles, Others | 10 distinct, e.g. Bicycle |  |
| `deaths` | Persons killed | 0 to 5710 |  |

### `india_cities_by_junction_2019.csv` (357 rows, 15 KB)

MoRTH 2019. 50 million-plus cities (including Chennai, Coimbatore, Madurai, Tiruchirappalli), accidents by type of junction.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `city` | City ('All 50 cities' = total) | 51 distinct, e.g. Agra |  |
| `junction_type` | Where it happened (Total = all) | Four arm Junction, Other / not at junction, Round about Junction, Staggered Junction, T-Junction, Total, Y-Junction |  |
| `accidents` | Accidents | 0 to 82781 |  |
| `killed` | Persons killed | 0 to 17798 |  |
| `grievously_injured` | Persons grievously injured | -54 to 31466 |  |
| `minor_injured` | Persons with minor injuries | 0 to 42654 |  |
| `total_injured` | All injured | 0 to 74120 |  |

### `india_states_cities_ncrb_2019.csv` (91 rows, 3 KB)

NCRB 2019. Road accident cases, injured and died for every state, UT and 53 big cities.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `level` | state, union territory, city or india | city, india, state, union territory |  |
| `name` | State, UT or city | 89 distinct, e.g. Andhra Pradesh |  |
| `year` | Year | 2019 to 2019 |  |
| `road_accidents` | Road accident cases | 1 to 437396 |  |
| `injured` | Persons injured | 1 to 439262 |  |
| `died` | Persons died | 0 to 154732 |  |

### `india_states_cities_deaths_by_place_2017_2019.csv` (1,911 rows, 96 KB)

NCRB. Road deaths by the place it happened (near a school, near homes, at a pedestrian crossing...), for states, UTs and 53 cities, 2017-2019.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `level` | state, union territory, city or india | city, india, state, union territory |  |
| `name` | State, UT or city | 89 distinct, e.g. Andhra Pradesh |  |
| `year` | Year | 2017 to 2019 |  |
| `place` | Near school / college, Near homes, Near religious place, Near recreation place / cinema, Near factory / industrial area, At pedestrian crossing, Other | 7 distinct, e.g. Near school / college |  |
| `died_male` | Men / boys died | 0 to 58790 |  |
| `died_female` | Women / girls died | 0 to 8792 |  |
| `died` | All died | 0 to 67401 |  |

### `india_by_cause_2017_2019.csv` (39 rows, 2 KB)

NCRB. All-India road accidents by cause, per year.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `year` | Year | 2017 to 2019 |  |
| `cause` | Over-speeding, Dangerous or careless driving / overtaking, Driving under influence, Driver fatigue, Vehicle mechanical defect, Animal crossing, Weather, Lack of road infrastructure, Vehicles parked on road shoulder, Not known, Other; Total = all | 15 distinct, e.g. Dangerous or careless driving / overtaking |  |
| `cases` | Accident cases | 1865 to 445730 |  |
| `injured` | Persons injured | 2099 to 456240 |  |
| `died` | Persons died | 812 to 154732 |  |
| `died_male` | Men / boys died | 686 to 132587 |  |
| `died_female` | Women / girls died | 126 to 22143 |  |

### `india_by_time_of_day_2017_2019.csv` (24 rows, 1 KB)

NCRB. All-India road accidents by 3-hour time slot (IST), per year.

| Column | Meaning | Values in this file | Missing |
|---|---|---|---|
| `year` | Year | 2017 to 2019 |  |
| `time_slot` | Time slot, e.g. 18:00-21:00 | 00:00-03:00, 03:00-06:00, 06:00-09:00, 09:00-12:00, 12:00-15:00, 15:00-18:00, 18:00-21:00, 21:00-24:00 |  |
| `accidents` | Accidents | 23685 to 83398 |  |

## Notes

- Like real data, it may have gaps, duplicate rows and outliers. Check before you trust a number.
- Two official series: NCRB files are `india_states_cities_ncrb_2019`, `india_states_cities_deaths_by_place_2017_2019`, `india_by_cause_2017_2019` and `india_by_time_of_day_2017_2019`; all the others are MoRTH. They count slightly differently, so the same year differs a little (2019: MoRTH 4,49,002 accidents, NCRB 4,37,396). Compare like with like.
- `india_states_accidents_2019_2023.csv` comes from the 2023 report, which revised 2019 and 2020; those two years differ from `india_states_2017_2020.csv` (from the earlier reports).
- Rows named 'All India', 'All 50 cities' or 'All 53 cities' are totals: leave them out when you add rows up.
- Blank means the source has no figure (for example 2017 accident counts, or Ladakh before it became a UT).
- Files are UTF-8 CSV with a header row. Open them in Python/pandas, R, Excel or Google Sheets (large files may be too big for Sheets).
