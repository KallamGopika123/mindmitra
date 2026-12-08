# MindMitra Academic Demonstration Workflow

**Purpose:** Demonstrate the assessment application with fictional data only. This is not a clinical trial or a live Gemini voice demonstration.

## 1. Start a private local preview

Follow [Environment Setup Guide](ENVIRONMENT_SETUP_GUIDE.md). Bind the app to `127.0.0.1`, use an isolated temporary database, set public-demo mode, and keep voice disabled. Do not expose the Flask server through ngrok or another public tunnel.

At the first screen, point out that the preview is not private and must only receive fictional test answers.

## 2. Demonstrate English and Telugu assessment

1. Select English and begin the questionnaire using a fictional profile.
2. Show the safety question, age-dependent questionnaire selection, context questions, and result.
3. Use the language switch to show the equivalent Telugu interface and translated result.
4. Explain that scores are screening outputs, not diagnoses or treatment advice.

Do not claim the result is clinically validated. Use the tests for exact scoring cutoffs rather than presenting a made-up score interpretation.

## 3. Demonstrate crisis handling safely

Use the automated test suite and its synthetic test inputs to demonstrate crisis branches. Show that crisis guidance is local and does not require Gemini availability. Do not test this flow with a person in crisis or represent phrase matching as reliable crisis detection.

## 4. Demonstrate history and deletion

Use only a fresh temporary database and fictional check-ins. Show progress/history, then use the app's delete control and confirm saved check-ins are removed. Reminder data is separate; do not enter a real email address.

## 5. Explain the AI voice gate

In the public preview, the result page intentionally does not offer a working AI voice session. The first-page notice explains that voice is disabled. A real session requires verified adult eligibility, an eligible level-2 non-crisis result, consent, approved provider use, authenticated session ownership, a configured origin, HTTPS/WSS, and all server-side gates.

Tests that patch a fake age verifier or provider are **MOCKED** security tests only. They are not age verification, provider approval, or a successful AI connection. Do not change approval flags merely to make the button appear.

If a UI-only simulation is later added for a presentation, label every screen and response as **SIMULATED - NOT CONNECTED TO GEMINI** and keep it separate from the live provider path.

## 6. Close the demonstration

- Show the latest test command and distinguish the skipped live-provider case from passing tests.
- State that Gemini connectivity, actual English/Telugu audio quality, and pilot readiness have not been verified.
- Delete the fictional check-ins using the UI and stop the local server after the presentation.

See [Final Project Readiness Report](FINAL_PROJECT_READINESS_REPORT.md) for current blockers.
