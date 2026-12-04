# ShitPostBot 🤖

**Autonomous Instagram Content Generation & Publishing Bot**

Transform your Instagram strategy with AI-powered content generation, smart scheduling, and performance analytics - all controlled via Telegram.

## ✨ Features

- ✅ **SQLite Database** - Persistent storage with 11 tables and a repository data access layer
- ✅ **Smart Content Selection** - Weighted selection favoring fresh, less-used content with configurable themes
- ✅ **Configuration System** - YAML-based with environment variable support
- ✅ **Video Generation** - FFmpeg video composition and audio processing
- ✅ **AI Content & Captions** - Gemini by default, with OpenAI and Anthropic caption alternatives
- ✅ **S3 Upload** - Cloud hosting with presigned URLs for Instagram publishing
- ✅ **Telegram Control** - Generate, preview, approve, reject and schedule reels
- ✅ **Background Automation** - Orchestrator with generation, publishing and metrics jobs
- ✅ **Content Calendar** - Scheduled posts and configurable posting times
- ✅ **Performance Analytics** - Engagement reports, posting-time analysis and recommended selection weights

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.9 or newer is required; Python 3.12 is the recommended target.**
- **FFmpeg is required** for video generation: `brew install ffmpeg` (macOS) or `sudo apt-get install ffmpeg` (Debian/Ubuntu).
- Instagram Business account with access token
- An LLM API key (Gemini by default; OpenAI or Anthropic optional)
- Telegram bot token and your numeric admin user ID
- AWS credentials and an S3 bucket for uploads

### Installation

With the prerequisites installed, cd into the repository root and run:

```bash
./install.sh
```

The installer creates a Python virtual environment, installs `requirements.txt`, and copies `.env.example` to `.env` (auto-created during setup). Edit the generated environment file with your credentials and adjust `config/config.yaml`, including the LLM provider and Telegram admin ID.

See [START_HERE.md](START_HERE.md) for the step-by-step setup guide.

### Run

```bash
./start_bot.sh
```

The launcher activates the installer's environment and runs the bot. With that environment activated, you can also run the entry point directly:

```bash
python3 main.py                          # Run the bot
python3 main.py --generate 5             # Generate 5 reels and exit
python3 main.py --analytics              # Report for the last 7 days
python3 main.py --analytics --analytics-days 30
python3 main.py --version
```

### Testing the Scheduler

```bash
# Run the unit/integration test suite (uses fake clocks/publishers - no
# credentials or network access needed)
python -m pytest -q

# Local smoke test: schedules a reel with a fake publisher two minutes
# ahead and prints every state transition (pending -> publishing ->
# published). Uses a throwaway SQLite database - never touches
# database/bot.db and never makes a real Instagram/network call.
python3 scripts/smoke_test_scheduler.py            # simulated clock (instant)
python3 scripts/smoke_test_scheduler.py --real-time # actually waits ~2 minutes
```

Telegram commands for scheduler health: `/scheduler_status`, `/retry_failed <scheduled_post_id>`, `/publish_now <scheduled_post_id>`.

---

## 📚 Documentation

- **[START_HERE.md](START_HERE.md)** - Installation and startup guide
- **[config/config.yaml](config/config.yaml)** - Application configuration
- **[.env.example](.env.example)** - Environment variable template

---

## 🏗️ Architecture

### Core Components

| Module | Responsibility |
|--------|----------------|
| `src/database/models.py` | SQLAlchemy ORM: 11 tables |
| `src/database/repositories.py` | Data access: 10 repositories |
| `src/database/__init__.py` | Database initialization and sessions |
| `src/processors/content_selector.py` | Weighted asset selection and theme matching |
| `src/processors/video_generator.py` | FFmpeg video composition |
| `src/processors/audio_processor.py` | Audio processing |
| `src/processors/quality_checker.py` | Content quality checks |
| `src/services/llm_provider.py` | Gemini, OpenAI and Anthropic captions |
| `src/services/gemini_content_generator.py` | Gemini content ideas and quotes |
| `src/services/instagram.py` | Instagram publishing, metrics and S3 upload via `s3_upload_and_presign` |
| `src/services/content_downloader.py` | Content downloads |
| `src/services/pexels_downloader.py` | Pexels video downloads |
| `src/controllers/orchestrator.py` | Generation, scheduling, publishing and metrics jobs |
| `src/controllers/telegram_bot.py` | Telegram commands and approval workflow |
| `src/analytics/performance_analyzer.py` | Engagement analysis and `calculate_recommended_weights` |
| `src/utils/config_loader.py` | Configuration loading |
| `src/utils/datetime_helpers.py` | Date and time helpers |
| `src/utils/logger.py` | Logging setup |

