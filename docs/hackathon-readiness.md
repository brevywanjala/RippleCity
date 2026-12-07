# Submission update ? November 18, 2026

The current [contest page](https://relate.devpost.com/) requests a **1?2 minute demo video**, a public GitHub repo with topic `relate`, working Relate integration, and an inspectable persistent store (included in the repo or shown in the demo). Earlier three-minute/video-or-demo guidance below is superseded. The guided judge flow and inspection checklist are documented in [judging-guide.md](judging-guide.md). Public publication, recording and a clean-checkout setup check remain outstanding.

# Relate Hackathon research and submission readiness

Research checked November 13, 2026. The Devpost contest page lists a December 11, 2026, 6:00 PM PST deadline and describes the challenge as demonstrating how connected data helps agents, apps, or people use important relationships. It lists judging weights of Creativity 10, Relate and connected context 30, Functionality and completeness 25, Usefulness 20, and Documentation and reproducibility 15. The page calls for meaningful use of Relate, a public GitHub repository, setup instructions, and a demo video up to three minutes or a working demo.

The linked official-rules page currently contains unresolved editorial placeholders, including bracketed sponsor/platform details, the contest end time, team-count wording, AI-use language, winner selection, and prize/legal terms. It also describes judging criteria as equally weighted, which conflicts with the contest landing page's weighted criteria. Treat the landing-page weights as current published guidance and confirm final rules with the organizer before submission.

## Eligibility and timeline checks

- The rules page says projects must be new and started on or after November 11, 2026, use Relate meaningfully, and be original work. Confirm the project's start date and disclose reused code/assets as required; this repository's available filesystem history does not prove when work began.
- The page describes eligibility as at least the legal age of majority and says standard territory exceptions apply. The exact exclusions should be checked in the final rules for the participant's location.
- Devpost lists submissions from November 11 at 6:00 PM PST through December 11 at 6:00 PM PST; the event schedule lists judging December 11–16 PST and winner announcement December 17 PST. Devpost says its displayed time is the official deadline.

## Relate integration

RippleCity uses Relate's embedded Python package (`pip install relate-db`, imported as `relate`) and runs parameterized Cypher over a persistent local store. The graph provides directed power, water, backup, service, and transport dependencies used by inspection, cascade simulation, plan evaluation, and investigation evidence. A flat-data ablation removes all edges and changes the scenario outcome; the measured result is documented in [`validation-report.md`](validation-report.md).

The Python package's PyPI project page identifies `relate-db` as the install distribution and documents the `relate.connect()` embedded Python API. The upstream repository describes Relate as an experimental Neo4j Labs project; its capabilities and Cypher support can change, so pin the tested package version and verify the supported subset against the release used for submission.

## Remaining submission checklist

- Publish this project in a public GitHub repository and add the final requested topic tag.
- Confirm the final rules, eligibility, team details, and required disclosures with the official contest page/organizer.
- Capture an original demo (target 2–3 minutes): graph overview, `SUB-04` failure simulation, timeline, the pivotal edge mutation, and recovery-plan comparison.
- Include the project, Relate, third-party library, synthetic-data, and AI-assisted-development disclosures in the Devpost entry.
- Test the setup from a clean checkout and record the exact Python/Node versions and commands used.

## Sources

- [Relate by Neo4j Hackathon page and judging criteria](https://relate.devpost.com/)
- [Official rules (currently includes unresolved draft placeholders)](https://relate.devpost.com/rules)
- [Devpost schedule](https://relate.devpost.com/details/dates)
- [Relate upstream repository and Python installation/API guide](https://github.com/relatedb/relate)
- [Relate Python distribution on PyPI](https://pypi.org/project/relate-db/)
