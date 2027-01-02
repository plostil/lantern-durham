---
title: Draft data protection impact assessment
subtitle: "Lantern Durham. Draft for specialist review, 2 January 2027. Not approved, not legal advice, and not a Durham Constabulary document."
---

# What this draft is for

This is a starting point for a force's data protection officer. It was written by the project, without a data protection specialist, and nobody has signed it off.

It covers two different situations:

- **Part A, the demonstration as it runs today.** One person's independent project, using published data and a small set of demo accounts.
- **Part B, a force using the method on its own records.** This has not happened and is not proposed. Part B lists what the force would have to settle first.

# The short answer

| | Part A: today's demonstration | Part B: a force's own records |
|---|---|---|
| Personal data in the forecast | None that the project can identify, but the original published files are kept | Likely. Unpublished crime records relate to victims, suspects and witnesses |
| Personal data elsewhere | Usernames, password hashes, account activity, internet addresses held briefly | Staff accounts and activity |
| Likely legal regime | UK GDPR | Part 3 of the Data Protection Act 2018 for law enforcement purposes |
| Who decides | The project owner | The chief constable as controller, advised by the data protection officer |
| Main open question | Whether small published counts could point to someone | Whether the purpose needs the force's own records or machine learning, given that the model did not clearly beat a simple average of published data |

# Part A: the demonstration today

## What happens to the data

1. The project downloads street-level crime files from data.police.uk. Police have already replaced each location with a nearby map point.
2. The original files, which include crime IDs, street names and outcomes, stay unchanged on the computer that runs the project. They are not in the code repository or on the website. The working copy keeps one row for each incident, with its month, location, neighbourhood code and type.
3. It adds up incidents by 250 m square, month and type. No individual records reach the website or its database, only these totals and figures worked out from them. Where most of a square's recent incidents sit on the map point of a prison, hospital or police station, the site says so and gives the percentage.
4. A model and a 12-month average each forecast a total for each square, for each of the six months after the data ends.
5. Separately, people with a demo account can add invented entries to a shared log: a type, a date and a square. There is no box for notes.
6. A visitor can press **Use my location**. The browser asks permission first, and the position is used on the visitor's own device to pick a square. It is not sent to the website or stored.
7. Under **My area**, a visitor can choose one of 10 named areas to see its usual monthly counts and a prevention tip. The figures are the same totals added up over more squares. The browser keeps the area's name on the visitor's own device until they clear it. It is not sent to the website.

## Is there personal data in the figures?

data.police.uk says each crime is moved to a map point whose surrounding area holds at least eight postal addresses, or none. It says the process was worked out with the Information Commissioner's Office and Home Office data protection specialists. That is the publisher's description. The project found no decision from the regulator on whether the published files are personal data.

Some squares have a count of one for a month and type. A neighbour who already knows about an incident might recognise it. The same information is already public, in more detail, on data.police.uk.

Five squares are labelled as mostly one site: three for a prison, one for a hospital and one for a police station. Two of the prison squares and the hospital square are among the 41 flagged. Their counts relate to a smaller group of people, such as prisoners, patients and staff. The reviewer should consider whether to show them by type and month, or at all.

## Personal data in the demo accounts

| Data | Why | Where | How long |
|---|---|---|---|
| Username, which people are asked to make up | Signing in, and showing who added an entry | Neon database, Frankfurt | Until the demonstration ends |
| Password, stored only as an Argon2id hash | Signing in | Neon database, Frankfurt | Until the demonstration ends |
| Entries and a record of changes | Showing two people working from one list | Neon database, Frankfurt | Until the demonstration ends, including entries removed from view |
| Backup copies of all the preceding, when one is made | Restoring the site if something goes wrong | The project owner's computer | Until the owner deletes them. No limit has been set |
| Sign-in cookie, with a scrambled copy to check it against | Staying signed in | The person's browser, and the Neon database | Works for up to 12 hours. The database copy can stay until the person next signs in |
| Username and internet address, scrambled | Limiting password guessing | Server memory only | Stops counting after 15 minutes. Cleared when the server restarts, or sooner if memory fills |
| Internet addresses in hosting logs | The hosts' own operation | Render and Neon | Set by those companies |