---

## 📊 Database Schema

The 11 tables defined in `src/database/models.py` are:

- **Video** - Stock footage clips
- **Music** - Audio tracks
- **Quote** - Quotes
- **GeneratedReel** - Generated videos and approval status
- **ScheduledPost** - Posts scheduled for publishing
- **PublishedPost** - Published posts
- **PostMetrics** - Engagement metrics
- **ContentCalendar** - Calendar slots
- **ScheduleConfig** - Default posting schedule
- **Job** - Background job tracking
- **AgentLog** - Agent activity records

---

## 🧠 Smart Content Selection

### Algorithm

The system uses **weighted random selection** to balance novelty and variety:

```
weight = max(0.1, (1 / (1 + usage_count)) × recency_factor)

where:
  1 + usage_count        → Penalizes frequently used assets
  recency_factor = 1.0   → Never used or last used ≥ 7 days
  recency_factor = 0.2   → Last used < 7 days ago
```

### Themes

The configuration includes these legacy themes alongside newer themes such as sigma_mindset and monk_mode:

| Theme | Videos | Music | Quotes |
|-------|--------|-------|--------|
| **Motivation** | Gym, workout, business | High energy | Success, achievement |
| **Philosophy** | City, night, nature | Medium energy | Wisdom, meaning |
| **Hustle** | Boxing, training, business | High energy | Work, grind, succeed |

### Selection Process

```python
from src.processors.content_selector import ContentSelector

# Initialize
selector = ContentSelector(session, config)

# Select themed combination
combo = selector.get_themed_combination("motivation")
# combo.video, combo.music, combo.quote, combo.theme

# Update tracking
selector.update_usage_counts(combo)
```

---

## ⚙️ Configuration

### config/config.yaml

```yaml
instagram:
  user_id: ${IG_USER_ID}
  access_token: ${IG_ACCESS_TOKEN}

telegram:
  bot_token: ${TELEGRAM_BOT_TOKEN}
  admin_users: ["${TELEGRAM_ADMIN_ID}"]

llm:
  provider: "gemini"
  api_key: ${GEMINI_API_KEY}
  model: "gemini-2.5-flash"

scheduling:
  post_times:
    - day: 1   # Monday
      time: "18:00"
    - day: 3   # Wednesday
      time: "18:00"
    - day: 5   # Friday
      time: "18:00"
  timezone: "Europe/Istanbul"
```

---

## 🎯 Workflow

1. Select content using themes and usage weights.
2. Generate a video with FFmpeg and an AI caption.
3. Preview and approve the reel through Telegram.
4. Schedule the approved reel for publishing.
5. Upload to S3 and publish to Instagram at the scheduled time.
6. Collect metrics and review analytics and recommended weights.

---

## 🛠️ Development

### Project Structure
```text
./
├── src/
│   ├── agents/          # Placeholder package
│   ├── controllers/     # Orchestration and Telegram
│   ├── services/        # External APIs
│   ├── processors/      # Content processing
│   ├── database/        # ORM and data access
│   ├── analytics/       # Performance analysis
│   └── utils/           # Shared utilities
├── config/config.yaml   # Configuration
├── data/                # Assets and outputs (auto-created at runtime)
├── database/bot.db      # SQLite database (auto-created at runtime)
├── logs/                # Application logs (auto-created at runtime)
└── requirements.txt     # Dependencies
```

### Running Tests

No test suite is checked in yet.

### Code Quality

```bash
# Format code
black src/ --line-length=100

# Lint
flake8 src/ --max-line-length=100

# Sort imports
isort src/
```

---

## 📈 Performance

- **Database:** SQLite with WAL mode for concurrent reads
- **Selection:** O(n) weighted random, ~100ms for 50 assets
- **Video Generation:** ~2-5 minutes per reel (FFmpeg dependent)
- **API Calls:** Batched with rate limiting

---

## 🔒 Security

✅ Credentials stored in .env (not in config/config.yaml)
✅ Database transactions for ACID compliance
✅ SQL injection protection (SQLAlchemy ORM)
✅ Rate limiting for API calls
✅ Error messages don't leak sensitive data
✅ Admin-only Telegram commands

---

## 🐛 Troubleshooting

### Database Error
```bash
rm database/bot.db
python3 -c "from src.database import init_db; init_db()"
```

### Import Error
```bash
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
python3 main.py
```

### Configuration Not Loading
```bash
python3 -c "from src.utils.config_loader import get_config; print(get_config())"
```

---

## 📞 Support

See [START_HERE.md](START_HERE.md) for setup help and the [Troubleshooting](#-troubleshooting) section above.

---

## 📝 License

MIT License - Feel free to use for personal/commercial projects
