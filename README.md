# Game Leaderboard & Player Stats REST API

A production-grade, highly performant, and secure backend REST API for managing game leaderboards, player stats, score submissions, and user authentication. Built using modern Python best practices.

---

## 🚀 Key Features

* **High-Performance Leaderboards**: Optimized database queries utilizing SQL window functions (`RANK() OVER (ORDER BY score_value DESC, submitted_at ASC)`) to calculate global ranks dynamically on the server in `O(1)` response time from the application context.
* **Smart Caching Layer**: In-memory caching using **Redis** for leaderboard queries with automatic write-through cache invalidation when new scores are submitted or players are deleted.
* **Granular Security & Auth**: Password hashing using `bcrypt`, JWT Bearer token authentication, and strict **Owner-Based Access Control (OBAC)** for player profiles and score submissions.
* **Custom Sliding-Window Rate Limiting**: Anti-abuse protection on login `/auth/login` (5 requests/min) and score submission `/scores` (20 requests/min) using Redis Sorted Sets (`ZSET`) and atomic pipelines.
* **Async Database Architecture**: Clean separation of concerns with a dedicated Service Layer injecting asynchronous database engines (PostgreSQL in production/Compose, SQLite in test execution).
* **Docker Containerization**: Multi-stage lightweight secure Docker builds running under a non-privileged system user (`appuser`).

---

## 🏗️ Clean Architecture

The project follows a modular, layer-separated structure ensuring high testability, maintainability, and clear separation of concerns:

```
leaderboard-api/
├── alembic/                 # Database schema migrations
├── app/
│   ├── main.py              # Application startup, lifespan, middlewares
│   ├── config.py            # Pydantic 12-factor configuration settings
│   ├── database.py          # SQLAlchemy engine & session configurations
│   ├── dependencies.py      # Common router dependencies (auth, current user)
│   ├── security.py          # Bcrypt hashing & JWT utilities
│   ├── redis.py             # Redis connection manager & startup bindings
│   ├── rate_limiter.py      # Custom Redis sliding-window rate limiter
│   ├── models/              # SQLAlchemy ORM models
│   ├── routers/             # API request routing (auth, players, scores)
│   ├── schemas/             # Pydantic request/response validation schemas
│   └── services/            # Service layer encapsulating all business logic
├── tests/                   # Pytest integration tests & FakeRedis mock setup
├── Dockerfile               # Multi-stage container setup
├── docker-compose.yml       # Production web, DB, and cache orchestration
├── entrypoint.sh            # Container health check-based startup script
└── requirements.txt         # Production library dependencies
```

---

## 🛠️ Technology Stack

* **Core**: Python 3.12, FastAPI, Pydantic v2
* **Database**: PostgreSQL (Production), SQLAlchemy 2.0 (ORM), Alembic (Migrations)
* **Caching & Limiting**: Redis, `redis-py` (async client)
* **Security**: `bcrypt`, `PyJWT` (JSON Web Tokens)
* **Testing**: `pytest`, `pytest-asyncio`
* **Infrastructure**: Docker, Docker Compose

---

## 🚦 API Endpoints

### Authentication
* `POST /auth/login` - Authenticate player and obtain a JWT Access Token. (Rate Limited: 5/min)

### Players
* `POST /players` - Register a new player.
* `GET /players` - List players (Paginated, public).
* `GET /players/{player_id}` - Retrieve a specific player's profile.
* `PATCH /players/{player_id}` - Update player profile (OBAC: Authenticated Owner Only).
* `DELETE /players/{player_id}` - Delete player and cascade delete all their scores (OBAC: Authenticated Owner Only).

### Scores & Leaderboards
* `POST /scores` - Submit a new game score (OBAC: Authenticated Owner Only, Rate Limited: 20/min).
* `GET /scores/player/{player_id}` - List score history for a player.
* `GET /scores/leaderboard` - Fetch real-time leaderboard rankings (Cached in Redis, invalidates on new score).
* `GET /scores/player/{player_id}/game/{game_id}/rank` - Retrieve dynamic rank and personal best score for a specific game.

---

## 💻 Local Setup (Development)

### Prerequisites
* Python 3.12+
* SQLite (automatic fallback for local testing)

### Setup Steps
1. **Clone the Repository**:
   ```bash
   git clone https://github.com/ucheogbodo/LeaderboardAPI.git
   cd LeaderboardAPI
   ```

2. **Configure Virtual Environment**:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate
   ```

3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Environment Variables**:
   Create a `.env` file in the root directory (optional, uses defaults otherwise):
   ```env
   ENVIRONMENT=development
   DATABASE_URL=sqlite+aiosqlite:///./test.db
   REDIS_URL=redis://localhost:6379/0
   SECRET_KEY=dev_secret_key_change_me_in_production
   ACCESS_TOKEN_EXPIRE_MINUTES=60
   ```

5. **Run Migrations**:
   ```bash
   alembic upgrade head
   ```

6. **Start Dev Server**:
   ```bash
   uvicorn app.main:create_app --reload --factory
   ```
   Open [http://localhost:8000/docs](http://localhost:8000/docs) to browse the interactive Swagger UI.

---

## 🧪 Testing

The API features a high-coverage integration test suite including simulated JWT logins, database rollback isolated transactions, and Redis sliding-window/cache inspections via a native synchronous mock `FakeRedis` client:

```bash
# Run all tests
python -m pytest -v
```

---

## 🐳 Docker Deployment (Production)

We orchestrate the complete stack—the FastAPI application, PostgreSQL database, and Redis cache—using Docker Compose.

### Quick Start
```bash
docker compose up --build
```

This command triggers:
1. `db`: Spins up PostgreSQL with a persistent volume (`postgres_data`).
2. `redis`: Launches Redis for caching and rate limiting.
3. `web`: Builds the secure multi-stage `Dockerfile`, waits for PostgreSQL to accept TCP connections, runs database migrations automatically, and starts the FastAPI server under Uvicorn.
