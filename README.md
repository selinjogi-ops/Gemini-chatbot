# Simple Gemini Chatbot with Redis

A minimal, production-structured student Q&A chatbot built with **FastAPI**, the official **`google-genai`** Python SDK, **Redis** (`redis-py`), and a plain **HTML/CSS/JavaScript** student interface.

The backend reads school-specific `.txt` files, checks Redis for cached answers, calls Google Gemini only on cache misses, stores the response in Redis with a configurable TTL, and returns a structured JSON response.

---

## Technologies & Pinned Packages

| Component | Package / Technology | Purpose |
|---|---|---|
| Backend Framework | `fastapi==0.166.0` | HTTP API (`POST /api/chat`, `/health`) and Swagger UI (`/docs`) |
| ASGI Server | `uvicorn[standard]==0.56.0` | Runs the FastAPI application |
| Gemini SDK | `google-genai==3.8.0` | Official Google Gen AI Python SDK (`client.aio.interactions.create`) |
| Cache Client | `redis==8.2.0` | Official maintained `redis-py` async client (`redis.asyncio`) |
| Configuration | `python-dotenv==1.2.4` | Loads `.env` environment variables on the server |
| Validation | `pydantic==2.14.4` | Request/response schemas and validation |
| Frontend | Plain HTML, CSS, JavaScript | Minimal student-only chatbot UI |
| Data Source | Plain `.txt` files | School-specific context stored under `backend/data/schools/` |

---

## Project Folder Structure

```text
gemini-chatbot/
├── backend/
│   ├── main.py                     # FastAPI app setup, CORS, lifespan wiring, /health
│   ├── config.py                   # Loads .env settings and model pricing table
│   ├── api/
│   │   └── chat.py                 # POST /api/chat endpoint and HTTP error mapping
│   ├── schemas/
│   │   └── chat.py                 # Pydantic request & response schemas
│   ├── services/
│   │   ├── ai_provider.py          # Provider-independent AIProvider & ResponseCache interfaces
│   │   ├── gemini_service.py       # Google Gemini implementation (google-genai SDK)
│   │   └── chat_service.py         # Orchestrates school loading, Redis caching, limits, AI calls, cost
│   ├── cache/
│   │   └── redis_cache.py          # Async Redis JSON cache with TTL & graceful fallback
│   └── data/
│       └── schools/
│           └── RPGS001.txt         # TEST DATA ONLY: Sample school data for RPGS (not verified)
├── frontend/
│   ├── index.html                  # Minimal student chatbot page (optional demo UI)
│   ├── style.css                   # Clean chat layout styles
│   └── script.js                   # Sends POST /api/chat and renders answers/errors
├── .env.example                    # Environment variable template
├── .gitignore                      # Ignores .env, caches, and .venv
├── requirements.txt                # Pinned Python dependencies
├── START_CHATBOT.bat               # Silent Windows launcher (backend :8001 + frontend :5500)
├── STOP_CHATBOT.bat                # Stops background chatbot Python processes
├── School Management Chatbot API.postman_collection.json  # Ready-to-import Postman collection
├── PHP_INTEGRATION.md              # PHP cURL integration, error handling & deployment guide
├── COST_ANALYSIS.md                # Token & cost breakdown (1 to 10,000 questions)
└── README.md                       # Project documentation
```

### Purpose of Each Python File