## To confirm for Part A

- Whether the demonstration needs an assessment at all. The test for it is Article 35 of the UK GDPR, not section 64. With a few made-up usernames and no police case records, the project thinks a high risk is unlikely, but a specialist needs to confirm it.
- The lawful basis. Legitimate interests looks the likeliest. A specialist needs to confirm it.
- Whether remembering the chosen area in the visitor's browser needs consent or falls under an exemption in the rules on storing information on people's devices (regulation 6 of the Privacy and Electronic Communications Regulations 2003). The project has not checked this.
- Whether the owner has to pay the data protection fee.
- The contract terms with Render and Neon, and whether anyone outside the UK and European Economic Area can reach the data.
- A date to delete the accounts and every backup copy. "Until the demonstration ends" is too loose.

# Part B: if a force used its own records

## When an assessment is required

Section 64 of the Data Protection Act 2018 requires one before the processing starts, where a type of processing "is likely to result in a high risk to the rights and freedoms of individuals". The force decides, taking into account the nature, scope, context and purposes of the processing.

The project's view is that a force would be wise to do one either way. The method is new to it, and forecasts of crime by area are contested.

## What the assessment must include

Section 64(3) lists four things. This table shows what the draft can offer and what is missing.

| Section 64(3) asks for | What this draft has | What only the force can add |
|---|---|---|
| (a) A general description of the processing | The method, inputs and outputs | Which records, systems, staff and suppliers |
| (b) An assessment of the risks to data subjects | A first list of risks, below | How likely and severe each is in practice |
| (c) The measures to address those risks | Measures already built, and suggestions | Which it adopts, who owns them, and by when |
| (d) Safeguards and security, and showing compliance | Notes on the demonstration's security | Its own security assessment and records |

In R (Bridges) v Chief Constable of South Wales Police [2020] EWCA Civ 1058, the Court of Appeal found that a force's assessment failed to meet section 64(3)(b) and (c). The assessment had proceeded on the basis that the right to private life (Article 8) was not infringed. The court disagreed, because too much was left to officers' discretion over who was put on a watchlist and where the cameras were used. So the assessment had not properly dealt with the risks to people's rights, or the measures needed. That case was about live facial recognition. The project's own reading is that a force should assess Article 8 openly, and write down who may act on a flagged square, where and for what.

## Necessity: the hardest question

Under section 35 of the Act, law enforcement processing must be lawful and fair. It must be based on law, and either the person has consented or the processing is necessary for a task carried out for that purpose.

The test is stricter for sensitive processing, which covers data revealing things such as racial or ethnic origin or religious belief, and data on health, sex life or sexual orientation. Records of hate crime or sexual offences could include it. Unless the person has consented, that processing must be strictly necessary and meet a condition in Schedule 8. Either way, the force needs an appropriate policy document (section 42). The simplest course is to leave those details out.

The project's own results make necessity harder to argue for the model:

- Over 48 months, the 12-month average caught 68.2% of incidents in its top 41 squares. The model caught 68.6%. By the rule fixed beforehand, that is a tie.
- Both used only published data, in which police had already moved each location to a nearby map point.

So a force would need to say what its own records add. If published data and a simple average give the same answer, that is the less intrusive choice.

## Risks

The ratings are the project's first guesses, for the force to replace.

