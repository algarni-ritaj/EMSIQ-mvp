# Safety and privacy

How each promise in the EMSIQ proposal is shown in the prototype.

| Promise | In the prototype |
|---|---|
| Role-based permissions | Paramedic, hospital ED and supervisor roles. Each API route checks the role. Paramedics only see their own cases. Each ED only sees handovers sent to it |
| Emergency justification | No lookup without a reason (unconscious, cannot communicate, confused, patient agreed) |
| Minimum necessary access | Only allergies, medicines, conditions, procedures, devices and blood type are kept. Address, employer, lab results and other fields are dropped before anything is stored (tested) |
| Identity check | Records stay hidden until the paramedic confirms the name, age and sex. "Not this patient" discards the records. If providers disagree on identity, the match is blocked |
| Never delay care | "Start care now" opens a case with no lookup. Records can be found later in the same case |
| Network failure | Offline providers are named. If the app loses its connection, it says "Continue standard care. Records are unavailable." |
| Source and date on every item | Each allergy, medicine, condition and procedure shows its provider and date |
| Never show old data as current | Records over 12 months old are labelled "Old record". Unavailable providers are named, with a warning not to assume there are no allergies |
| Conflicts shown, not hidden | When providers disagree (for example on a warfarin dose), both versions are shown |
| Decisions stay with the paramedic | Alerts say "Consider…", never "Give…". A medicine with a critical alert needs "I have reviewed this" before it is recorded, and it is flagged as an override |
| Audit logs | Every lookup, identity decision, vital-signs entry, medicine check, medicine given, override, handover, receipt and closure |
| Post-event review | The supervisor reviews each case and marks it "Access appropriate" or "Needs follow-up" |
| Access ends | Closing a case removes the paramedic's access to the record |
| AI limits | AI never creates alerts. It may only reword the overview, and a fact guard rejects any new number, new medicine, instruction or dropped allergy |

## Not in the prototype (needed for real use)

- Real sign-in (national SSO) and device management
- Encryption at rest, key management and hosting inside Saudi Arabia
- Data-sharing agreements and compliance with the Personal Data Protection Law (PDPL)
- Clinical governance sign-off of every rule
- Penetration testing and an incident response plan
