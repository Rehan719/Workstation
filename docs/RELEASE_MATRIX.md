# The release matrix: what each regulatory row touches

Rendered by `scripts/touch_census.py` from `docs/HOLDS_REGISTER.json` (each hold's census facts) and `docs/REGULATORY_APPLICABILITY.json`; not edited by hand. Information for the Owner, not advice: a touch says a professional's answer is asked for that hold, never that an obligation applies or does not. G123: each regulatory item of `docs/BEFORE_PUBLIC_RELEASE.json` whose row does not touch every hold names the row's holds and the holds they gate; an every-hold row's item names none and gates every hold, and the gate (`agentic_core/holds.py`) reads the row again before it trusts an item's hold ids.

## By row

| Row | Jurisdiction | Status | Every hold | Holds | Also |
| --- | --- | --- | --- | --- | --- |
| uk-osa-user-to-user | UK | unresolved | no | H04, H05, H06, H11, H12, H14, H15, H17, H21, H22, H28, H32, H35, H38, H44, H45, H48, H50, H55, H58, H59, H60, H63, H64, H65, H67 | - |
| uk-childrens-code | UK | unresolved | yes | H01, H02, H03, H17, H21, H24, H58, H63 | - |
| uk-dp-fee | UK | unresolved | yes | - | - |
| uk-dp-dpia | UK | unresolved | no | H01, H02, H03, H04, H05, H06, H07, H08, H09, H11, H12, H13, H14, H15, H16, H17, H18, H19, H20, H21, H22, H23, H24, H27, H28, H29, H30, H32, H34, H35, H37, H42, H43, H51, H52, H53, H54, H55, H58, H61, H62, H63, H64, H65 | - |
| uk-dp-complaints | UK | unresolved | yes | - | - |
| uk-care-intended-purpose | UK | unresolved | no | H07 | Care's tools and any clinical score |
| uk-law-reserved | England and Wales | unresolved | no | H54 | the Law pages |
| uk-money-simulated-wst | UK | unresolved | no | H18, H26, H31, H36, H38 | - |
| uk-money-subscription | UK | unresolved | no | H25, H31, H36 | - |
| uk-money-marketplace | UK | unresolved | no | H25, H38 | - |
| uk-money-custody | UK | unresolved | no | H18, H25 | - |
| uk-money-investment | UK | unresolved | no | H20, H25 | the economy's capital fund (virtual) |
| uk-money-tokenisation | UK | unresolved | no | H25 | - |
| uk-money-swf | UK | unresolved | no | H25 | - |
| uk-incorporation-trigger-1 | UK | unresolved | no | H25, H31, H36, H38 | - |
| eu-ai-act | EU | unresolved | yes | - | - |
| eu-cyber-resilience | EU | unresolved | yes | - | - |
| uk-consumer-terms | UK | unresolved | yes | - | - |
| uk-device-storage-and-marketing | UK | unresolved | yes | - | - |
| uk-dp-transfers-abroad | UK | unresolved | yes | - | - |
| uk-equality-accessibility | UK | unresolved | yes | - | - |
| eu-dp-and-online-platforms | EU | unresolved | yes | - | - |
| uk-platform-seller-reporting | UK | unresolved | no | H25, H38 | - |
| uk-gifts-and-fundraising | UK | unresolved | no | H18, H25 | - |

## By hold

| Hold | Shares between people | Data classes | Activities | Rows (beside every-hold rows) |
| --- | --- | --- | --- | --- |
| H01 | no | religious, children | - | uk-dp-dpia |
| H02 | no | religious, children | - | uk-dp-dpia |
| H03 | no | religious, children | - | uk-dp-dpia |
| H04 | yes | religious, recording, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H05 | yes | religious, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H06 | yes | religious, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H07 | no | health, identity_contact | care | uk-dp-dpia, uk-care-intended-purpose |
| H08 | no | religious, recording, identity_contact | - | uk-dp-dpia |
| H09 | no | religious | - | uk-dp-dpia |
| H10 | no | identity_contact | - | - |
| H11 | yes | religious, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H12 | yes | religious, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H13 | no | religious, posted_words | - | uk-dp-dpia |
| H14 | yes | religious, posted_words, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H15 | yes | religious, recording, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H16 | no | religious, identity_contact | - | uk-dp-dpia |
| H17 | yes | religious, children, identity_contact, family | - | uk-osa-user-to-user, uk-dp-dpia |
| H18 | no | religious, money | money:virtual-wst, money:held-for-another | uk-dp-dpia, uk-money-simulated-wst, uk-money-custody, uk-gifts-and-fundraising |
| H19 | no | religious | - | uk-dp-dpia |
| H20 | no | religious, money | money:investment | uk-dp-dpia, uk-money-investment |
| H21 | yes | religious, children, recording, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H22 | yes | religious, posted_words, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H23 | no | religious, posted_words | - | uk-dp-dpia |
| H24 | no | children, identity_contact, family, criminal_matters | - | uk-dp-dpia |
| H25 | no | money, identity_contact | money:real | uk-money-subscription, uk-money-marketplace, uk-money-custody, uk-money-investment, uk-money-tokenisation, uk-money-swf, uk-incorporation-trigger-1, uk-platform-seller-reporting, uk-gifts-and-fundraising |
| H26 | no | money, identity_contact | money:virtual-wst | uk-money-simulated-wst |
| H27 | no | religious, recording | - | uk-dp-dpia |
| H28 | yes | religious, recording, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H29 | no | religious, identity_contact | - | uk-dp-dpia |
| H30 | no | religious | - | uk-dp-dpia |
| H31 | no | money, identity_contact | money:virtual-wst, money:charging | uk-money-simulated-wst, uk-money-subscription, uk-incorporation-trigger-1 |
| H32 | yes | religious, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H33 | no | - | - | - |
| H34 | no | religious | - | uk-dp-dpia |
| H35 | yes | religious, posted_words, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H36 | no | money | money:virtual-wst, money:charging | uk-money-simulated-wst, uk-money-subscription, uk-incorporation-trigger-1 |
| H37 | no | religious, identity_contact | - | uk-dp-dpia |
| H38 | yes | money, identity_contact | money:virtual-wst, money:sale | uk-osa-user-to-user, uk-money-simulated-wst, uk-money-marketplace, uk-incorporation-trigger-1, uk-platform-seller-reporting |
| H39 | no | - | - | - |
| H40 | no | - | - | - |
| H41 | no | - | - | - |
| H42 | no | religious | - | uk-dp-dpia |
| H43 | no | religious, recording | - | uk-dp-dpia |
| H44 | yes | posted_words, identity_contact | - | uk-osa-user-to-user |
| H45 | yes | - | - | uk-osa-user-to-user |
| H46 | no | - | - | - |
| H47 | no | - | - | - |
| H48 | yes | - | - | uk-osa-user-to-user |
| H49 | no | - | - | - |
| H50 | yes | - | - | uk-osa-user-to-user |
| H51 | no | religious, posted_words | - | uk-dp-dpia |
| H52 | no | religious, location | - | uk-dp-dpia |
| H53 | no | religious | - | uk-dp-dpia |
| H54 | no | religious | law | uk-dp-dpia, uk-law-reserved |
| H55 | yes | religious, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H56 | no | - | - | - |
| H57 | no | - | - | - |
| H58 | yes | religious, posted_words, children, identity_contact, criminal_matters | - | uk-osa-user-to-user, uk-dp-dpia |
| H59 | yes | posted_words, identity_contact, criminal_matters | - | uk-osa-user-to-user |
| H60 | yes | identity_contact | - | uk-osa-user-to-user |
| H61 | no | religious | - | uk-dp-dpia |
| H62 | no | religious, identity_contact | - | uk-dp-dpia |
| H63 | yes | children, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H64 | yes | religious, posted_words, identity_contact, family | - | uk-osa-user-to-user, uk-dp-dpia |
| H65 | yes | religious, location, identity_contact | - | uk-osa-user-to-user, uk-dp-dpia |
| H66 | no | identity_contact | - | - |
| H67 | yes | posted_words, identity_contact | - | uk-osa-user-to-user |
| H68 | no | - | - | - |
| H69 | no | identity_contact | - | - |

## Findings

- none