| Risk | Who is affected | First rating | Already in place | Still needed |
|---|---|---|---|---|
| A flagged square is used as a reason to stop or search someone | Residents, visitors | High | The site says this must never happen | A written rule, training, and checks on stops in flagged areas |
| Patrols follow the map, record more there, and the next map repeats it | Residents of flagged areas | High | Drugs and weapons left out of every forecast | A way to track patrol time, and a comparison with reports made by the public |
| False alarms fall more on deprived areas: 40% of the average's flags, against 25% in the least deprived, November 2025 to October 2026 | Residents of those areas | High | Published on the Results page | A decision on what difference is acceptable, and who decides |
| Low counts identify a victim, more so with exact locations | Victims, witnesses | Medium | Published locations only, in 250 m squares | Hiding low counts, and leaving out sensitive offences |
| The data is later used to score people | Anyone in the records | Medium | No personal fields in the data or model | A purpose limit written into policy, with approval needed for any change |
| People trust the number too much | Everyone | Medium | Likely ranges, and the average shown beside the model | Training, and a named person who can overrule it |
| Records are wrong or out of date | Victims, suspects | Medium | Data quality report | The force's own data quality checks |
| Someone gains access who shouldn't | People in the records, staff | Medium | Roles checked by the server, hashed passwords, a change record | Independent security testing, and hosting approved for police data |

The demonstration must not be used to hold police records. It runs on free public hosting and has had no independent security test.

## Asking the regulator

Under section 65, the controller must consult the Information Commission first if the assessment shows the processing "would result in a high risk to the rights and freedoms of individuals (in the absence of measures to mitigate the risk)". The data protection officer needs to decide whether this applies. The Commission took over the Information Commissioner's functions on 30 September 2026.

## Other things to line up

- The Home Office said in November 2026 that it "expects all Chief Constables to complete the registry", meaning a national registry of police AI, "once it is launched". Check whether it has launched and whether this would count.
- The National Police Chiefs' Council has a Covenant for Using Artificial Intelligence in Policing, and the College of Policing has guidance on data-driven technologies.
- Consultation with residents of the areas most often flagged. None has been done.
- Retention periods, and what happens to old forecasts.

# Questions for the reviewer

1. Is Part A right that the published counts are not personal data in the project's hands?
2. Would the force treat a version built only on open data as needing an assessment?
3. Which risk is missing?
4. Does the draft equality assessment cover fairness well enough, or does more belong here?

# Sign-off

| Role | Name | Decision | Date |
|---|---|---|---|
| Project owner | | | |
| Data protection officer | | | |
| Senior responsible officer | | | |

Leave this blank until someone with authority has reviewed the document.

# Sources

- [Data Protection Act 2018, section 64](https://www.legislation.gov.uk/ukpga/2018/12/section/64), [section 65](https://www.legislation.gov.uk/ukpga/2018/12/section/65), [section 35](https://www.legislation.gov.uk/ukpga/2018/12/section/35), [section 42](https://www.legislation.gov.uk/ukpga/2018/12/section/42) and [Schedule 8](https://www.legislation.gov.uk/ukpga/2018/12/schedule/8). Read on legislation.gov.uk on 27 December 2026.
- [R (Bridges) v Chief Constable of South Wales Police [2020] EWCA Civ 1058](https://www.judiciary.uk/wp-content/uploads/2020/08/R-Bridges-v-CC-South-Wales-ors-Judgment-1.pdf), paragraphs 91 and 152 to 154. Read directly.
- [About data.police.uk](https://data.police.uk/about/). Read directly.
- [Home Office factsheet on police use of AI](https://www.gov.uk/government/publications/police-use-of-artificial-intelligence-ai-factsheet/police-use-of-artificial-intelligence-ai-factsheet-accessible), updated 5 November 2026. Read directly.
- [NPCC Covenant](https://science.police.uk/delivery/resources/covenant-for-using-artificial-intelligence-ai-in-policing/) and [College of Policing guidance](https://www.college.police.uk/app/data-driven-technologies). Seen as search extracts only. Check the live pages.
- The regulator's [guidance on assessments for law enforcement](https://ico.org.uk/for-organisations/law-enforcement/guide-to-le-processing/accountability-and-governance/data-protection-impact-assessments). Its site refused automated reading, so this draft has not been checked against it.
- Project figures: `reports/improve_results.md` and `reports/model_results.md`.
