# School services in SECOP II: how the classifier was measured

`panel.school_services` classifies SECOP II contracts (`jbjy-vk9h`, 5,741,111 rows) as school feeding, school
transport, school buildings, other school education, or none. A school service is a good or service for preschool,
primary or secondary schools and their pupils; higher education, the SENA, military, police and prison training
schools, sports and art "escuelas de formación", the ICFES and the ICBF are not.

## Candidates

A contract is a candidate when any of four signals marks it: the fixed phrases the earlier filter used, a wider
school vocabulary, an education-sector entity, or an education, catering, transport or school-supply UNSPSC code.
On top of that, 1% of the rest is drawn at random as a control, to measure what every signal misses. That gives
631,293 candidates, 51,615 of them control. The classifier marks 156,777 of them:

| Service | Contracts |
|---|---|
| Other school education | 97,421 |
| School buildings | 27,258 |
| School feeding | 26,109 |
| School transport | 5,989 |

## Labels

Agents labelled two stratified samples by reading each contract's object, without seeing the classifier's answer.
The strata are the signal that made a contract a candidate, crossed with the service the classifier gave. Every
estimate is weighted by stratum size.

- **Tuning sample:** 656 contracts. The rules were adjusted on it, so it is not used to report accuracy.
- **Validation sample:** 517 different contracts, labelled by other agents. These are the figures reported.

## Accuracy (validation sample, weighted)

| | Precision | Recall |
|---|---|---|
| Classifier | 84.2% (95% CI 78–91%) | 83.0% (95% CI 75–90%) |
| The earlier fixed phrases | 85.5% | 60.5% |

| Service | Precision | Recall |
|---|---|---|
| School feeding | 88.6% | 96.2% |
| School transport | 99.8% | 53.5% |
| School buildings | 50.6% | 68.8% |
| Other school education | 73.1% | 68.6% |

The intervals come from 1,000 bootstrap draws within strata. Among contracts that are school services and that
the classifier marks as such, it gives the labelled service 81.7% of the time.

## Weak points

- **School buildings:** half of what is marked is not for schools. The building vocabulary catches works of other
  entities that also mention pupils or a school.
- **School transport:** half of it is missed. Some objects describe it without the words "transporte escolar" or
  "estudiantes".
- **Label noise:** in the tuning sample, a few universities ("Institución Universitaria Colegio Mayor") and SENA
  courses were labelled as school education; the validation brief names them as not school.
- **Coverage:** SECOP I is not yet classified, because the SECOP Integrado download (`rpmr-utcd`) is still
  running. `SchoolServiceContracts` keeps the earlier keyword filter until then.
