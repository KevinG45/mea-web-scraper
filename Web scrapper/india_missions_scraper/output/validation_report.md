# Validation Report — 15-Country Sample

**Run date:** 2026-04-22T18:11:19+00:00
**Elapsed time:** 333s (5.6 min)
**Countries scraped:** 14

## ⚠️ Countries Not Found in Discovery
- Afghanistan

## Status Summary

| Status | Count |
|--------|-------|
| ✅ Success | 0 |
| ⚠️ Partial | 14 |
| ❌ Failed | 0 |

## Field Population Rates

| Field | Populated | Missing | Rate |
|-------|-----------|---------|------|
| mission_name | 14 | 0 | ✅ 100% |
| address_line1 | 14 | 0 | ✅ 100% |
| address_line2 | 13 | 1 | ⚠️ 93% |
| working_hours | 14 | 0 | ✅ 100% |
| mission_building_image_url | 14 | 0 | ✅ 100% |
| mission_building_image_path | 14 | 0 | ✅ 100% |
| phone_numbers | 14 | 0 | ✅ 100% |
| emergency_phone | 0 | 14 | ❌ 0% |
| fax | 13 | 1 | ⚠️ 93% |
| emails_raw | 12 | 2 | ⚠️ 86% |
| emails_decoded | 12 | 2 | ⚠️ 86% |
| ambassador_title | 14 | 0 | ✅ 100% |
| ambassador_name_mea | 13 | 1 | ⚠️ 93% |
| head_of_chancery | 0 | 14 | ❌ 0% |
| external_website_url | 14 | 0 | ✅ 100% |
| ambassador_name_external | 4 | 10 | ❌ 29% |
| ambassador_photo_url | 3 | 11 | ❌ 21% |
| ambassador_photo_path | 3 | 11 | ❌ 21% |

## Phase-Level Summary

| Phase | Avg Population Rate |
|-------|---------------------|
| Phase 2 — Required fields | 99% |
| Phase 2 — Optional fields | 73% |
| Phase 3 — External site   | 24% |

## Per-Country Detail

### ⚠️ Australia

- **Status:** partial
- **Mission:** High Commission of India
- **Type:** High Commission
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?14/Australia

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `head_of_chancery`
- ❌ `ambassador_name_external`
- ❌ `ambassador_photo_url`
- ❌ `ambassador_photo_path`

