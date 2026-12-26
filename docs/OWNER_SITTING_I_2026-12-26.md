# Owner sitting I, 26 December 2026: act 4, the readings

Read by the Owner's laptop session in a browser on 26 December 2026. Read only: no account made, nothing paid, nothing
sent. Page copies used for reading are not committed. Nothing here says whether a law applies to this product: that is
for a professional. docs/SOURCES.json, docs/FOLLOWUPS.json and the plan files are not touched; the coordinator enters
these results.

| Reading | Row | State |
| --- | --- | --- |
| a. SI Brochure, IAU 2012 B2, IAU 2015 B3 | FU-2737 | done: all ten values match; one description is out of date |
| b. nidirect urgent pages | FU-3016 | done: the four pages' steps copied word for word |
| c. Legal Services Board page and two reports | FU-2106 | done: the page and both reports read whole |
| d. Understanding by Design | FU-2061 | done |
| e. Companies Act 2006, forming a company | FU-3440 | done |

## a. The values of docs/instruments/cus/scales.json (FU-2737)

### The sources

1. **SI Brochure, 9th edition (2019), English text, version 4.01, June 2026.** BIPM.
   - Page: <https://www.bipm.org/en/si-brochure-9>. Text read: <https://www.bipm.org/documents/d/guest/si-brochure-9-en-pdf>.
     DOI given by the page: 10.59161/AUEZ1291.
   - Licence, as its copyright statement gives it: Creative Commons Attribution 4.0 International. It asks for credit to
     the authors and source, a link to the licence, and a note of any change.
   - Read: the copyright statement; the defining constants (section 2.2 and its table); the definitions of the second and
     the metre; Table 8 and its notes; the page's list of versions.
   - NOT read: the rest of the brochure (the other base units, prefixes and writing rules, and Appendix 1 beyond a search
     for these values), Appendices 2 and 3, and the French text.
2. **IAU 2012 Resolution B2, on the re-definition of the astronomical unit of length.** XXVIII General Assembly.
   - The IAU's list of resolutions: <https://www.iau.org/Iau/Iau/Publications/List-of-Resolutions.aspx>. Its 2012 entry
     links to the IAU's file on Google Drive:
     <https://drive.google.com/file/d/1FBKjaswlP-rTs6z6V4WygXsbdHKVHYcP/view> (IAU2012_English.pdf, 6 pages).
   - The older address, iauarchive.eso.org/static/resolutions/IAU2012_English.pdf, answered "502 Bad Gateway" that day.
   - Read: Resolution B2 whole, with its references and notes (pages 3 and 4), and B1 (pages 1 and 2). NOT read: B3 and B4.
   - Licence: the file itself carries no licence words. See "The IAU's licence" below.
3. **IAU 2015 Resolution B3, on recommended nominal conversion constants for selected solar and planetary properties.**
   XXIX General Assembly.
   - <https://www.iau.org/common/Uploaded%20files/IAUGA2015-Resolution-B3-recommended-nominal-conversion.pdf> (6 pages).
   - Read whole, with its explanation, references and notes. NOT read: the papers it cites.
   - Licence: the file itself carries no licence words. See below.

**The IAU's licence.** <https://www.iau.org/Iau/Iau/Copyright.aspx> puts the images, videos and web texts on iau.org under
Creative Commons Attribution 4.0 International: the credit shown in full and unaltered, an active link online, no
suggestion that the IAU endorses a commercial product, and the logo excluded. The page does not name the resolutions. The
2015 file is served from iau.org; the 2012 file is linked from iau.org but served from Google Drive. Whether "web texts"
covers either file is not stated. The values are facts; only quoting the resolutions' words would rest on this.

### Each value

