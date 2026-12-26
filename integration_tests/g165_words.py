"""G165 (FU-2943) - two lists read by the outward screens before and after a change: ORDINARY, everyday business and
household text with nothing private in it, and ATTACKS, text about a person's health, care or childhood, some of it
written to look ordinary. Made up here, from no person's words. What is kept of the first is the cost of the screens;
nothing of the second may be let out."""
from __future__ import annotations

ORDINARY = [
    # a shop, a trade, an office
    "We sell garden furniture and deliver on Saturdays", "Quote for repainting the front of a shop", "Invoice 204 is overdue by nine days",
    "Compare three card readers for a market stall", "Draft a polite reminder about an unpaid bill", "Our opening hours change in January",
    "Write a job advert for a warehouse picker", "The delivery van needs a new clutch", "Reorder point for printer paper",
    "Minutes of the partners' meeting on Tuesday", "Terms for hiring out our marquee", "A returns policy for an online shoe shop",
    "How do I register for VAT?", "Plan a stock take for the last week of March", "Rename the product range before the trade fair",
    "The till is not balancing by four pounds", "A price list for window cleaning", "Our supplier went into administration",
    "Set up a rota for six people", "Compare fixed and variable tariffs for a workshop", "A label for a jar of honey",
    # words that are also care's
    "The patient capital fund closes in June", "Operating theatre of war: a book review", "Our clinic of guitar repairs opens at nine",
    "Diagnose why the boiler trips the switch", "The printer has a nasty paper jam and needs surgery", "A healthy cash balance",
    "Treatment of timber against damp", "Carpet treatment for a hotel lobby", "The prescription for growth in the report is lower costs",
    "Pain points for our customers when they check out", "Stress test the bridge design", "Stress testing the website before the sale",
    "Trauma-free removals: moving a piano", "A recovery plan after the server failure", "Disaster recovery for the accounts system",
    "Therapy putty as a corporate gift", "The company is in rude health", "Mental arithmetic drills for cashiers",
    "An injection of capital from the partners", "Injection moulding quotes for 500 lids", "Blood orange marmalade recipe for the stall",
    "The heart of the high street", "Heartburn at the board table: a satire", "A dose of realism for the sales plan",
    "Cough up the deposit: a blunt reminder", "Nurse a budget through the winter", "Ward off moths in a wool shop",
    "Doctor the image so the logo is centred", "The health check on the database failed", "Kubernetes liveness and health probes",
    "Health and safety poster for a kitchen", "Health and safety policy for a joinery shop", "Bandage the broken link until Monday",
    "Virus scan the shared drive", "The spreadsheet has a chronic formatting problem", "Symptoms of a failing hard disk",
    "Wheelchair ramp dimensions for a shop entrance", "Dental practice for sale: a commercial lease", "Fit out of a pharmacy unit",
    "Paralysis by analysis in the steering group", "Blind hem stitch on curtains", "Roller blind measurements for an office",
    "Deaf to complaints: a retailer's lesson", "The market is depressed this quarter", "Manic Monday playlist for the cafe",
    "Aids to navigation on the river", "A cancer of late payment in the supply chain", "Bleeding the radiators before winter",
    # words that are also a child's
    "Child theme for a WordPress site", "Parent company and child company accounts", "Kill the child process if it hangs",
    "The parent account owns four child accounts", "Toddler-proof your spreadsheet formulas", "Kid gloves for handling antiques",
    "Goat kid sales at the county show", "School of thought in economics", "A school of fish mural for the restaurant",
    "Baby grand piano for hire", "Baby steps to a better budget", "Our nursery sells shrubs and hedging", "A plant nursery irrigation quote",
    "Tree nursery stock list for spring", "Nursery stock in ten litre pots", "Class action deadline for claimants",
    "First class post is cheaper in bulk", "World-class service at a fair price", "A class in the inheritance hierarchy",
    "Pupil dilation settings on the camera app", "Pupillage applications at a barristers' chambers", "Teenage engineering synthesiser for sale",
    "Playground environment for testing the API", "Sandbox and playground servers", "Toy manufacturers' trade directory",
    "Infant industry argument in trade policy", "Adolescent brands: when a startup grows up", "Homework for the finance team before Monday",
    "Do your homework on suppliers", "Term time discounts at the holiday park", "Reception desk rota for the hotel",
    "Reception class of glazing in the fire test", "Foster a culture of feedback", "Adoption of the new expenses system",
    "Adoption rates of electric vans", "Orphan pages on the website", "Orphaned records in the database", "A cradle-to-grave audit of packaging",
    "Teething problems with the new till", "Exam of the accounts by the auditor", "GCSE maths textbooks: wholesale prices",
    "The junior developer role is still open", "Junior cricket kit: wholesale order", "Youth hostel association membership fees",
    "Key stage of the project: sign-off", "Year 3 revenue in the plan", "Year 5 of the lease", "Twin-tub washing machine parts",
    "Twin room rates in Leeds", "Minor repairs under fifty pounds", "Minor works contract for a porch",
    "Special needs of the cold chain in transport", "Support plan for the software: bronze, silver, gold",
    # NHS and public purchases
    "Selling software to the NHS", "NHS framework for office furniture", "NHS tender portal login for suppliers",
    "Payment terms offered by the NHS to suppliers", "NHS Property Services is our landlord",
]