**Errors:**
- Missing head of chancery.
- Missing ambassador name on external site.
- Missing ambassador photo URL.
- Ambassador photo download skipped due to missing slug or URL.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | High Commission of India |
| `address_line1` | 3 Moonah Place, |
| `address_line2` | Yarralumla,, Australian Capital Territory - 2600 |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_4909afb3-778d-4481-b526-2efdfaa8c813.jpg |
| `mission_building_image_path` | images/missions/australia.jpg |
| `phone_numbers` | +61-2-62733999 |
| `emergency_phone` | — |
| `fax` | +61-2-62731308(Office), +61-2-62733328(HC), +61-2-6273 4917(DHC) +61-2-6273 7943(DA) |
| `emails_raw` | hc[dot]canberra[at]mea[dot]gov[dot]in(High Commissioner),  dhc[dot]canberra[at]mea[dot]gov[dot]in(Deputy High Commission |
| `emails_decoded` | hc.canberra@mea.gov.in \| dhc.canberra@mea.gov.in \| cons.canberra@mea.gov.in \| hoc.canberra@mea.gov.in \| pic.canberra@mea |
| `ambassador_title` | High Commissioner |
| `ambassador_name_mea` | Mr. Gopal Baglay |
| `head_of_chancery` | — |
| `external_website_url` | https://hcicanberra.gov.in |
| `ambassador_name_external` | — |
| `ambassador_photo_url` | — |
| `ambassador_photo_path` | — |

</details>

### ⚠️ Brazil

- **Status:** partial
- **Mission:** Embassy of India,Brasilia
- **Type:** Embassy
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?30/Brazil

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `ambassador_name_mea`
- ❌ `head_of_chancery`
- ❌ `ambassador_name_external`
- ❌ `ambassador_photo_url`
- ❌ `ambassador_photo_path`

**Errors:**
- Missing ambassador title or name on MEA page.
- Missing head of chancery.
- Missing ambassador name on external site.
- Missing ambassador photo URL.
- Ambassador photo download skipped due to missing slug or URL.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | Embassy of India,Brasilia |
| `address_line1` | SES 805,LOTE 24, ASA SUL |
| `address_line2` | Brasília - DF, 70452-901 |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_58997c8f-6f82-407a-bd87-c51a15ae65f2.jpg |
| `mission_building_image_path` | images/missions/brazil.jpg |
| `phone_numbers` | 0055-61-3248-4006 |
| `emergency_phone` | — |
| `fax` | 0055-61-3248-7849 |
| `emails_raw` | amb[dot]brasilia[at]mea[dot]gov[dot]in,  dcm[dot]brasilia[at]mea[dot]gov[dot]in,  hoc[dot]brasilia[at]mea[dot]gov[dot]in |
| `emails_decoded` | amb.brasilia@mea.gov.in \| dcm.brasilia@mea.gov.in \| hoc.brasilia@mea.gov.in |
| `ambassador_title` | Consul General |
| `ambassador_name_mea` | — |
| `head_of_chancery` | — |
| `external_website_url` | https://eoibrasilia.gov.in/ |
| `ambassador_name_external` | — |
| `ambassador_photo_url` | — |
| `ambassador_photo_path` | — |

</details>

### ⚠️ Canada

- **Status:** partial
- **Mission:** High Commission of India,Ottawa
- **Type:** High Commission
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?37/Canada

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `head_of_chancery`
- ❌ `ambassador_name_external`

**Errors:**
- Missing head of chancery.
- Missing ambassador name on external site.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | High Commission of India,Ottawa |
| `address_line1` | 10, Springfield Road, Ottawa |
| `address_line2` | Ontario K1M 1C9, Canada |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_81bfa691-471d-49d8-9984-1b3f1e65336e.jpg |
| `mission_building_image_path` | images/missions/canada.jpg |
| `phone_numbers` | 00-1-613-7443751 to 53 |
| `emergency_phone` | — |
| `fax` | 00-1-613-7440913/ 7443033 |
| `emails_raw` | hc[dot]ottawa[at]mea[dot]gov[dot]in (HC),  dhc[dot]ottawa[at]mea[dot]gov[dot]in (DHC),  com[dot]ottawa[at]mea[dot]gov[do |
| `emails_decoded` | hc.ottawa@mea.gov.in \| dhc.ottawa@mea.gov.in \| com.ottawa@mea.gov.in \| cca.ottawa@mea.gov.in \| cons1.ottawa@mea.gov.in \| |
| `ambassador_title` | Acting High Commissioner |
| `ambassador_name_mea` | Mr Chinmoy Naik |
| `head_of_chancery` | — |
| `external_website_url` | https://www.hciottawa.gov.in |
| `ambassador_name_external` | — |
| `ambassador_photo_url` | https://hciottawa.gov.in/images/right_index/ottawa_high-commissioner_home_160925.png |
| `ambassador_photo_path` | images/ambassadors/canada.jpg |

</details>

### ⚠️ China

- **Status:** partial
- **Mission:** Embassy of India,Beijing
- **Type:** Embassy
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?47/China

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `head_of_chancery`
- ❌ `ambassador_name_external`

**Errors:**
- Missing head of chancery.
- Missing ambassador name on external site.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | Embassy of India,Beijing |
| `address_line1` | 5, Liang Ma Qiao Bei Jie |
| `address_line2` | Chaoyang District, Beijing,, People's Republic of China |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_e4bd44f4-95de-4305-878d-adc94e7a0e34.jpg |
| `mission_building_image_path` | images/missions/china.jpg |
| `phone_numbers` | 00-86-10-85312500 / 2501 / 2502 / 2503 |
| `emergency_phone` | — |
| `fax` | 00-86-10-85312515 |
| `emails_raw` | hoc[dot]beijing[at]mea[dot]gov[dot]in (HOC) |
| `emails_decoded` | hoc.beijing@mea.gov.in |
| `ambassador_title` | Ambassador |
| `ambassador_name_mea` | Shri Pradeep Kumar Rawat |
| `head_of_chancery` | — |
| `external_website_url` | https://www.eoibeijing.gov.in |
| `ambassador_name_external` | — |
| `ambassador_photo_url` | https://www.eoibeijing.gov.in/public_files/assets/images/common_images/amb-01042026.png |
| `ambassador_photo_path` | images/ambassadors/china.jpg |

</details>

### ⚠️ Egypt

- **Status:** partial
- **Mission:** Embassy of India,Cairo
- **Type:** Embassy
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?64/Egypt

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `head_of_chancery`
- ❌ `ambassador_photo_url`
- ❌ `ambassador_photo_path`

**Errors:**
- Missing head of chancery.
- Missing ambassador photo URL.
- Ambassador photo download skipped due to missing slug or URL.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | Embassy of India,Cairo |
| `address_line1` | 5 Aziz Abaza Street, Zamalek, PO Box No. 718, Cairo, Egypt |
| `address_line2` | Consular Section: 2nd Floor, Abu El Feda Building, No. 3, Abu El Feda Street, Zamalek, Cairo |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_2296796c-a5bb-4d75-b28f-225b13dc7538.jpeg |
| `mission_building_image_path` | images/missions/egypt.jpg |
| `phone_numbers` | 00-202-27360052, 27363051, 27356053 |
| `emergency_phone` | — |
| `fax` | 00-202-27364038, 27382965, 23936702(Info) |
| `emails_raw` | amb[dot]cairo[at]mea[dot]gov[dot]in,  dcm[dot]cairo[at]mea[dot]gov[dot]in,  hoc[dot]cairo[at]mea[dot]gov[dot]in |
| `emails_decoded` | amb.cairo@mea.gov.in \| dcm.cairo@mea.gov.in \| hoc.cairo@mea.gov.in |
| `ambassador_title` | Ambassador |
| `ambassador_name_mea` | H.E. Mr. Suresh K Reddy |
| `head_of_chancery` | — |
| `external_website_url` | https://www.eoicairo.gov.in |
| `ambassador_name_external` | H.E. Mr. Suresh K. Reddy |
| `ambassador_photo_url` | — |
| `ambassador_photo_path` | — |

</details>

### ⚠️ France

- **Status:** partial
- **Mission:** Embassy of India,Paris
- **Type:** Embassy
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?74/France

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `head_of_chancery`
- ❌ `ambassador_name_external`
- ❌ `ambassador_photo_url`
- ❌ `ambassador_photo_path`

**Errors:**
- Missing head of chancery.
- Missing ambassador name on external site.
- Missing ambassador photo URL.
- Ambassador photo download skipped due to missing slug or URL.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | Embassy of India,Paris |
| `address_line1` | 13-15, Rue Alfred Dehodencq |
| `address_line2` | 75016, Paris, France |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_8a6f82d9-f231-4cc8-a70c-9c7714d9a56f.jpg |
| `mission_building_image_path` | images/missions/france.jpg |
| `phone_numbers` | 00 33 1 40 50 70 70 |
| `emergency_phone` | — |
| `fax` | 00 33 1 40 50 09 96 |
| `emails_raw` | dcm[dot]paris[at]mea[dot]gov[dot]in, hoc[dot]paris[at]mea[dot]gov[dot]in |
| `emails_decoded` | dcm.paris@mea.gov.in \| hoc.paris@mea.gov.in |
| `ambassador_title` | Ambassador |
| `ambassador_name_mea` | H E. Mr. Sanjeev Singla |
| `head_of_chancery` | — |
| `external_website_url` | https://www.eoiparis.gov.in |
| `ambassador_name_external` | — |
| `ambassador_photo_url` | — |
| `ambassador_photo_path` | — |

</details>

### ⚠️ Germany

- **Status:** partial
- **Mission:** Embassy of India,Berlin
- **Type:** Embassy
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?56/Germany

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `head_of_chancery`
- ❌ `ambassador_name_external`
- ❌ `ambassador_photo_url`
- ❌ `ambassador_photo_path`

**Errors:**
- Missing head of chancery.
- Missing ambassador name on external site.
- Missing ambassador photo URL.
- Ambassador photo download skipped due to missing slug or URL.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | Embassy of India,Berlin |
| `address_line1` | Tiergartenstrasse 17 |
| `address_line2` | 10785 Berlin, Germany |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_d1e120bf-4644-4940-a11b-542b772ab4a6.jpg |
| `mission_building_image_path` | images/missions/germany.jpg |
| `phone_numbers` | + 49 30 2579 50 (PABX) +49 30 2579 5101 (after office hours in case of emergency) |
| `emergency_phone` | — |
| `fax` | +49 30 2655 7000 |
| `emails_raw` | amboffice[dot]berlin[at]mea[dot]gov[dot]in,  dcmoffice[dot]berlin[at]mea[dot]gov[dot]in,  def[dot]berlin[at]mea[dot]gov[ |
| `emails_decoded` | amboffice.berlin@mea.gov.in \| dcmoffice.berlin@mea.gov.in \| def.berlin@mea.gov.in \| itou.berlin@mea.gov.in \| pol.berlin@ |
| `ambassador_title` | Ambassador |
| `ambassador_name_mea` | H.E.  Harish Parvathaneni |
| `head_of_chancery` | — |
| `external_website_url` | https://www.indianembassyberlin.gov.in |
| `ambassador_name_external` | — |
| `ambassador_photo_url` | — |
| `ambassador_photo_path` | — |

</details>

### ⚠️ Japan

- **Status:** partial
- **Mission:** Embassy of India,Japan
- **Type:** Embassy
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?110/Japan

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `emails_raw`
- ❌ `emails_decoded`
- ❌ `head_of_chancery`

**Errors:**
- Missing raw email text.
- Missing decoded emails.
- Missing head of chancery.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | Embassy of India,Japan |
| `address_line1` | 2-2-11 Kudan-Minami, Chiyoda-ku, Tokyo 102-0074 |
| `address_line2` | Access: Kudanshita Station (Hanzomon, Shinjuku and Tozai Subway Lines) Exit 2 |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryImage/Temp_ea210821-9ebf-46f3-9ca7-bc7f11042eb9.jpg |
| `mission_building_image_path` | images/missions/japan.jpg |
| `phone_numbers` | 81 3 3262-2391 to 97 |
| `emergency_phone` | — |
| `fax` | 81 3 3234-4866 |
| `emails_raw` | — |
| `emails_decoded` | — |
| `ambassador_title` | Ambassador |
| `ambassador_name_mea` | Ms. Nagma Mohamed Mallick |
| `head_of_chancery` | — |
| `external_website_url` | https://www.indembassy-tokyo.gov.in |
| `ambassador_name_external` | Ms. Nagma Mohamed MallickAmbassador designate of                         India to JapanProfile |
| `ambassador_photo_url` | https://www.indembassy-tokyo.gov.in/public_files/assets/images/common_images/Ambassador_img_05Dec2025.jpeg |
| `ambassador_photo_path` | images/ambassadors/japan.jpg |

</details>

### ⚠️ Kenya

- **Status:** partial
- **Mission:** High Commission of India,Nairobi
- **Type:** High Commission
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?111/Kenya

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `head_of_chancery`
- ❌ `ambassador_name_external`
- ❌ `ambassador_photo_url`
- ❌ `ambassador_photo_path`

**Errors:**
- Missing head of chancery.
- Missing ambassador name on external site.
- Missing ambassador photo URL.
- Ambassador photo download skipped due to missing slug or URL.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | High Commission of India,Nairobi |
| `address_line1` | 3, Harambee Avenue |
| `address_line2` | Jeevan Bharati Building, PO Box No.30074-00100, NAIROBI, KENYA |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_3d305e88-f7f5-4b74-aeb4-338d28852b89.jpg |
| `mission_building_image_path` | images/missions/kenya.jpg |
| `phone_numbers` | +254 2222 566/7, 2225 104, 2224 500 |
| `emergency_phone` | — |
| `fax` | + 254 20 316 242, 224 8320 |
| `emails_raw` | hc[dot]nairobi[at]mea[dot]gov[dot]in(High Commissioner),  dhc[dot]nairobi[at]mea[dot]gov[dot]in (Deputy High Commissione |
| `emails_decoded` | hc.nairobi@mea.gov.in \| dhc.nairobi@mea.gov.in \| hoc.nairobi@mea.gov.in \| couns.nairobi@mea.gov.in \| cons.nairobi@mea.go |
| `ambassador_title` | High Commissioner |
| `ambassador_name_mea` | Dr. Virander Paul |
| `head_of_chancery` | — |
| `external_website_url` | https://www.hcinairobi.gov.in |
| `ambassador_name_external` | — |
| `ambassador_photo_url` | — |
| `ambassador_photo_path` | — |

</details>

### ⚠️ Nigeria

- **Status:** partial
- **Mission:** High Commission of India,Abuja
- **Type:** High Commission
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?158/Nigeria

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `head_of_chancery`
- ❌ `ambassador_name_external`
- ❌ `ambassador_photo_url`
- ❌ `ambassador_photo_path`

**Errors:**
- Missing head of chancery.
- Timeout during Phase 3 external site navigation.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | High Commission of India,Abuja |
| `address_line1` | Plot 364, Cadastral Zone |
| `address_line2` | Off Constitution Avenue, Central Business District, Abuja, Nigeria |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_158d23ba-5ef8-4e82-a8ca-5fcc01749d42.jpg |
| `mission_building_image_path` | images/missions/nigeria.jpg |
| `phone_numbers` | 00-234-7080622800-04 |
| `emergency_phone` | — |
| `fax` | 00-234-7080622805 |
| `emails_raw` | couns[dot]abuja[at]mea[dot]gov[dot]in,  cons1[dot]abuja[at]mea[dot]gov[dot]in,  hoc[dot]abuja[at]mea[dot]gov[dot]in,  in |
| `emails_decoded` | couns.abuja@mea.gov.in \| cons1.abuja@mea.gov.in \| hoc.abuja@mea.gov.in \| info.abuja@mea.gov.in \| comm.abuja@mea.gov.in |
| `ambassador_title` | High Commissioner |
| `ambassador_name_mea` | Shri G. Balasubramanian |
| `head_of_chancery` | — |
| `external_website_url` | https://hciabuja.gov.in/index.php |
| `ambassador_name_external` | — |
| `ambassador_photo_url` | — |
| `ambassador_photo_path` | — |

</details>

### ⚠️ Russia

- **Status:** partial
- **Mission:** Embassy of India,Moscow
- **Type:** Embassy
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?184/Russia

**Missing fields:**
- ❌ `address_line2`
- ❌ `emergency_phone`
- ❌ `head_of_chancery`
- ❌ `ambassador_name_external`
- ❌ `ambassador_photo_url`
- ❌ `ambassador_photo_path`

**Errors:**
- Missing address line 2.
- Missing head of chancery.
- Missing ambassador name on external site.
- Missing ambassador photo URL.
- Ambassador photo download skipped due to missing slug or URL.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | Embassy of India,Moscow |
| `address_line1` | 6-8, Ulitsa Vorontsovo Polye, Moscow, Russia |
| `address_line2` | — |
| `working_hours` | +7-495-9163632, 9172285 Working Hours: Mon- Friday : 0900 hrs to 1530 hrs |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_53f29c1e-6c3d-49ac-b308-8ebbc5599c29.jpg |
| `mission_building_image_path` | images/missions/russia.jpg |
| `phone_numbers` | +7-495-7837535 (10 lines), Emergency Ph:+7 495 917 4835, +7 495 981 0093 |
| `emergency_phone` | — |
| `fax` | +7-495-9163632, 9172285 Working Hours: Mon- Friday : 0900 hrs to 1530 hrs |
| `emails_raw` | +amb[dot]moscow[at]mea[dot]gov[dot]in (Ambassador),  dcm[dot]moscow[at]mea[dot]gov[dot]in (DCM),  hoc[dot]moscow[at]mea[ |
| `emails_decoded` | +amb.moscow@mea.gov.in \| dcm.moscow@mea.gov.in \| hoc.moscow@mea.gov.in \| admin.moscow@mea.gov.in \| pol1.moscow@mea.gov.i |
| `ambassador_title` | Ambassador |
| `ambassador_name_mea` | Vinay Kumar |
| `head_of_chancery` | — |
| `external_website_url` | https://www.indianembassy-moscow.gov.in |
| `ambassador_name_external` | — |
| `ambassador_photo_url` | — |
| `ambassador_photo_path` | — |

</details>

### ⚠️ Saudi Arabia

- **Status:** partial
- **Mission:** Indian Mission
- **Type:** Mission
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?186/Saudi_Arabia

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `head_of_chancery`
- ❌ `ambassador_photo_url`
- ❌ `ambassador_photo_path`

**Errors:**
- Missing head of chancery.
- Missing ambassador photo URL.
- Ambassador photo download skipped due to missing slug or URL.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | Indian Mission |
| `address_line1` | B-1, Diplomatic Quarter, |
| `address_line2` | P.B.No.94387, Riyadh-11693,, Saudi Arabia. |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_af0290a4-5479-41af-842d-83139d99de12.jpg |
| `mission_building_image_path` | images/missions/saudi_arabia.jpg |
| `phone_numbers` | 00-966-11-4884144, 4884691, 4884692, 4834254, 4884697, 4881982 (24 hour Help Line) |
| `emergency_phone` | — |
| `fax` | 00-966-11-4884750 (Chancery), 4804764 (Commercial) |
| `emails_raw` | amb[dot]riyadh[at]mea[dot]gov[dot]in,  dcm[dot]riyadh[at]mea[dot]gov[dot]in,  pol[dot]riyadh[at]mea[dot]gov[dot]in,  con |
| `emails_decoded` | amb.riyadh@mea.gov.in \| dcm.riyadh@mea.gov.in \| pol.riyadh@mea.gov.in \| cons.riyadh@mea.gov.in \| hoc.riyadh@mea.gov.in \| |
| `ambassador_title` | Ambassador |
| `ambassador_name_mea` | Dr. Suhel Ajaz Khan |
| `head_of_chancery` | — |
| `external_website_url` | https://www.eoiriyadh.gov.in/ |
| `ambassador_name_external` | Dr. Suhel Ajaz Khan |
| `ambassador_photo_url` | — |
| `ambassador_photo_path` | — |

</details>

### ⚠️ South Africa

- **Status:** partial
- **Mission:** High Commission of India,Pretoria
- **Type:** High Commission
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?240/South_Africa

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `emails_raw`
- ❌ `emails_decoded`
- ❌ `head_of_chancery`
- ❌ `ambassador_photo_url`
- ❌ `ambassador_photo_path`

**Errors:**
- Missing raw email text.
- Missing decoded emails.
- Missing head of chancery.
- Missing ambassador photo URL.
- Ambassador photo download skipped due to missing slug or URL.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | High Commission of India,Pretoria |
| `address_line1` | 852 Frances Baard Street, |
| `address_line2` | Arcadia 0083,, Pretoria (South Africa) |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_9f96a178-96e3-4bcd-a462-47b4ff2bd887.jpg |
| `mission_building_image_path` | images/missions/south_africa.jpg |
| `phone_numbers` | 0027-123425392-95 |
| `emergency_phone` | — |
| `fax` | 0027-123425310 |
| `emails_raw` | — |
| `emails_decoded` | — |
| `ambassador_title` | High Commissioner |
| `ambassador_name_mea` | Shri Prabhat Kumar |
| `head_of_chancery` | — |
| `external_website_url` | https://www.hcipretoria.gov.in |
| `ambassador_name_external` | Mr. Prabhat Kumar |
| `ambassador_photo_url` | — |
| `ambassador_photo_path` | — |

</details>

### ⚠️ United Kingdom

- **Status:** partial
- **Mission:** High Commission of India,London
- **Type:** High Commission
- **MEA URL:** https://www.mea.gov.in/indian-mission.htm?76/United_Kingdom

**Missing fields:**
- ❌ `emergency_phone`
- ❌ `fax`
- ❌ `head_of_chancery`
- ❌ `ambassador_name_external`
- ❌ `ambassador_photo_url`
- ❌ `ambassador_photo_path`

**Errors:**
- Missing head of chancery.
- Missing ambassador name on external site.
- Missing ambassador photo URL.
- Ambassador photo download skipped due to missing slug or URL.

<details><summary>Data preview</summary>

| Field | Value |
|-------|-------|
| `mission_name` | High Commission of India,London |
| `address_line1` | India House, Aldwych, |
| `address_line2` | London WC2B 4NA,, United Kingdom. |
| `working_hours` | Working hours at Headquarters |
| `mission_building_image_url` | https://www.mea.gov.in/Portal/CountryBannerImage/Temp_4772b779-aa50-4e86-814d-b1f27a7f8b8e.jpg |
| `mission_building_image_path` | images/missions/united_kingdom.jpg |
| `phone_numbers` | 00-44-20-7632-3035, 00-44-20-7836-9147 |
| `emergency_phone` | — |
| `fax` | — |
| `emails_raw` | hoc[dot]london[at]mea[dot]gov[dot]in (General & HOC),  hcoffice[dot]london[at]mea[dot]gov[dot]in (High Commissioner),  d |
| `emails_decoded` | hoc.london@mea.gov.in \| hcoffice.london@mea.gov.in \| dhcoffice.london@mea.gov.in |
| `ambassador_title` | High Commissioner |
| `ambassador_name_mea` | Vikram Doraiswami |
| `head_of_chancery` | — |
| `external_website_url` | https://www.hcilondon.gov.in |
| `ambassador_name_external` | — |
| `ambassador_photo_url` | — |
| `ambassador_photo_path` | — |

</details>

## Recommendations

**Fields below 80% population (need attention before production):**
- `emergency_phone` — 0%
- `head_of_chancery` — 0%
- `ambassador_photo_url` — 21%
- `ambassador_photo_path` — 21%
- `ambassador_name_external` — 29%
