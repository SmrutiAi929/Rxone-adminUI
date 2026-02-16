# RxOne webhook (SI endpoint)

Same **URL** and **Authorization** for all agents (e.g. GSDM, GIVA). Only **user_id** and **agent_id** differ per agent (set in Admin UI: RxOne User ID, RxOne Agent ID).

## Endpoint

- **URL:** `https://prod-us.rxone.app/api/fast/rova/webhook/save/interaction`
- **Method:** POST
- **Headers:**
  - `Content-Type: application/json`
  - `Authorization: Basic <token>` (same token for GSDM and GIVA)

## Admin UI configuration

For each voice agent (GSDM, GIVA, etc.):

1. **RxOne Endpoint URL:** `https://prod-us.rxone.app/api/fast/rova/webhook/save/interaction`
2. **Authorization Header:** `Basic cnhfdGVzdF9jNmFmYjY1MzdjMTQ6RlIvVjBJNFJpUk9ua05FVW90ald6OTJCaER2NzMzbVVhWldvTW5uMG5EZjR3alMvTzB0c1pvVDVZZ2xNS3J1Tldmd2JvNzFraHJEQ1pCV2NNejlPdlE9PQ==`
3. **RxOne User ID** / **RxOne Agent ID:** Set per agent (e.g. GSDM vs GIVA use different IDs).

Telephony fetches these from `GET /api/telephony/prompt/{slug}` and uses them when sending the SI payload after each call.

## Postman / curl

```bash
curl -X POST 'https://prod-us.rxone.app/api/fast/rova/webhook/save/interaction' \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Basic cnhfdGVzdF9jNmFmYjY1MzdjMTQ6RlIvVjBJNFJpUk9ua05FVW90ald6OTJCaER2NzMzbVVhWldvTW5uMG5EZjR3alMvTzB0c1pvVDVZZ2xNS3J1Tldmd2JvNzFraHJEQ1pCV2NNejlPdlE9PQ==' \
  -d '{"user_id":"...","agent_id":"...","caller_name":"Rahul Sharma",...}'
```

Replace `user_id` and `agent_id` with the values for the target agent (GSDM or GIVA).
