# PHP Integration & Windows Setup Guide — School Management Chatbot API

This guide is for the **PHP development team** running the FastAPI + Google Gemini + Redis chatbot backend on Windows laptops and integrating it with the school PHP website.

The Python backend is completely independent of any HTML/JS UI. Your PHP backend only sends server-side HTTP JSON requests to `POST /api/chat` and displays the returned answer in your own website interface.

---

## 1. Software & Python Package Requirements

### Required Software (PHP Developer Windows Laptop)

| Software | Purpose | Required or Optional |
|---|---|---|
| **Python 3.12** *(recommended)* | Runs the FastAPI backend (`py -3.12`) | **Required** |
| **Git for Windows** | Clones the GitHub repository | **Required** |
| **PHP 7.4+ or PHP 8.x** (`ext-curl`, `ext-json`) | Runs your school website and calls the API | **Required** (PHP app) |
| **Redis Server** | Stores cached answers across repeated questions | **Optional** locally (graceful fallback), **Recommended** for production |
| **Postman** | Tests API endpoints using the included collection | **Recommended** for testing |

> **Important:** Installing the Python `redis` package (`pip install -r requirements.txt`) only installs the **Python client library**—it does **not** install or start the Redis server software.

### Python Packages (`requirements.txt`, tested on Python 3.12.10)

| Package | Pinned Version | Purpose |
|---|---|---|
| `fastapi` | `0.166.0` | Web API framework serving `/api/chat`, `/health`, `/docs`, and `/openapi.json` |
| `uvicorn[standard]` | `0.56.0` | ASGI server that runs `backend.main:app` |
| `google-genai` | `3.8.0` | Official Google Gen AI Python SDK (`client.aio.interactions.create`) |
| `redis` | `8.2.0` | Async Python client (`redis.asyncio`) connecting to Redis |
| `python-dotenv` | `1.2.4` | Reads `.env` variables safely on the Python server |
| `pydantic` | `2.14.4` | Validates request payloads (`ChatRequest`) and response models (`ChatResponse`) |

---

## 2. Step-by-Step Windows Command Prompt Setup (For Beginners)

Follow these 17 steps in order using **Windows Command Prompt (`cmd`)**:

### Step 1: Install Python 3.12
Download and install **Python 3.12** (64-bit) from [https://www.python.org/downloads/windows/](https://www.python.org/downloads/windows/).
During setup:
- Check **"Add python.exe to PATH"**.
- Keep the **"py launcher"** option checked.

Verify Python 3.12 works in Command Prompt:
```bat
py -3.12 --version
```
*(Should print `Python 3.12.x`.)*

### Step 2: Install Git
Download and install Git for Windows from [https://git-scm.com/downloads/win](https://git-scm.com/downloads/win) using default settings, then verify:
```bat
git --version
```

### Step 3: Clone the GitHub Repository
Navigate to where you keep projects and clone the repository:
```bat
git clone <YOUR_GITHUB_REPO_URL>
```
*(Downloads the project source files without `.env` or `.venv`.)*

### Step 4: Open the Project Folder
Enter the cloned folder:
```bat
cd gemini-chatbot
```
*(Makes the repository root your working directory so relative paths like `backend.main:app` and `requirements.txt` resolve properly.)*

### Step 5: Create the Python 3.12 Virtual Environment
```bat
py -3.12 -m venv .venv
```
*(Creates an isolated `.venv` folder with Python 3.12 so project packages do not conflict with other Python tools on your PC.)*

### Step 6: Activate the Virtual Environment
```bat
.venv\Scripts\activate
```
*(Switches your Command Prompt session to use `.venv`; your prompt will show `(.venv)` at the beginning.)*

### Step 7: Install All Dependencies
```bat
python -m pip install -r requirements.txt
```
*(Installs FastAPI, Uvicorn, Google GenAI SDK, Redis Python client, python-dotenv, and Pydantic at their pinned compatible versions.)*

### Step 8: Create `.env` from `.env.example`
```bat
copy .env.example .env
```
*(Creates your private local configuration file `.env` from the safe template `.env.example`.)*

### Step 9: Add Your Own Gemini API Key
Open `.env` in Notepad:
```bat
notepad .env
```
Replace `your_gemini_api_key_here` with your team's authorized Google Gemini API key:
```env
GEMINI_API_KEY=your_team_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_MAX_OUTPUT_TOKENS=1024
REDIS_URL=redis://127.0.0.1:6379/0
CACHE_TTL_SECONDS=3600
CHAT_LIMIT_MAX_MESSAGES=20
CHAT_LIMIT_WINDOW_SECONDS=3600
USD_TO_INR_RATE=92.55
GEMINI_PRICING_TIER=paid_standard
```
Save and close Notepad.

> **API Key Security Rules:**
> - `.env.example` contains placeholder values only.
> - `.env` is excluded by `.gitignore` and must **never** be committed to GitHub.
> - Only the Python backend reads `GEMINI_API_KEY`. Never place it in frontend JS, PHP HTML templates, or API responses.

### Step 10: Install and Start Redis (If Caching Is Required)
If you want response caching enabled locally, start a Redis server on `127.0.0.1:6379` (see [Section 6](#6-redis-caching-explained-and-windows-setup) for Docker, WSL, or native Windows options).
If Redis is not installed yet, you can skip this step for initial testing—the backend still works without Redis.

### Step 11: Start the FastAPI Backend
Keep your `(.venv)` terminal open in the project root and run:
```bat
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
```
*(Starts the FastAPI ASGI server listening locally on port `8001`.)*

### Step 12: Check Whether the Backend Is Running
Leave that Command Prompt window open. You should see output ending with:
`INFO:     Uvicorn running on http://127.0.0.1:8001 (Press CTRL+C to quit)`

### Step 13: Test the Health Endpoint
Open your browser (or a second terminal) and visit:
`http://127.0.0.1:8001/health`

Expected response (`200 OK`):
```json
{
  "status": "ok",
  "model": "gemini-3.5-flash-lite"
}
```

### Step 14: Open Swagger UI & OpenAPI Schema
- **Interactive Swagger UI:** `http://127.0.0.1:8001/docs`
- **OpenAPI JSON Schema:** `http://127.0.0.1:8001/openapi.json`

### Step 15: Import the Postman Collection
Open Postman -> **Import** -> select [School Management Chatbot API.postman_collection.json](./School%20Management%20Chatbot%20API.postman_collection.json) (details in [Section 8](#8-postman-testing-instructions)).

### Step 16: Send a Test Chatbot Request
Run request **2. Ask a Chatbot Question** in Postman (which sends `"question": "What is the school's motto?"` for `RPGS001`) or use `curl`:
```bat
curl -s -X POST http://127.0.0.1:8001/api/chat -H "Content-Type: application/json" -d "{\"school_id\":\"RPGS001\",\"user_id\":\"STU101\",\"question\":\"What is the school's motto?\"}"
```

### Step 17: Connect Your PHP Application
Use the PHP cURL helper in [Section 5](#5-complete-php-curl-example) inside your PHP controller/endpoint, pointing `$chatbotApiBaseUrl` to the running backend URL.

---

## 3. Sample School Data Notice (`TEST DATA` Only)

The file `backend/data/schools/RPGS001.txt` is explicitly marked as **TEST DATA**:
- `RPGS001` is a **sample school ID** for local testing and integration demos.
- Its content is for **testing only** and is **not verified or officially approved school information**.
- Before production deployment, each real school must provide its own approved knowledge file named `backend/data/schools/<school_id>.txt`.
- Changing a school `.txt` file automatically invalidates cached Redis entries for that school on the next request because the cache key hashes the file content.

---

## 4. Verified API Contract

### Endpoints

| Purpose | Method | Path | Local URL |
|---|---|---|---|
| Ask a school question | `POST` | `/api/chat` | `http://127.0.0.1:8001/api/chat` |
| Service health check | `GET` | `/health` | `http://127.0.0.1:8001/health` |
| Swagger UI docs | `GET` | `/docs` | `http://127.0.0.1:8001/docs` |
| OpenAPI JSON spec | `GET` | `/openapi.json` | `http://127.0.0.1:8001/openapi.json` |

### Request Headers (`POST /api/chat`)

```http
Content-Type: application/json
Accept: application/json
```

### Request JSON Structure (`ChatRequest`)

```json
{
  "school_id": "RPGS001",
  "user_id": "STU101",
  "question": "What is the school's motto?"
}
```

| Field | Type | Required | Rules & Role |
|---|---|---|---|
| `school_id` | `string` | Yes | `1–32` chars matching `^[A-Za-z0-9_-]{1,32}$`. Maps directly to `backend/data/schools/<school_id>.txt` and isolates cache keys per school. |
| `user_id` | `string` | Yes | `1–64` non-whitespace chars. Identifies the logged-in student for rate limiting (`CHAT_LIMIT_MAX_MESSAGES=20` per `3600`s). Excluded from cache keys so students in the same school share cached answers. |
| `question` | `string` | Yes | `1–2000` non-whitespace chars. The question forwarded to cache lookup and Gemini. |

### Observed Real Response Example (`200 OK`, Cache `MISS`)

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

### All Response Fields (`ChatResponse`)

| Field | Type | Description |
|---|---|---|
| `request_id` | `string` | Unique request identifier (`req_...`). |
| `school_id` | `string` | Echoed school ID. |
| `question` | `string` | Echoed question string. |
| `answer` | `string` | Grounded chatbot reply text to display in your PHP UI (or fallback contact message if not in `.txt` data). |
| `follow_ups` | `string[]` | Up to 3 short suggested follow-up questions grounded in the school `.txt` file (`[]` if none). |
| `provider` | `string` | AI provider (`"gemini"`). |
| `model` | `string` | Configured Gemini model name (e.g., `"gemini-3.5-flash-lite"`). |
| `cache_status` | `"HIT" \| "MISS"` | `"HIT"` when served from Redis; `"MISS"` when Gemini was called (or Redis is unavailable). |
| `usage` | `object \| null` | Actual token usage (`input_tokens`, `output_tokens`, `thought_tokens`, `cached_tokens`, `total_tokens`) on `MISS`, or `null` on `HIT`. |
| `cached_original_usage` | `object \| null` | Original token counts stored when cached (`null` on `MISS`; populated on `HIT`). |
| `estimated_cost` | `object \| null` | Estimated cost (`usd`, `inr`, `usd_to_inr_rate`, `pricing_tier`). `0.0` on cache `HIT`. |

### HTTP Status Codes & Error Formats

| Status Code | Cause | JSON Body Format |
|---|---|---|
| `200 OK` | Question answered (`HIT` or `MISS`) | `ChatResponse` object above |
| `404 Not Found` | Missing or empty `<school_id>.txt` file | `{"detail": "No data file found for school_id 'UNKNOWN999'."}` |
| `422 Unprocessable Entity` | Invalid `school_id`, blank `user_id`, blank `question`, or bad JSON | `{"detail": [{"loc": ["body", "question"], "msg": "...", "type": "..."}]}` |
| `429 Too Many Requests` | Student chat limit exceeded (`20` / `3600`s) or Gemini rate limit | `{"detail": "Chat limit reached (20 messages). Please try again later."}` |
| `502 Bad Gateway` | Upstream Gemini communication error | `{"detail": "Gemini API returned an upstream error."}` |
| `503 Service Unavailable` | Missing or invalid `GEMINI_API_KEY` on Python backend | `{"detail": "Gemini API key is missing or still set to a placeholder. Set GEMINI_API_KEY in .env."}` |

### How PHP -> FastAPI -> PHP UI Works

1. Student submits a message in your PHP school website chat box.
2. Your PHP backend reads the active `school_id` and logged-in `user_id` from your PHP session/database and encodes `{ school_id, user_id, question }` with `json_encode()`.
3. PHP sends an HTTP `POST` request with `Content-Type: application/json` to FastAPI (`/api/chat`).
4. FastAPI validates fields, enforces the per-student rate limit, reads `backend/data/schools/<school_id>.txt`, checks Redis cache, calls Gemini if needed, and returns JSON.
5. PHP parses the JSON (`json_decode($rawBody, true)`), escapes HTML safely (`htmlspecialchars`), and displays `data['answer']` and optional `data['follow_ups']` buttons in the website UI.

---

## 5. Complete PHP cURL Example

Requires PHP 7.4+ or PHP 8.x with `ext-curl` and `ext-json` enabled in `php.ini`:

```php
<?php
declare(strict_types=1);

/**
 * Call the FastAPI School Management Chatbot endpoint.
 *
 * @param string $baseUrl   Base URL of the Python backend (no trailing slash)
 * @param string $schoolId  School identifier matching backend/data/schools/<school_id>.txt
 * @param string $userId    Logged-in student/user identifier from your PHP session
 * @param string $question  Student's question text (1-2000 chars)
 * @return array{ok: bool, status: int, data: ?array, error: ?string}
 */
function askSchoolChatbot(string $baseUrl, string $schoolId, string $userId, string $question): array
{
    $endpoint = rtrim($baseUrl, '/') . '/api/chat';
    $payload = json_encode([
        'school_id' => trim($schoolId),
        'user_id'   => trim($userId),
        'question'  => trim($question),
    ], JSON_UNESCAPED_UNICODE);

    if ($payload === false) {
        return [
            'ok'     => false,
            'status' => 0,
            'data'   => null,
            'error'  => 'Failed to encode JSON request payload.',
        ];
    }

    $ch = curl_init($endpoint);
    curl_setopt_array($ch, [
        CURLOPT_POST           => true,
        CURLOPT_POSTFIELDS     => $payload,
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_CONNECTTIMEOUT => 5,   // seconds to establish TCP connection
        CURLOPT_TIMEOUT        => 60,  // seconds total (first/uncached Gemini calls may take several seconds)
        CURLOPT_HTTPHEADER     => [
            'Content-Type: application/json',
            'Accept: application/json',
        ],
    ]);

    $rawBody  = curl_exec($ch);
    $curlErr  = curl_error($ch);
    $httpCode = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    if ($rawBody === false) {
        return [
            'ok'     => false,
            'status' => 0,
            'data'   => null,
            'error'  => 'Chatbot service unreachable: ' . $curlErr,
        ];
    }

    $decoded = json_decode($rawBody, true);
    if (!is_array($decoded)) {
        return [
            'ok'     => false,
            'status' => $httpCode,
            'data'   => null,
            'error'  => 'Invalid JSON response received from chatbot API.',
        ];
    }

    if ($httpCode !== 200) {
        $errorMessage = 'Chatbot request failed.';
        if (isset($decoded['detail'])) {
            if (is_string($decoded['detail'])) {
                $errorMessage = $decoded['detail'];
            } elseif (is_array($decoded['detail']) && isset($decoded['detail'][0]['msg'])) {
                $errorMessage = (string) $decoded['detail'][0]['msg'];
            }
        }
        return [
            'ok'     => false,
            'status' => $httpCode,
            'data'   => $decoded,
            'error'  => $errorMessage,
        ];
    }

    return [
        'ok'     => true,
        'status' => 200,
        'data'   => $decoded,
        'error'  => null,
    ];
}

// --- Example usage inside your PHP page / controller ---
$chatbotApiBaseUrl = 'http://127.0.0.1:8001'; // Use LAN IP or deployed URL if PHP is on another PC/server
$schoolId          = 'RPGS001';               // Active school ID from PHP
$userId            = 'STU101';                // Logged-in student ID from PHP session
$question          = $_POST['question'] ?? "What is the school's motto?";

$result = askSchoolChatbot($chatbotApiBaseUrl, $schoolId, $userId, $question);

if ($result['ok']) {
    $answer    = $result['data']['answer'] ?? '';
    $followUps = $result['data']['follow_ups'] ?? [];

    echo '<div class="chatbot-answer">' . nl2br(htmlspecialchars($answer, ENT_QUOTES, 'UTF-8')) . '</div>';

    if (!empty($followUps)) {
        echo '<ul class="chatbot-followups">';
        foreach ($followUps as $suggestion) {
            echo '<li>' . htmlspecialchars((string) $suggestion, ENT_QUOTES, 'UTF-8') . '</li>';
        }
        echo '</ul>';
    }
} else {
    http_response_code($result['status'] > 0 ? $result['status'] : 502);
    echo '<div class="chatbot-error">' . htmlspecialchars((string) $result['error'], ENT_QUOTES, 'UTF-8') . '</div>';
}
```

---

## 6. Redis Caching Explained and Windows Setup

1. **What Redis does:** Redis is an in-memory store that saves each Gemini answer as JSON for `CACHE_TTL_SECONDS` (`3600` seconds = 1 hour by default) so identical questions do not pay for or wait on Gemini again.
2. **How Redis checks for cached answers:** FastAPI normalizes whitespace/casing in the question and builds a unique key:
   `chat:{school_id}:{model}:{content_sha256[:12]}:{normalized_question_sha256[:16]}`
   - Different schools never collide.
   - Editing `<school_id>.txt` changes `content_sha256[:12]`, invalidating stale answers automatically.
   - `user_id` is excluded from the cache key so multiple students at the same school reuse cached answers.
3. **Cache `MISS`:** Redis has no entry for that key -> FastAPI calls Gemini -> saves answer in Redis -> returns `"cache_status": "MISS"` with token usage and estimated cost.
4. **Cache `HIT`:** Redis already has that key -> FastAPI returns the saved JSON immediately **without calling Gemini** -> `"cache_status": "HIT"`, `"usage": null`, `"estimated_cost": {"usd": 0.0, "inr": 0.0, ...}`.
5. **What happens if Redis is unavailable:** The backend **does not crash**. It logs a warning, skips caching (`"cache_status": "MISS"`), calls Gemini directly, and uses an in-memory per-user chat rate limiter.
6. **Can the backend still work without Redis?** **Yes**—all endpoints continue working, just without cached responses across requests.
7. **How to install and start Redis on Windows:**
   Remember: `pip install redis` does **not** install the Redis server. Pick one option on Windows:
   - **Option A — Docker Desktop:**
     ```bat
     docker run -d --name chatbot-redis -p 127.0.0.1:6379:6379 redis:7-alpine
     ```
   - **Option B — WSL2 (Ubuntu on Windows):**
     ```bash
     sudo apt update && sudo apt install -y redis-server
     sudo service redis-server start
     redis-cli ping
     ```
   - **Option C — Native Windows Redis-compatible service:** Install **Memurai Developer** (Windows-native Redis-compatible server) listening on `127.0.0.1:6379`.
8. **How to verify Redis caching is actually working:**
   - First confirm Redis responds `PONG` (e.g., `redis-cli ping` or `docker exec chatbot-redis redis-cli ping`).
   - Send `POST /api/chat` twice with the same `school_id` and `question` (even different `user_id`).
   - Request 1 should show `"cache_status": "MISS"`.
   - Request 2 should return `"cache_status": "HIT"` with `"estimated_cost.usd": 0.0` and `"usage": null`.

---

## 7. Backend Startup & Office Network Access

### Standard Local Startup (PHP + FastAPI on the same laptop)
```bat
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
```
PHP connects to: `http://127.0.0.1:8001` (or `http://localhost:8001`).

### Office Network (LAN) Startup (PHP running on a different PC on the same office Wi-Fi/LAN)
1. Start Uvicorn listening on all network interfaces (`0.0.0.0`):
   ```bat
   python -m uvicorn backend.main:app --host 0.0.0.0 --port 8001
   ```
2. Find the backend laptop's LAN IPv4 address using `ipconfig` (for example `192.168.1.25`).
3. Allow inbound **TCP port `8001`** on the Windows Private Network Firewall if Windows blocks incoming connections.
4. On the PHP laptop, set `$chatbotApiBaseUrl = 'http://192.168.1.25:8001';`.

### Address Differences Explained

| Address | Meaning & Reachability |
|---|---|
| `127.0.0.1` | **IPv4 loopback.** Only reachable from software running on the **exact same PC**. If another computer's PHP code calls `127.0.0.1:8001`, it calls *itself*, not your Python backend. |
| `localhost` | **Local hostname** resolving to `127.0.0.1` (or `::1`). Same rule: only works on the exact same PC. |
| `0.0.0.0` | **Server bind wildcard.** Used only in `uvicorn --host 0.0.0.0` to tell FastAPI to accept connections on all network adapters of that PC. Clients never put `0.0.0.0` in a browser or PHP URL. |
| **LAN IP** (e.g. `192.168.1.25`) | Your computer's address on the local office router/switch. Other PCs on the same office LAN connect to `http://192.168.1.25:8001`. |

> **Security Warning:** Do **not** expose port `8001` to the public internet without HTTPS, restricting `allow_origins` in `backend/main.py` from `["*"]` to your school website domain, and adding service-to-service authentication or network firewall restrictions.

---

## 8. Postman Testing Instructions

Import [School Management Chatbot API.postman_collection.json](./School%20Management%20Chatbot%20API.postman_collection.json) (**Import -> Files**). It sets `{{BASE_URL}}` = `http://127.0.0.1:8001` and contains 8 ready-made requests with automated `pm.test(...)` assertions:

1. **1. Health Check (`GET /health`)** — expects `200 OK` and configured model name.
2. **2. Ask a Chatbot Question (`POST /api/chat`)** — sends `"What is the school's motto?"` for `RPGS001`; verifies all 11 `ChatResponse` fields.
3. **3. Repeat Same Question (Cache HIT When Redis Runs)** — repeats `"What is the school's motto?"` with `STU102`; expects `HIT` with `$0.00` cost if Redis is running, or graceful `MISS` fallback if Redis is not running.
4. **4. Test a Different School ID (`RPGS002`)** — verifies school isolation (`200` if `RPGS002.txt` exists, otherwise `404`).
5. **5. Test an Unknown School ID (`404`)** — tests `UNKNOWN999` returns `404 Not Found`.
6. **6. Test an Empty Question (`422`)** — tests whitespace question returns `422 Unprocessable Entity`.
7. **7. Test Invalid School ID (`422`)** — tests `../secret` path-traversal rejection (`422`).
8. **8. Test Invalid User ID (`422`)** — tests blank `user_id` rejection (`422`).
