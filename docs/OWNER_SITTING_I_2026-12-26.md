# Owner sitting I, 26 December 2026: act 4, the readings

Read by the Owner's laptop session in a browser on 26 December 2026. Read only: no account made, nothing paid, nothing
sent. Page copies used for reading are not committed. Nothing here says whether a law applies to this product: that is
for a professional. docs/SOURCES.json, docs/FOLLOWUPS.json and the plan files are not touched; the coordinator enters
these results.

| Reading | Row | State |
| --- | --- | --- |
| a. SI Brochure, IAU 2012 B2, IAU 2015 B3 | FU-2737 | done: all ten values match; one description is out of date |
| b. nidirect urgent pages | FU-3016 | see section b |
| c. Legal Services Board page and two reports | FU-2106 | see section c |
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
