# Call disconnects immediately – what to check

`main.py` is not in this repo (it runs from your deployment). When calls drop right away, check the following in **your** `main.py` and config.

## 1. Gemini connection / setup

- **Auth:** If `GEMINI_API_KEY` or Google Application Default Credentials are missing or invalid, the WebSocket to Gemini can close quickly. Check `gemini_live.py` `connect()` and token generation.
- **setupComplete:** After sending setup, the code waits for `setupComplete` (see `gemini_live.py` ~193–205). If Gemini returns an error or never sends `setupComplete`, the session may be closed or fail. Check logs for:
  - `❌ Gemini setup timed out (10s)`
  - `❌ Gemini setup error: ...`
  - `⚠️ Gemini first message was NOT setupComplete`

## 2. main.py flow (your code)

- **Session lifecycle:** Ensure you don’t close the Gemini session or the telephony WebSocket right after connect (e.g. no early `return` or `await session.close()` in the connection path).
- **Exceptions:** If an unhandled exception is raised right after a call connects (e.g. when fetching agent config, building prompt, or starting the Gemini session), the `finally` or error path may close the connection. Add try/except and log the traceback.
- **Reader task:** If the “Gemini reader” task exits immediately (e.g. due to missing config or a bad first message), the rest of the pipeline may treat the call as done and disconnect. Check the reader loop and any “reader exited” logs.

## 3. Config / environment

- **ADMIN_API_BASE:** If telephony needs agent config from the Admin UI, a wrong or unreachable URL can cause failures at startup and disconnect. Verify `config.py` / env and that `fetch_agent_config(agent_slug)` succeeds.
- **Agent slug:** If the incoming call doesn’t map to a valid agent (e.g. wrong `custom_parameters.agent` or missing slug), your code might exit or close the session. Log the resolved agent and config.

## 4. Restart telephony

After code or env changes, restart so the new code and env are loaded:

```bash
cd /opt/rxoneadminui/telephony
chmod +x restart_telephony.sh
./restart_telephony.sh
```

Then watch logs:

```bash
tail -f /opt/rxoneadminui/telephony/logs/telephony.log
```

Place `main.py` in `telephony/` (or fix the path inside `restart_telephony.sh`) so the script can start it.
