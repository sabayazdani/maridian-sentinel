# Contributors

Maridian was built in five days during the TMLS Agentic Hackathon 2026 in Toronto by a team of five.

## The team

| Name | Role | Owned | LinkedIn |
|---|---|---|---|
| **Mahyar Jaberi** | Infrastructure Lead · Coordinator | Repo, deploy pipelines (Vercel + Railway), API contract, integration glue, scope discipline | [in/mahyar-jaberi](https://www.linkedin.com/in/mahyar-jaberi/) |
| **Bahar Oveis Gharan** | Data Lead · Pitch Lead | SQLite schema, seed data, data access layer, distributor portal, demo script, Friday pitch | [in/bahar-oveis-gharan](https://www.linkedin.com/in/bahar-oveis-gharan-01a198234/) |
| **Saba Yazdani** | Backend Engineer | Tool layer (12 typed tools), production API endpoints, fixture-mode replay | [in/saba-yazdani](https://www.linkedin.com/in/saba-yazdani/) |
| **Elham Razi** | Agent Engineer | Anthropic SDK tool-use runtime, 6 specialist agents (Triage · Options · Scorer · Decision · Batch Tracker · Recovery Planner), orchestrator, SSE streaming | [in/elham-razi](https://www.linkedin.com/in/elham-razi-536a5b14a/) |
| **Matin Mehrabani** | Frontend Engineer | Next.js web app, reasoning stream component, Maridian operator UI, distributor portal wire-up | &mdash; |

## How it came together

- **Mon:** scaffold, deploy pipelines, API contract, first agent runtime
- **Tue:** schema + seed, all 12 tools, Triage agent + decision card UI
- **Wed:** full agent loop (Options + Scorer + Decision + Orchestrator + SSE), reasoning stream, deploy crisis + Railway hotfix
- **Thu:** Maridian UI redesign, distributor portal, breach-path verification, submission
- **Fri:** live demo at TMLS 2026, judges' panel, FGF Brands sponsor reception

47 tasks shipped across 5 epics. 25+ pull requests, all peer-reviewed. Architectural decisions documented in [BACKLOG.md](./docs/internal/BACKLOG.md). Daily ownership tracked in [TEAM.md](./docs/internal/TEAM.md).

## Process notes

We worked in public — every change went through a branch + PR even when the team was the only one looking. The full sprint backlog, daily ownership grid, status snapshots, and post-mortems are preserved in `docs/internal/` for anyone curious about how five engineers ship a real product in five days.

## Acknowledgments

- **[FGF Brands](https://fgfbrands.com)** — sponsor partner, operational context, customer-spec data structure
- **[TMLS](https://www.torontomachinelearning.com/)** — for hosting the hackathon and the judge panel
- **[Anthropic](https://www.anthropic.com)** — Claude API powering the agent reasoning
- **[Vercel](https://vercel.com)** and **[Railway](https://railway.app)** — deploy infrastructure that held up under demo pressure
