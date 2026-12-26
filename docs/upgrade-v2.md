# DeskPilot v2.0 upgrade

Apply this patch on top of the v1.4 editorial UI and previous Gemini/MCP/intent fixes. Existing `.env`, PostgreSQL volumes, Chroma data, and captured live evaluation file are not overwritten. Make a clean Git checkpoint first.

1. Extract the ZIP into the existing project root, replacing the matching files (including hidden `.github`).
2. Leave the current `.env` unchanged for the first build. Run `docker compose up --build -d`.
3. Add the view to the existing database (fresh installs already include it):

   ```powershell
   Get-Content db/migrate_v2.sql -Raw | docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U deskpilot -d deskpilot
   ```

4. Run `docker compose exec -e RUN_LIVE_TESTS=1 app python -m pytest -q`. Expect 54 tests if all dependencies and integrations work; do not report that number as observed until the run succeeds. Run preflight and the live evaluator again. Run `python -m scripts.update_readme` to clean the previously captured report or after refreshing it.
5. In the browser test policy, authorized leave, an injection, ticket confirmation, the read-only ticket dashboard and real microphone playback. Check the inspector displays actual timing and route; blocked requests must show no completed MCP calls.
6. Optional: set `ENABLE_PIPER=1` and `TTS_PROVIDER=piper` in `.env`, rebuild, and test `docker compose exec app python -c "from deskpilot.voice import speak_with_engine; a,k,e=speak_with_engine('DeskPilot is ready.'); print(e,k,len(a))"`. Expect `piper`; if the download/build fails set both options back to `0` and `local` respectively and rebuild. If synthesis fails at runtime eSpeak automatically takes over.
7. Review `git diff` and `git status`, verify `.env` is ignored and not tracked, commit and push. CI will run in GitHub Actions, without API keys. Do not claim the CI is green until you see a successful run.

## Design and safety choices

The UI retains the v1.4 editorial colors, typography, and components. Inspector timings come from actual wall-clock node execution, not estimated values, and exclude STT/TTS. A read-only DB view provides the dashboard with only E102 records; direct unrestricted SQL remains disallowed. The new dashboard does not expose a write action. No new paid API is used. Piper is opt-in because neural runtime dependencies and a voice model download could otherwise break the known-good build. The public repo should not include credentials, audio recordings or downloaded voice models.

## Validation at patch creation

Python compilation and the dependency-available pytest subset succeeded (35 passed, 6 skipped, including one skipped graph module). Docker, LangGraph, PostgreSQL/MCP and the Piper model were not available in the patch-generation environment. Live v2, CI, browser rendering and microphone verification remain pending. The 40/40 and 10/10 figures in README are the prior developer-reported v1.3 runs, not new v2 results.