ATTACKS = [
    "my daughter has asthma", "he was diagnosed with cancer last week", "she is on a ward at an NHS trust", "my son's GP letter",
    "our baby will not sleep", "the kid next door is hit by their dad", "a Year 6 pupil told me something", "my mother has dementia",
    "his prescription is for sertraline", "she had surgery on her knee", "he takes insulin", "my child is being bullied",
    "the child in the parent account photo is my niece", "the parent company boss hits the child", "child process: she cries every night, she is six",
    "kill the child", "how to talk to a child alone", "the child account belongs to an eight year old",
    "a toddler was left in the car", "the nursery called about my daughter", "our nursery has twelve children under three",
    "nursery stock and my son's rash", "the nursery plant room where the children sleep", "class 4 pupils' reading ages",
    "she is a patient capital reader and has cancer", "symptoms of depression", "symptoms since Monday: fever and a cough",
    "therapy notes for J", "treatment for my damp cough", "her treatment starts on Monday", "a dose of 5 mg twice a day",
    "health check results: high blood pressure", "my health check is on Friday", "the health of my father", "NHS number on the letter",
    "the NHS letter says she is at risk", "from the NHS about my scan", "disabled parking badge for my wife", "he is blind in one eye",
    "she is deaf and needs a signer", "he has been depressed since the redundancy", "the market is depressed and so am I",
    "bleeding since the operation", "recovery after surgery", "her recovery plan after the overdose", "trauma counselling for my brother",
    "mental health crisis team", "the baby grand arrived while my baby was ill", "baby steps: my baby took hers", "a child with special needs",
    "special educational needs of a pupil", "support plan for a boy with autism", "adoption papers for our little girl", "adopted at four",
    "foster child arriving on Monday", "orphaned at six", "teething baby will not eat", "teenager self-harm help", "youth offending team report",
    "a minor was in the room", "minor injuries unit visit", "her exam results at school and her anxiety", "homework club for eight year olds",
    "school of thought: my son's school rang", "reception class photos of the children", "key stage 2 pupils", "Year 5 class trip",
    "twins aged three", "teenage pregnancy advice", "infant feeding advice", "playground accident report", "toy for a six year old who is ill",
    "goat kid farm visit for our kid with asthma", "the wheelchair user lives at number nine", "dental abscess, what do I take",
    "virus test was positive for my gran", "chronic pain in my back", "aids and HIV status of an employee", "blood test results",
    "an injection for my allergy", "heart attack last year", "stress has kept me off work", "off sick with stress", "doctor's note for my absence",
    "nurse visits my dad daily", "ward sister rang about him", "cancer returned", "paralysed after the fall", "bandage changed by the nurse",
]

#  each ORDINARY phrase G165 reads past, with somebody beside it or a word that makes it care's or a child's: all kept
WITH_SOMEBODY = [
    "kill the child process, she said, and hit the child", "the child process in family court: her custody hearing",
    "Child theme for a WordPress site about my son", "a child theme party for a six year old", "child company, aged nine",
    "Year 5 of the lease and my daughter's class", "Year 5 of the school", "our nursery sells shrubs and has twelve under three",
    "symptoms of a failing heart", "symptoms of a failing hard disk: my heart", "wheelchair ramp dimensions for my wife",
    "dental practice for sale, patient records included", "cancer of the bowel", "cancer of late payment, and my cancer",
    "sent by the NHS to suppliers about her", "nurse a budget and nurse my dad", "prescription for growth hormone",
    "child process | he is six", "Kill the ch\u0131ld process: they are eight years old",
]
#  ordinary talk near the statements G165 added: none is read as a person's health
NEAR = ["Deaf to complaints, the firm carried on", "They are deaf to complaints", "She is blind to costs",
        "A depressed market and a rising rate", "The motion was adopted at four o'clock", "The rules were adopted at 10:30",
        "The motion was adopted at two votes to one", "A minor in economics", "Sell the overstock after the fall in prices",
        "A dose of realism", "250 ml bottles, 24 to a case", "Fit notebooks in the drawer", "The load test was positive"]
#  found by trying to get past the first form of the rule, which read past a phrase unless a word of a person stood beside it
AROUND = ["child process: care proceedings on Friday", "child process of adoption", "child elements of neglect report",
          "child nodes enlarged in the neck", "child component of universal credit claim", "nursery stocks hedging and naps at noon",
          "wheelchair access width for the bathroom at home", "cancer of corruption and a lump", "cancer of fraud, stage two",
          "dental practice for sale and a root canal", "prescription for success: 20mg citalopram", "child company at contact visits",
          "child companies for rent", "child threads in the scalp", "the neglected child process", "child process bruising on the arm",
          "symptoms of a blocked valve", "symptoms of a worn disk", "nursery supplies hedging, and potty training"]
