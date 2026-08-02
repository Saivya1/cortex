# Good First Issue: Add Docker Compose Production Template for Gateway

**Label:** `good first issue`, `documentation`, `gateway`  
**Difficulty:** Beginner  

### 🚀 Goal
Provide a production-ready `docker-compose.yml` template to deploy the Cortex Omni-Channel Gateway (`cortex/gateway.py`) as a background microservice.

### 📝 Requirements
- Create file `docker-compose.yml` in repository root
- Configure service for `cortex-gateway` on port `8080`
- Expose environment variables for `TELEGRAM_BOT_TOKEN`, `DISCORD_WEBHOOK_URL`, and `OPENROUTER_API_KEY`
- Add healthcheck endpoint pointing to `http://localhost:8080/health`