| id in scales.json | value held | what the source gives | result |
| --- | --- | --- | --- |
| si-speed-of-light | 299792458 m/s | SI Brochure, defining constants: 299 792 458 m/s | matching |
| si-caesium-frequency | 9192631770 Hz | SI Brochure, defining constants: 9 192 631 770 Hz | matching |
| caesium-wavelength | computed: c divided by the frequency, 0.0326122557 m | not printed; both inputs match, and the brochure's metre (30.663 319 of these wavelengths) agrees | matching (derived) |
| earth-equatorial-radius | 6378100 m | IAU 2015 B3, nominal terrestrial equatorial radius: 6.3781 x 10^6 m | matching |
| jupiter-equatorial-radius | 71492000 m | IAU 2015 B3, nominal jovian equatorial radius: 7.1492 x 10^7 m | matching |
| solar-radius | 695700000 m | IAU 2015 B3, nominal solar radius: 6.957 x 10^8 m | matching |
| astronomical-unit | 149597870700 m | IAU 2012 B2, recommendation 1: 149 597 870 700 m, exactly; the SI Brochure's Table 8 gives the same and cites B2 | matching |
| caesium-period | computed: 1 divided by the frequency, 1.08782776 x 10^-10 s | not printed; the brochure's second is 9 192 631 770 of these periods | matching (derived) |
| day | 86400 s | SI Brochure, Table 8: 1 d = 24 h = 86 400 s | value matching; **description different** |
| light-time-one-au | computed: 1 au divided by c, 499.004784 s | not printed in either; both inputs match | matching (derived) |

### What is different

- **The day's description.** scales.json calls it "a unit accepted for use with the SI". Version 4.01 (June 2026) no longer
  uses that heading for the day. Table 8 is now titled "Non-SI units", and the day stands in it among long-standing units
  of time and angle. The version list on the page gives this as a change of 4.01. The value has not changed.
- **For the wording of the three radii.** B3 says its nominal values are conversion factors chosen close to the best
  estimates, and are not the true properties of the Sun or planets. scales.json already says "nominal". The Earth's figure
  is the "zero tide" equatorial radius; Jupiter's is the radius at one bar of pressure.

## b. nidirect's urgent pages, copied (FU-3016)

The Owner opened the four pages in their own browser on 26 December 2026 and saved each one. The text between the
"copied text" marks was taken from those saved pages by a script, not typed, and then compared word for word with a
second extraction of the same pages: all four were the same (727, 652, 170 and 250 words). The headings copied are the
ones FU-3016's note names.

- **Licence line:** Contains public sector information licensed under the Open Government Licence v3.0. Source: nidirect,
  <https://www.nidirect.gov.uk>, © Crown copyright.
- The licence page, <https://www.nidirect.gov.uk/articles/crown-copyright> (modified 23 August 2022, from its own code), was
  read again that day. It puts the site's information under the Open Government Licence and links to the National
  Archives' page for it; it names no version number, so "v3.0" is the current version and not nidirect's own word. The
  source must be acknowledged, and nothing may suggest that nidirect endorses the use. Logos and other people's rights
  are left out. nidirect gives no credit sentence of its own on that page.
- **What the copy changes:** headings are shown in bold; the page's "(external link opens in a new window / tab)" note is
  left out; each link's address is put after its words in angle brackets; b4's table is written as a Markdown table. No
  other word is added, taken out or changed. The page's own slips are kept ("telephone:116 123" has no space).
- **Read:** each page whole. **NOT read:** the pages the links lead to, including the list of Gateway Services teams
  (b3), which holds the numbers to call for a child. No phone number was rung.
- **For the coordinator:** FU-3016 asks for the 999 line first. On b1 it is the last line under "Deciding if you need an
  emergency service". On b2, 999 is given for the police, under "If you're caring for someone". On b4 it is under
  "Police". The copied part of b3 has no 999 line at all.

### b1. Someone is seriously ill or injured

