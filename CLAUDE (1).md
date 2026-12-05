# Instructions for Claude Code

- Read `BRIEF.md` fully before doing anything. This repo is **Sample 3 only**: a Streamlit dashboard that reads live data from the separate sample 1 repo (YashL-495107/e-commerce-scraper).
- **Always read `PROGRESS.md` at the start of a session** (create it if it doesn't exist). Update it after every completed step with three sections:
  - **Done:** the steps completed so far.
  - **Decisions:** each decision made, with a one-line reason.
  - **Next:** the next step.

  Each session starts with no memory, so this file is how we keep continuity.
- **Stop and wait for my OK:**
  - after the plan;
  - before the deploy steps;
  - before any optional extras.
- Build in small working steps. Run tests before each commit. Commit with clear messages.
- **Never present simulated data as real.** Every simulated view carries a visible label.
- Never modify the sample 1 repo from here. If sample 1 needs a change, write me the exact request to paste into its own session.
- If a network request fails because of sandbox restrictions, tell me the exact domain. Don't work around it or fake data.
- Local run instructions must work on **Windows PowerShell**. Code must also run on Linux (Streamlit Cloud, GitHub Actions).
- I'm a student: explain non-obvious decisions briefly, without lecturing.
- Before each PR, merge `origin/main` into your branch first.