- **[backend/main.py](file:///d:/Selin/Selin/GJmain/gemini-chatbot/backend/main.py):** Creates the FastAPI app, configures CORS so the independent frontend can call it, initializes `GeminiService` and `RedisCache` on startup (`lifespan`), closes Redis on shutdown, and exposes `/health`.
- **[backend/config.py](file:///d:/Selin/Selin/GJmain/gemini-chatbot/backend/config.py):** Reads `.env` using `python-dotenv`, validates integers/floats, exposes `get_settings()`, and stores verified per-1M-token pricing in `MODEL_PRICING_PER_1M`.
- **[backend/schemas/chat.py](file:///d:/Selin/Selin/GJmain/gemini-chatbot/backend/schemas/chat.py):** Defines `ChatRequest` (validates `school_id` against `^[A-Za-z0-9_-]{1,32}$` to block path traversal and rejects blank text), `TokenUsage`, `EstimatedCost`, and `ChatResponse`.
- **[backend/api/chat.py](file:///d:/Selin/Selin/GJmain/gemini-chatbot/backend/api/chat.py):** Defines `POST /api/chat` and translates domain errors (`SchoolNotFoundError` → `404`, `AIProviderError` → `429`/`502`/`503`) into HTTP responses.
- **[backend/services/ai_provider.py](file:///d:/Selin/Selin/GJmain/gemini-chatbot/backend/services/ai_provider.py):** Defines the abstract `AIProvider` base class, `AIProviderResult`, `ResponseCache` protocol, and vendor-independent exceptions so another AI provider could be plugged in later without rewriting endpoints.
- **[backend/services/gemini_service.py](file:///d:/Selin/Selin/GJmain/gemini-chatbot/backend/services/gemini_service.py):** Calls `client.aio.interactions.create(...)` with strict `system_instruction` grounding, extracts `output_text` and actual `usage` metadata, and handles API/rate-limit/key errors safely without logging or returning `GEMINI_API_KEY`.
- **[backend/services/chat_service.py](file:///d:/Selin/Selin/GJmain/gemini-chatbot/backend/services/chat_service.py):** Loads `<school_id>.txt`, computes its SHA-256 content prefix, checks Redis first, calls `AIProvider` on cache miss, computes estimated USD/INR cost from actual token counts, and stores the response in Redis.
- **[backend/cache/redis_cache.py](file:///d:/Selin/Selin/GJmain/gemini-chatbot/backend/cache/redis_cache.py):** Async Redis wrapper storing JSON strings with `SETEX` (`CACHE_TTL_SECONDS`) and catching `RedisError`/`OSError` so Redis downtime falls back gracefully to Gemini.

---

## How the Chatbot Works (Request Flow)

```text
Student UI (frontend/script.js)
   │  POST /api/chat  { school_id, user_id, question }
   ▼
FastAPI Endpoint (backend/api/chat.py)
   ▼
ChatService (backend/services/chat_service.py)
   ├─► Read backend/data/schools/<school_id>.txt + SHA-256 prefix
   ├─► Build key: chat:{school_id}:{model}:{content_hash}:{question_hash}
   ├─► RedisCache.get(key)
   │       ├─ HIT  ──► Return cached answer ($0.00 new cost, 0 Gemini calls)
   │       └─ MISS ──► GeminiService.generate_answer(...)
   │                       └─► google-genai client.aio.interactions.create(...)
   │                   ──► Compute cost from actual usage metadata
   │                   ──► RedisCache.set(key, json_payload, CACHE_TTL_SECONDS)
   ▼
Structured JSON Response ──► Student UI displays answer
```

---

## Gemini Integration Details

- **SDK & Method:** Uses `google-genai==3.8.0` via `client.aio.interactions.create(...)` (`store=False`).
- **Default Model:** `gemini-3.5-flash-lite` (configurable via `GEMINI_MODEL`).
- **Grounding, Language & Fallback Instruction:** Passes a `system_instruction` instructing Gemini (`GJ Assistant`) to answer **only** from the provided school `.txt` context, reply in the student's language (for example, Malayalam if asked in Malayalam), return structured JSON (`answer` + up to 3 `follow_ups` grounded in the school `.txt` data), and respond with a standard offline contact fallback (`+91 ABC` / `support@gjinfotech.com`) when the answer is not in the school data.
- **Parameters:** Uses `generation_config={"max_output_tokens": 1024, "thinking_level": "minimal"}` (omits deprecated `temperature`, `top_p`, and `top_k`) and `response_format` JSON schema validation.

---

## Redis Caching Explained (With Example)

- **Cache Key:** `chat:{school_id}:{model}:{content_sha256[:12]}:{normalized_question_sha256[:16]}`
  - **School isolation:** Different `school_id` values always map to different keys.
  - **Shared across students in one school:** `user_id` is excluded from the key so `STU102` benefits from `STU101`'s cached answer.
  - **Automatic invalidation on `.txt` edits:** Changing `RPGS001.txt` changes `{content_sha256[:12]}`, immediately bypassing stale cached entries.
- **Stored JSON Value Example:**
  ```json
  {
    "answer": "The school's motto is \"We build the citizens of tomorrow.\"",
    "provider": "gemini",
    "model": "gemini-3.5-flash-lite",
    "usage": {
      "input_tokens": 752,
      "output_tokens": 64,
      "thought_tokens": 0,
      "cached_tokens": 0,
      "total_tokens": 816
    },
    "cached_at": "2026-12-09T09:24:02.279131+00:00"
  }
  ```

### Cache MISS vs. Cache HIT

1. **First request (`STU101` asks `"What is the school's motto?"`):**
   - Redis returns `nil` → **Cache MISS** (`Redis CACHE MISS key=chat:RPGS001:...`).
   - Backend calls Gemini, calculates cost, writes JSON to Redis with `SETEX` (`TTL = 3600s`), and returns `"cache_status": "MISS"` with `usage` and `estimated_cost`.
2. **Second identical request (`STU102` asks `"What is the school's motto?"`):**
   - Redis returns stored JSON → **Cache HIT** (`Redis CACHE HIT key=chat:RPGS001:...`).
   - **No Gemini API call is made.** Returns `"cache_status": "HIT"`, `"usage": null`, `"cached_original_usage": {...}`, and `"estimated_cost": {"usd": 0.0, "inr": 0.0, ...}`.

---

## Request & Response Payload Structures

### Request (`POST /api/chat`)

```json
{
  "school_id": "RPGS001",
  "user_id": "STU101",
  "question": "What is the school's motto?"
}
```

### Response (Cache `MISS`)

```json
{
  "request_id": "req_dc228873830c",
  "school_id": "RPGS001",
  "question": "What is the school's motto?",
  "answer": "The school's motto is \"We build the citizens of tomorrow.\"",
  "follow_ups": [
    "When was the school founded?",
    "Where is the school located?",
    "What activities are encouraged at the school?"
  ],
  "provider": "gemini",
  "model": "gemini-3.5-flash-lite",
  "cache_status": "MISS",
  "usage": {
    "input_tokens": 752,
    "output_tokens": 64,
    "thought_tokens": 0,
    "cached_tokens": 0,
    "total_tokens": 816
  },
  "cached_original_usage": null,
  "estimated_cost": {
    "usd": 0.0003856,
    "inr": 0.035687,
    "usd_to_inr_rate": 92.55,
    "pricing_tier": "paid_standard"
  }
}
```

### Response (Cache `HIT`)

```json
{
  "request_id": "req_d7ca52bfa0ad",
  "school_id": "RPGS001",
  "question": "What is the school's motto?",
  "answer": "The school's motto is \"We build the citizens of tomorrow.\"",
  "follow_ups": [
    "When was the school founded?",
    "Where is the school located?",
    "What activities are encouraged at the school?"
  ],
  "provider": "gemini",
  "model": "gemini-3.5-flash-lite",
  "cache_status": "HIT",
  "usage": null,
  "cached_original_usage": {
    "input_tokens": 752,
    "output_tokens": 64,
    "thought_tokens": 0,
    "cached_tokens": 0,
    "total_tokens": 816
  },
  "estimated_cost": {
    "usd": 0.0,
    "inr": 0.0,
    "usd_to_inr_rate": 92.55,
    "pricing_tier": "paid_standard"
  }
}
```

---

## Environment Configuration

Copy `.env.example` to `.env` and fill in your server-side key:

```env
GEMINI_API_KEY=your_actual_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_MAX_OUTPUT_TOKENS=1024
REDIS_URL=redis://127.0.0.1:6379/0
CACHE_TTL_SECONDS=3600
USD_TO_INR_RATE=92.55
GEMINI_PRICING_TIER=paid_standard
CHAT_LIMIT_MAX_MESSAGES=20
CHAT_LIMIT_WINDOW_SECONDS=3600
```

Never commit `.env` or expose `GEMINI_API_KEY` in `frontend/script.js`.

---

## Installation & Running Locally

### 1. Create Python 3.12 virtual environment & install dependencies

*(Recommended: **Python 3.12**)*

```bat
cd /d D:\Selin\Selin\GJmain\gemini-chatbot
py -3.12 -m venv .venv
.venv\Scripts\activate
copy .env.example .env
python -m pip install -r requirements.txt
```

Edit `.env` and set your real `GEMINI_API_KEY`.

### 2. Start Redis

Ensure Redis is running on `127.0.0.1:6379` (for example via local Redis service, WSL, or Docker):

```bat
docker run -d --name chatbot-redis -p 127.0.0.1:6379:6379 redis:7-alpine
```

### 3. Start the FastAPI backend

```bat
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
```

- Health check: `http://127.0.0.1:8001/health`
- Swagger UI: `http://127.0.0.1:8001/docs`
- OpenAPI JSON: `http://127.0.0.1:8001/openapi.json`

On Windows, you can also double-click `START_CHATBOT.bat` to launch both the backend (`8001`) and demo frontend (`5500`) silently in the background via `pythonw.exe`, and double-click `STOP_CHATBOT.bat` to stop them.

> **Redis Fallback Behavior:** If Redis is not running on `127.0.0.1:6379`, the backend does not fail—it logs a warning, skips caching (`cache_status: "MISS"`), calls Gemini directly, and uses an in-memory per-user chat rate limiter (`CHAT_LIMIT_MAX_MESSAGES=20` per `3600`s). Enable Redis in shared/production environments so repeated questions return cached answers at `$0.00` extra Gemini cost.

### 4. Access the Student Chatbot UI

Serve the `frontend/` folder on port `5500` (in a second terminal):

```bat
cd /d D:\Selin\Selin\GJmain\gemini-chatbot
.venv\Scripts\python.exe -m http.server 5500 --directory frontend
```

Open `http://127.0.0.1:5500` in your browser.

---

## Testing the API with `curl`

1. **First request (Cache MISS):**
   ```bat
   curl -s -X POST http://127.0.0.1:8001/api/chat -H "Content-Type: application/json" -d "{\"school_id\":\"RPGS001\",\"user_id\":\"STU101\",\"question\":\"What is the school's motto?\"}"
   ```
2. **Second identical request (Cache HIT when Redis runs):**
   ```bat
   curl -s -X POST http://127.0.0.1:8001/api/chat -H "Content-Type: application/json" -d "{\"school_id\":\"RPGS001\",\"user_id\":\"STU102\",\"question\":\"What is the school's motto?\"}"
   ```
3. **Out-of-scope question (not in `RPGS001.txt`):**
   ```bat
   curl -s -X POST http://127.0.0.1:8001/api/chat -H "Content-Type: application/json" -d "{\"school_id\":\"RPGS001\",\"user_id\":\"STU101\",\"question\":\"What are the school hostel fees?\"}"
   ```
4. **Missing school (`404`):**
   ```bat
   curl -i -X POST http://127.0.0.1:8001/api/chat -H "Content-Type: application/json" -d "{\"school_id\":\"UNKNOWN999\",\"user_id\":\"STU101\",\"question\":\"Hello?\"}"
   ```

### HTTP Error Codes
- `404 Not Found`: Missing or empty school `.txt` file.
- `422 Unprocessable Entity`: Invalid `school_id` pattern or blank `user_id` / `question`.
- `429 Too Many Requests`: Student chat limit exceeded (`CHAT_LIMIT_MAX_MESSAGES`) or Gemini rate limit.
- `502 Bad Gateway`: Upstream Gemini API failure.
- `503 Service Unavailable`: Missing or placeholder `GEMINI_API_KEY`.

---

## Testing with Postman

Import [School Management Chatbot API.postman_collection.json](./School%20Management%20Chatbot%20API.postman_collection.json) into Postman (**Import -> Files**). It includes `{{BASE_URL}}` (default `http://127.0.0.1:8001`), 8 pre-configured requests (`Health Check`, valid question, repeated question, different school, unknown school `404`, blank question `422`, invalid `school_id` `422`, invalid `user_id` `422`), example responses, and automated `pm.test(...)` assertions with zero API keys.

---

## PHP Team Integration & API Accessibility

See [PHP_INTEGRATION.md](./PHP_INTEGRATION.md) for the complete PHP cURL client, timeout/error handling, and deployment guide.

- **`http://127.0.0.1:8001` (Loopback):** Only reachable from the exact same PC running FastAPI. Another developer's PHP server cannot reach your `127.0.0.1`.
- **LAN IP (`http://<YOUR_LAN_IP>:8001`):** Reachable on the same office Wi-Fi/LAN when started with `--host 0.0.0.0` and allowed through Windows Firewall.
- **Deployed Server URL (`https://...`):** Required for production PHP hosting alongside a running Redis instance and restricted `allow_origins` in `backend/main.py`.

---

## Cost Calculation Summary

Using `gemini-3.5-flash-lite` Paid Tier Standard (**\$0.30 / 1M input tokens**, **\$2.50 / 1M output tokens**) at **`1 USD = ₹92.55`**:

$$\text{Cost (USD)} = \frac{(\text{Input Tokens} \times 0.30) + (\text{Output Tokens} \times 2.50)}{1{,}000{,}000}$$

For **100 Normal Q&A requests** (assumed `1,200` input + `200` output tokens each):
- **Without Redis caching:** `\$0.0860` (`₹7.96`)
- **With Redis caching (assumed 60% hit rate):** `\$0.0344` (`₹3.18`)

See [COST_ANALYSIS.md](./COST_ANALYSIS.md) for Short, Normal, and Long-Context scenarios across 1 to 10,000 questions.