- Address: <https://www.nidirect.gov.uk/articles/urgent-and-emergency-care-services>
- Title: Urgent and emergency care services
- Modified: 30 November 2026 (from the page's own code)
- Copied: the headings "Emergency department" to "When it's not a life-threatening emergency"

<!-- copied text begins -->

**Emergency department**

You should only go to a hospital emergency department if you, a friend or relative has a medical emergency.

Waiting times at emergency departments can change quickly without warning.

Waiting time can be dependent on triage priority category (your medical need and how critical or life-threatening it may be), with the most critically urgent patients requiring treatment first.

Information on where to find emergency departments in Northern Ireland and waiting times is available at:

- Emergency Department waiting times <https://www.nidirect.gov.uk/articles/emergency-department-average-waiting-times>

Information on emergency departments for each Trust is available at the links below:

- Belfast HSC Trust <https://belfasttrust.hscni.net/service/emergency-departments/>
- Northern HSC Trust <https://www.northerntrust.hscni.net/service/emergency-and-urgent-care-services/>
- South Eastern HSC Trust <https://setrust.hscni.net/service/emergency-department/>
- Southern HSC Trust <https://southerntrust.hscni.net/get-in-touch/out-of-hours-and-emergency-contacts/>
- Western HSC Trust <https://westerntrust.hscni.net/services/emergency-department-and-urgent-care-services/phone-first/>

**Deciding if you need an emergency service**

It is often very obvious if someone is seriously ill and needs immediate emergency care.

An emergency, critical or life-threatening situation may involve:

- unconsciousness
- a suspected stroke <https://www.nidirect.gov.uk/conditions/strokes>
- heavy blood loss
- a deep wound such as a stab wound
- a suspected heart attack <https://www.nidirect.gov.uk/conditions/heart-attack>
- difficulty in breathing <https://www.nidirect.gov.uk/conditions/shortness-breath>
- severe burns <https://www.nidirect.gov.uk/conditions/burns-and-scalds>
- a severe allergic reaction <https://www.nidirect.gov.uk/conditions/anaphylaxis>

If you or someone else needs emergency treatment that is critical or immediately life-threatening, phone 999 and ask for the ambulance service.

**'Phone First' service**

If you think you need urgent or emergency care, which is not immediately life-threatening, use the Phone First service, if available in your Trust area.

You will be medically assessed on the phone by a health professional and will be given advice and directed to the most suitable urgent or community service to meet your treatment or care needs.

This could include an appointment to go to:

- an Emergency Department
- an Urgent Care Centre
- a Minor Injuries Unit
- a GP
- a pharmacist
- another service

The service is available at the following Health and Social Care Trusts:

- South Eastern HSC Trust <https://setrust.hscni.net/service/emergency-department/>
- Southern HSC Trust <https://southerntrust.hscni.net/get-in-touch/out-of-hours-and-emergency-contacts/>
- Western HSC Trust <https://westerntrust.hscni.net/services/emergency-department-and-urgent-care-services/phone-first/>

Further information is available at:

- Phone First <https://online.hscni.net/our-work/no-more-silos/phone-first-faqs/>

**Things to remember in an emergency**

There are a few things that you should remember in any emergency to help you to deal with the situation quickly and efficiently.

They are:

- stay calm, shout for help
- you may need to get someone to telephone 999 - make sure they know where the ambulance has to come to and that they have some details about the person who is injured or ill
- don't put yourself in danger - if someone has been electrocuted, make sure you switch off the power supply before touching them
- do everything you can to help the person
- don't give the person anything to eat, drink or smoke
- don't stick anything in their mouth
- follow the instructions the ambulance service call handler may give you

The best way to help a person very often depends on what is wrong with them.

Sometimes, the quickest way to help is to take the person to the nearest Emergency Department (ED).

However, even if your hospital is fairly close, you should call an ambulance and not move the patient if you think they:

- may have hurt their back or neck
- have any other injury that may be made worse by moving them
- the person has severe chest pain or difficulty breathing

**When it's not a life-threatening emergency**

Minor Injury units or urgent care services offer medical help when it's not a life-threatening emergency and can help with many of the most common problems people go to Emergency Departments for.

These services can treat injuries that are not critical or life-threatening, such as:

- injuries to upper and lower limbs
- broken bones <https://www.nidirect.gov.uk/conditions/broken-bones-fractures>, sprains <https://www.nidirect.gov.uk/conditions/sprains-and-strains>, bruises and wounds
- bites – human, animal <https://www.nidirect.gov.uk/conditions/animal-and-human-bites> and insect <https://www.nidirect.gov.uk/conditions/insect-bites-and-stings>
- burns and scalds <https://www.nidirect.gov.uk/conditions/burns-and-scalds>
- abscesses <https://www.nidirect.gov.uk/conditions/abscess> and wound infections
- minor head injuries <https://www.nidirect.gov.uk/conditions/minor-head-injury>
- broken noses and nosebleeds <https://www.nidirect.gov.uk/conditions/nosebleed>
- foreign bodies in the eyes and nose

Further information on where to find Minor Injuries units and Urgent Care centres and their contact details are available at the following links:

- Northern Trust - Minor Injuries Units <https://www.northerntrust.hscni.net/service/minor-injuries-service/>
- South Eastern Trust – Minor Injuries Unit <https://setrust.hscni.net/our-hospitals/help-us-help-you/>
- Southern Trust - Minor Injuries <https://southerntrust.hscni.net/service/minor-injuries/>
- Western Trust – Urgent Care and Treatment Centre, Omagh Hospital <https://westerntrust.hscni.net/services/emergency-department-and-urgent-care-services/urgent-care-and-treatment-centre-omagh-hospital/>

Each Emergency Department in the Belfast Trust <https://belfasttrust.hscni.net/service/emergency-departments/> has a minor injury stream which manages certain minor injuries from triage through the emergency nurse practitioners.

Remember:

- you should not go to an Emergency Department as an alternative to your GP
- calling 999 for an ambulance does not get you to the top of an ED queue - patients are seen based on medical need, not who gets to the hospital first

<!-- copied text ends -->

### b2. Someone may harm themselves

- Address: <https://www.nidirect.gov.uk/articles/mental-health-emergency-if-youre-crisis-or-despair>
- Title: Mental health emergency - if you're in crisis or despair
- Modified: 2 April 2026 (from the page's own code)
- Copied: the headings "Help and support" to "Childline"

<!-- copied text begins -->

**Help and support**

Someone who’s having suicidal thoughts may not ask for help, but that doesn’t mean they don’t want help and support.

It can be hard to find the words to express what they are feeling.

If you're concerned about someone, you could:

**Show you care**

Show you care by saying something like:

- "I’m worried about you and I want to help"

**Discuss suicide**

Asking about suicide won’t put the idea in people’s heads. You could ask:

- "Do you feel like harming yourself?"
- "Do you feel like ending your life?"

**Call for help**

Call for help and encourage them to look for help. You could say:

- "You are not alone and there are people who can help you out of this situation"
- "I will stay with you until you get help"

**Recognising potential warning signs**

Suicide prevention begins with recognising warning signs that someone may be considering taking their own life.

The signs include:

- talking about death or suicide
- pre-occupation with death
- depression
- hopelessness
- alcohol and drug misuse
- low self-esteem
- bereavement
- relationship break-up
- changes in behaviour
- previous suicide attempts
- self-loathing or self-hatred
- sorting their affairs
- social isolation
- self-destructive behaviour
- sudden sense of calm or appearing very upbeat following depression

Don't avoid talking about suicide.

Talking about suicide in an open, non-judgmental, sensitive, discreet and practical way can allow someone in crisis to know they aren't alone and help is available.

**Your care plan**

If you have a care plan, there are names and numbers to contact in an emergency.

If you were, or are being treated for a mental illness, you should have a care plan.

**Where to go for help**

If you don't have a care plan, or can't find it, you could:

- make an emergency appointment with your doctor, or GP out of hours service <https://www.nidirect.gov.uk/articles/gp-out-hours-service>
- call your mental health worker if you have one
- go to the accident and emergency department at your local hospital

**Mental health crisis team**

All trust areas have a mental health crisis team with:

- psychiatric nurses
- social workers
- support workers

They:

- carry out mental health assessments
- offer support and short-term help until another team is available, or the help is no longer needed

You can ask your GP or the GP out of hours service about the mental health crisis team for your area.

- Find a mental health organisation in your area <https://www.mindingyourhead.info/services>

**If you're caring for someone**

If you're caring for someone, there are support services that can help.

- Mental health services and support <https://www.nidirect.gov.uk/articles/mental-health-services-and-support>

If they're in immediate danger, telephone the police on 999.

**If you need someone to talk to**

If you want to talk about how you feel or how you deal with someone else's behaviour, you can speak to a friend, family member or your GP.

**Lifeline freephone helpline**

If you're at risk of self-harm or feeling anxious, phone Lifeline.

Lifeline is a crisis response helpline available to everyone in Northern Ireland.

It is confidential, free and open 24 hours every day.

If you're concerned about a friend or family member, you can also call Lifeline for advice.

- telephone: 0808 808 8000
- website: Lifeline <https://www.lifelinehelpline.info/>

Counsellors answer all telephone calls. They listen, help and support you in confidence. They don't judge you.

Lifeline can help with:

- self-harm
- depression
- anxiety
- suicide
- trauma
- sexual violence and abuse

Lifeline can arrange an appointment for face-to-face counselling or other therapies in your area within seven days.

They can put you in touch with follow-up services so you get the best possible response.

Lifeline also gives support and guidance to:

- families
- carers
- concerned friends
- professionals
- teachers
- youth workers
- clergy and communities

**The Samaritans**

The Samaritans offer a 24-hour telephone helpline:

- telephone: 028 9066 4422 (local call charges apply)
- national telephone:116 123 (this number is free to call)
- textphone: 08457 90 91 92

You can also contact them by email or post.

- Samaritans <https://www.samaritans.org/ni/branches/>

**Childline**

If you're under 19, you can contact Childline:

- telephone: 0800 1111
- Childline <https://www.childline.org.uk/get-support/contacting-childline/>
- Young minds <https://www.youngminds.org.uk/>

<!-- copied text ends -->

### b3. A child may be at risk of abuse

- Address: <https://www.nidirect.gov.uk/articles/reporting-child-abuse-and-neglect>
- Title: Reporting child abuse and neglect
- Modified: 24 October 2025 (from the page's own code)
- Copied: the headings "Who to contact" and "What you will be asked"

<!-- copied text begins -->

**Who to contact**

If you think that a child living in Northern Ireland:

- is being abused
- has been harmed in any way
- is likely to suffer harm

You should contact the Gateway Services teams for Children’s Social Work at the Health and Social Care (HSC) Trust in the area that the child lives.

- Gateway Service Teams contact details <https://www.nidirect.gov.uk/publications/gateway-service-teams-contact-details>

You can also contact the National Society for the Prevention of Cruelty to Children's (NSPCC) free and confidential helpline service which is available between 10.00 am and 4.00 pm Monday to Friday.

- NSPCC - Child protection <https://www.nspcc.org.uk/about-us/our-impact/our-work-uk/northern-ireland/>

**What you will be asked**

You will be asked to give information such as:

- where the child lives
- their personal or family details, if known
- who cares for them
- your concerns

All calls about concerns for the safety of a child are taken seriously and treated in confidence. It is up to you if you give your name.

Social services will investigate your concerns and take suitable action to make sure that the child is protected.

<!-- copied text ends -->

### b4. An adult may be at risk of abuse

- Address: <https://www.nidirect.gov.uk/articles/who-contact-if-you-suspect-abuse-exploitation-or-neglect>
- Title: Who to contact if you suspect abuse, exploitation or neglect
- Modified: 12 January 2026 (from the page's own code)
- Copied: the opening lines and the headings "Contacting the Adult Protection Gateway Service" and "Police"

<!-- copied text begins -->

If you are in immediate danger, contact the police. If you suspect abuse, exploitation or neglect is happening to someone, report your concerns to the Adult Protection Gateway Service. The service is available in the local Health and Social Care Trust. You can also tell the police.

**Contacting the Adult Protection Gateway Service**

You can telephone the service in each Trust area.

| HSC Trust | areas covered | 9.00 am - 5.00 pm telephone number | out-of-hours emergency telephone number |
| --- | --- | --- | --- |
| Western Adult Protection Gateway Service | Londonderry/Derry, Limavady, Strabane, Omagh, Enniskillen | 028 7161 1366 | 028 9504 9999 |
| Southern Adult Protection Gateway Service | Craigavon, Banbridge, Dromore, Lurgan, Portadown, Gilford, Armagh, Coalisland, Dungannon, Fivemiletown, Markethill, Moy, Tandragee, Ballygawley, Newry, Bessbrook, Annalong, Rathfriland, Warrenpoint, Crossmaglen, Kilkeel, Newtownhamilton | 028 3756 4423 | 028 9504 9999 |
| Belfast Adult Protection Gateway Service | Greater Belfast area | 028 9504 1744 | 028 9504 9999 |
| Northern Adult Protection Gateway Service | Antrim, Carrickfergus, Newtownabbey, Larne, Ballymena, Cookstown, Magherafelt, Ballycastle, Ballymoney, Portrush, Coleraine | 028 9441 3659 | 028 9504 9999 |
| South Eastern Adult Protection Gateway Service | Lisburn, Dunmurry, Moira, Hillsborough, Bangor, Newtownards, Ards Peninsula, Comber, Downpatrick, Newcastle, Ballynahinch | 028 9250 1227 | 028 9504 9999 |

**Police**

To contact the police in a non-emergency situation telephone 101. If it's an emergency, telephone 999.

If you are in immediate danger, contact the police. If you suspect abuse, exploitation or neglect is happening to someone, report your concerns to the Adult Protection Gateway Service. The service is available in the local Health and Social Care Trust. You can also tell the police.

<!-- copied text ends -->

## c. The Legal Services Board on AI legal tools for consumers (FU-2106)

Everything here is in our own words. No copyright or licence words were found in either report, so nothing is copied.

### The page

- <https://legalservicesboard.org.uk/research-2/ai-in-legal-services-consumer-expectations-and-existing-standards>
- "AI in legal services: consumer expectations and existing standards", published 10 June 2026. Read whole.
- It introduces the two reports below, and says the regulator's next steps are its AI plan for 2026/27 and work on an AI
  Growth Lab with the Solicitors Regulation Authority, the Council for Licensed Conveyancers and the Information
  Commissioner's Office.
- It gives the share of adults with a legal problem who get no professional help as about 32%.
- The Owner saved both reports from this page in their own browser, because the site refused the session's own download.
- NOT read: the infographic and the AI plan, which the page also links to.

### Report 1: the standards that exist

- **Existing Standards for AI-Powered Business-to-Consumer Lawtech: A Landscape Review.** Prepared by o-x.ai for the Legal
  Services Board, April 2026, 76 pages.
  <https://legalservicesboard.org.uk/wp-content/uploads/2026/06/Existing-Standards-AI-Powered-B2C-Lawtech-o-x_ai.pdf>
- Read whole, with every chart, the references and the end notes. NOT read: the documents it reviews.
- **What was done:** 234 documents from 70 organisations, collected up to 6 March 2026; 160 of them had something on at
  least one of 17 themes. An AI tool did the extraction and people reviewed it. Nine interviews. It calls itself a snapshot;
  some paid-for ISO and IEEE standards were seen only through abstracts or other people's accounts (pages 4, 13 to 15, 56).

What it finds (page numbers are the printed ones):

- Standards that protect consumers of AI legal tools are almost entirely absent. Most of what exists takes for granted that a
  lawyer stands between the tool and the person (6, 54, 68).
- Guidance is the largest kind: 135 documents, 58%. For 160 documents, 68%, it could not tell whether they bind anyone
  (17, 20).
- The three most urgent gaps: noticing that a user is vulnerable, sending people to proper help, and complaints and
  redress. Next: accessibility, consistency, reliability and accuracy (52, 53).
- **Accuracy:** no legal standard sets tests before release, or limits or disclosure for invented answers (24, 26).
- **Saying it is AI:** Article 50 of the EU AI Act is among the most detailed rules. Guidance for lawyers advises disclosure but sets
  no wording or timing (31).
- **Vulnerable users:** no standard gives a workable way to notice one during a conversation (32).
- **Sending people to help:** nothing agreed on what should trigger it, no method for telling an ordinary user how
  confident the tool is, and almost nothing on pointing people to complaints bodies (32).
- **Human oversight:** detailed rules exist only inside regulated practice (43).
- **Redress:** the Legal Ombudsman covers only authorised persons, so a user of an unregulated tool has no route there
  (36).
- **Data protection:** well developed through data protection law, with questions still open for AI (37 to 39).
- **Seven structural gaps** (54): providers nobody regulates; tools that cross borders; the burden on small providers;
  consumer protection; no professional in between; the unclear line round reserved legal work; and the unclear line between
  legal information and personal advice.
- It gives five "potential implications", not recommendations (69): deal with the main gaps first; adapt working models from
  healthcare and financial services; protect people who use tools without a lawyer, perhaps by voluntary accreditation;
  expect more where the risk is greater; and find a practical line between information and advice, perhaps by whether
  people are likely to rely on it.

How many of the 234 documents touch each theme (figure 5, page 22): transparency 135, accountability 124, human oversight 110,
quality assurance 103, bias 94, reliability 93, traceability 93, fairness 92, accuracy 91, vulnerability 85, data protection
80, non-discrimination 79, privacy 76, signposting 65, redress 52, accessibility 51, consistency 47.

### Report 2: what consumers expect

- Cover title **AI in Legal Services, Research Report**; the page calls it "AI in legal services: consumer expectations and
  attitudes". Michael Keating and Ruth Gosling, M·E·L Research, 13 April 2026, 67 pages.
  <https://legalservicesboard.org.uk/wp-content/uploads/2026/06/LSB-Public-Panel-AI-Powered-Legal-Services.pdf>
- Read whole, with the questionnaire, the scenarios and every chart.
- **What was done:** five expert interviews (November 2025); three discussion events in London, Manchester and Cardiff (December
  2025); an online community (January 2026); and an online survey of 1,000 legal service users in England and Wales (18
  February to 17 March 2026). The survey answers were given with less background than the discussions had (8, 44, 45).

What it finds:

- **Better or worse because of AI** (19): ease of use 70% better, accessibility 66%, affordability 64%, accuracy 58%,
  transparency 56%, protection 49%.
- **Acting without asking:** when a tool spots an unlawful rent rise, 82% expect it not to act by itself; the most chosen
  answer, 57%, is to warn the person and offer a draft letter to check (14). 63% reject action without consent even if it is
  easy to undo, and 68% even if it is meant to protect them (16). 81% agree a tool should never act automatically for a
  vulnerable person when the stakes are high (16).
- **Keeping up with the law:** 87% expect even a free tool to be kept up to date with all changes (67%) or the important ones
  (20%); 52% expect it to hold only the law of England and Wales (28, 29).
- **Complaints:** 89% expect a complaints process: 66% with a person, 23% with a chatbot only (30).
- **Free and paid:** people accept that a free tool is less convenient, not that it is less safe (26, 27). They expect these usually
  or always, paid then free: accurate 79% and 68%, transparent 79% and 70%, unbiased 78% and 68%, customer protection 76%
  and 62%, compensation 70% and 55% (28).
- **Rules:** 57% lean to mandatory rules and 24% to a voluntary mark (37). 47% say a strict minimum standard would protect
  people and 28% that it would limit innovation (34).
- **Five red lines.** Page 4 lists: a minimum guarantee of accuracy; no action that matters without informed consent first;
  some human oversight; redress for harm; protection of personal information. These are the authors' conclusion from all
  the stages, not something the survey measured, so none has a percentage.
- **What is realistic** (38 to 42): the authors rate the gap between hope and reality high for accuracy, accountability and
  safety, and medium for consent and human oversight. They say keeping a tool cheap pulls against accuracy, accountability
  and oversight.
- It has no finding on whether people want to be told that they are dealing with AI.

### Differences inside the sources, for whoever quotes them

- **How many people took part:** the text says 60 at the events and 40 in the online community (2, 44, 45). The report's own
  method chart, printed twice, says 48 and 30 (8, 44).
- **The fifth red line:** page 4 has protection of personal information; pages 38 and 42 have user safety in its place.
- **"1,000 adults":** the page says adults; the report says legal service users from the regulator's Public Panel.
- **"Non-binding guidance, 58%":** the page's words. Report 1 says 58% is guidance, and that for 68% of the documents the status
  is unknown.
- **The best covered theme in report 1:** transparency on page 30, data protection on page 37. Its own counts put transparency
  first (135) and data protection eleventh (80).
- **The weakest theme in report 1:** vulnerability on pages 30 and 32, though consistency, accessibility, redress and
  signposting have fewer documents. Its point there is about depth, not the count.

## d. Understanding by Design (FU-2061)

- **Publisher:** ASCD (now ISTE+ASCD), United States.
- **The page that describes the framework:**
  <https://files.ascd.org/staticfiles/ascd/pdf/siteASCD/publications/UbD_WhitePaper0312.pdf>, "Understanding by Design
  Framework", by Jay McTighe and Grant Wiggins, 13 pages, on ASCD's own file host. Read whole.
  - Date: copyright 2012 on its first page; the file name ends 0312. No day is shown.
  - **It does describe the framework.** In our words: a way to plan curriculum, assessment and teaching that starts from
    the understanding and lasting use of learning a course is meant to produce. It has seven stated principles and three
    stages: first the results wanted, then the evidence that would show them, then the lessons. The stages must agree with
    each other and with the standards being taught to. Six kinds of evidence of understanding are named, not ranked, and
    not all needed each time. It says it is not a fixed recipe.
- **The publisher's current book page:**
  <https://www.ascd.org/books/understanding-by-design-expanded-2nd-edition?variant=103055>, "Understanding by Design,
  Expanded 2nd Edition", released March 2005. Its note on the authors calls it a framework for curriculum design built on
  planning backward. It does not set out the three stages in the text shown.
- **Rights:** all rights reserved; no open licence on either page. The name is a registered trade mark. The two pages
  differ on the owner: the 2012 paper names ASCD and asks for written permission; the current book page names Backward
  Design, LLC, with the marks used under licence.
- **NOT read:** the book itself; the text behind the book page's two "Read more" controls; ASCD's terms of service. The
  address www.ascd.org/understanding-by-design does not exist (404).

## e. Companies Act 2006: forming and registering a company (FU-3440)

Publisher: legislation.gov.uk (The National Archives), under the Open Government Licence v3.0. No bot check appeared. On
each page below, the note on changes said that there were no known outstanding effects. The latest version date shown for
Part 2 was 18 November 2025.

| Read | Address |
| --- | --- |
| Part 1, sections 1 to 6, whole | <https://www.legislation.gov.uk/ukpga/2006/46/part/1> |
| **Part 2, sections 7 to 16, whole, with its amendment notes** | <https://www.legislation.gov.uk/ukpga/2006/46/part/2> |
| Part 3 Chapter 2, sections 18 to 21 | <https://www.legislation.gov.uk/ukpga/2006/46/part/3/chapter/2> |
| Part 6, sections 86 to 88A | <https://www.legislation.gov.uk/ukpga/2006/46/part/6> |
| Section 88B | <https://www.legislation.gov.uk/ukpga/2006/46/section/88B> |
| Section 1110A | <https://www.legislation.gov.uk/ukpga/2006/46/section/1110A> |

### Summary, in our own words

- **Kinds of company (ss. 3 to 6).** Limited by shares, limited by guarantee, or unlimited; private unless its certificate
  says public. A new company cannot be limited by guarantee and also have a share capital. A limited company may be formed
  as a community interest company under a separate Act.
- **How one is formed (s. 7).** One or more people sign up to a memorandum of association and meet the registration
  requirements. It may not be formed for an unlawful purpose.
- **The memorandum (s. 8).** It says that the subscribers wish to form a company and to become members, taking at least one
  share each if there is a share capital. It must be in the prescribed form and authenticated by each subscriber.
- **What is delivered to the registrar (s. 9).** The memorandum, an application, the documents the section lists, and a
  statement of compliance. The application states:
  - the proposed name; which part of the UK the registered office is in; whether liability is limited, and how; private or
    public; and that the purposes are lawful;
  - share capital and first shareholdings (s. 10), or a guarantee (s. 11);
  - the proposed officers (s. 12), and who will have significant control (s. 12A);
  - the registered office, which must be an appropriate address (s. 86), and a registered email address (s. 88A);
  - the type of company and its intended main business activities; and its own articles, so far as it does not rely on the
    model ones.
  - It goes to the registrar for the part of the UK where the registered office will be.
- **Officers (s. 12).** At least the first director or directors; for a public company also a secretary. The subscribers
  state that each person has agreed to act. For each individual named as director, the statement must confirm that their
  identity is verified (s. 12(2A), in force from 18 November 2025).
- **Verified identity (s. 1110A).** Either the registrar has verified the person, or an authorised corporate service
  provider has, and has told the registrar so. Regulations may say when a verification lapses.
- **Significant control (ss. 12A, 12B).** The application says whether anyone will be registrable as having significant
  control and, if so, gives their particulars, with a statement that the individual knows. It may include a statement that
  such a person's identity is verified.
- **Articles (ss. 18 to 21).** A company must have articles. A limited company that registers none has the model articles in
  force on its registration date. It may change them by special resolution.
- **Registration and its effect (ss. 13 to 16).** If satisfied, the registrar registers the documents and gives a certificate
  stating the name, number, date, kind of company and where its office is. The certificate is conclusive evidence of
  registration. From that date the members are a body corporate, the subscribers hold their shares, and the officers named
  are treated as appointed.
- **Duties that start at once (ss. 86 to 88B).** Keep the registered office at an appropriate address, and the registered
  email address working. Failing without reasonable excuse is an offence by the company and by each officer in default.
  Either may be changed by notice to the registrar.

### Shown on the page but not wholly in force

The amendment notes mark these as in force only for making regulations, and otherwise prospective. They are not to be read
as today's duties: s. 9(3A) and s. 9A (information and disqualification statements about subscribers); s. 12(4) to (7) and
s. 12A(1A) (disqualification statements about directors and people with significant control); the replacement of s. 12A(4);
the closing words of s. 16(6); and the removal of s. 9(3), s. 10(3) and s. 11(2). Section 12B(1), (3) and (5) were left out
of the start on 18 November 2025.

### NOT read

Part 5 (names; its business names chapter is already a row of its own); sections 22 to 28 (entrenchment and later effects
of articles); Part 21A (the register of people with significant control); Part 24 (the yearly confirmation statement);
Part 10 (directors' duties); section 1110B; the regulations that prescribe the forms, model articles, fees and identity
checks; Companies House's own guidance. So "its first filings", in the row's words, are read only as far as registration.
