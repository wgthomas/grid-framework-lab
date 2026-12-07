# Grid Framework — Lab Edition

Configuration-driven AI agent factory for air-gapped environments. Same architecture as the full Grid Framework but stripped down for the lab: Confluence, SharePoint, and whatever else you need — just bake it.

## Quick Start

```bash
# 1. Install (offline — from bundled wheels)
pip install --no-index --find-links=./wheels -r requirements.txt

# 2. Validate
python validate.py

# 3. Run an agent
python main.py --config configs/confluence.yaml
```

## What's in the Box

| Agent | Adapter | Port | Role |
|-------|---------|------|------|
| Atlas | Confluence | 7861 | Knowledge base search, page management |
| Bastion | SharePoint | 7862 | Document libraries, lists, site search |
| *Yours* | *generic_rest / custom* | *7870+* | *Whatever you bake* |

## Architecture

```
You ──► Gradio UI ──► Agent Loop ──► Local LLM (GPU)
                          │
                          ├──► Confluence API
                          ├──► SharePoint API
                          └──► Your API (baked)
```

Every agent is a YAML config + an adapter. The framework handles the rest: UI, LLM communication, tool calling, response loops.

## Getting It to the Lab

### From an internet-connected machine

```bash
# Download all Python wheels for offline install
./prepare_offline.sh

# Or if you want a Docker image too
./prepare_offline.sh --docker
```

This creates a `grid-framework-lab-YYYYMMDD.tar.gz` archive containing everything — code, wheels, configs, templates. Burn it, USB it, sneakernet it to the air-gapped host.

### On the air-gapped host

```bash
# Unpack
tar -xzf grid-framework-lab-*.tar.gz
cd grid-framework-lab

# Install from local wheels
pip install --no-index --find-links=./wheels -r requirements.txt

# Validate everything loaded
python validate.py

# Copy and edit your environment
cp .env.example .env
# Edit .env with your credentials and LLM endpoint
```

### Docker Option

If you saved the Docker image:

```bash
# Load the image
docker load < grid-framework-lab-image.tar.gz

# Run with docker compose
cp .env.example .env
# Edit .env
docker compose up
```

## LLM Setup

The agents need a local LLM with an OpenAI-compatible API. Point the config at whatever you're running on your local GPUs.

### vLLM (recommended for datacenter GPUs)

```bash
python -m vllm.entrypoints.openai.api_server \
    --model /models/your-model \
    --port 8000 \
    --tensor-parallel-size 2
```

Config: `endpoint: "http://localhost:8000/v1"`

### llama.cpp server

```bash
./llama-server -m /models/model.gguf \
    --port 8080 --n-gpu-layers 99
```

Config: `endpoint: "http://localhost:8080/v1"`

### Ollama

```bash
ollama serve  # Listens on :11434
```

Config: `endpoint: "http://localhost:11434/v1"`

### Environment Override

You can override the LLM endpoint without editing YAML:

```bash
GRID_LLM_ENDPOINT=http://10.0.0.5:8000/v1 python main.py --config configs/confluence.yaml
```

## Bake Your Own Agent

Three ways to create a new agent:

### 1. REST API Agent (no code)

For any service with a REST API — just define the endpoints in YAML:

```bash
python bake.py --from-rest
```

The wizard walks you through it: name, URL, auth, endpoints. Produces a config file that uses the `generic_rest` adapter. No Python required.

### 2. Custom Adapter (with code)

For services that need custom logic, authentication flows, or complex request building:

```bash
python bake.py --from-template adapter
```

Produces both a Python adapter file (in `grid/adapters/`) and a YAML config. Edit the generated Python to add parameters, response parsing, and multi-step logic.

### 3. Copy and Modify

```bash
cp templates/agent_template.yaml configs/my_agent.yaml
# Edit to taste
python main.py --config configs/my_agent.yaml
```

### What Gets Created

| Method | Files Created | When to Use |
|--------|---------------|-------------|
| `--from-rest` | `configs/slug.yaml` | Standard REST APIs, quick prototypes |
| `--from-template adapter` | `grid/adapters/slug.py` + `configs/slug.yaml` | Complex APIs, custom auth, chained calls |
| Copy template | `configs/slug.yaml` | You know what you want |

### List What You've Got

```bash
python bake.py --list          # Show all agents and adapters
python main.py --list-adapters  # Show registered adapters
python main.py --list-tools --config configs/confluence.yaml  # Show tools for an agent
```

## Adapter Reference

### Confluence (13 tools)

Search, spaces, pages, create/update/delete, comments, labels, attachments. Auth: basic or API token.

### SharePoint (20 tools)

Sites, document libraries, files/folders, lists and items, search (KQL), pages, permissions, content types. Auth: NTLM basic or bearer token.

### Generic REST (config-defined)

Define endpoints in YAML. Each endpoint becomes a tool. Supports path params, query params, body params. Any HTTP method.

## Config Reference

```yaml
identity:
  name: "AgentName"           # Agent's display name
  role: "What it does"        # One-liner for UI
  greeting: "Online."         # First message
  system_prompt: |            # LLM instructions
    You are AgentName...
  personality: "Flavor text"  # UI only, not sent to LLM

llm:
  endpoint: "http://..."      # OpenAI-compatible API
  model: "model-name"         # Model identifier
  temperature: 0.5            # 0.0-1.0
  max_tokens: 4096            # Response limit

backend:
  adapter: confluence         # Adapter name
  base_url: "https://..."     # API base URL
  auth_type: api_key          # none, api_key, basic, bearer
  credentials:                # Auth-specific fields
    api_key: "${ENV_VAR}"
  verify_ssl: false           # For self-signed certs
  timeout: 30                 # Request timeout (seconds)
  extra: {}                   # Adapter-specific config

ui:
  title: "Agent Title"        # Window title
  description: "..."          # Subtitle
  theme: "soft"               # Gradio theme
  port: 7860                  # Listen port
  logo_emoji: "🔧"            # Header emoji
  status_checks:              # Sidebar health checks
    - name: "Service"
      endpoint: "/health"
```

### Environment Variables

Any YAML value can reference env vars with `${VAR_NAME}` syntax. Global overrides:

| Variable | Overrides |
|----------|-----------|
| `GRID_CONFIG` | Config file path |
| `GRID_LLM_ENDPOINT` | `llm.endpoint` |
| `GRID_LLM_MODEL` | `llm.model` |
| `GRID_BACKEND_URL` | `backend.base_url` |
| `GRID_BACKEND_API_KEY` | `backend.credentials.api_key` |
| `GRID_PORT` | `ui.port` |

## Project Structure

```
grid-framework-lab/
├── grid/
│   ├── core/
│   │   ├── config.py      # YAML config loader
│   │   ├── llm.py         # OpenAI-compatible client
│   │   ├── agent.py       # Agent loop (msg → LLM → tools → response)
│   │   └── ui.py          # Gradio UI builder
│   ├── adapters/
│   │   ├── base.py        # BaseAdapter + @grid_tool decorator
│   │   ├── confluence.py  # Confluence REST API
│   │   ├── sharepoint.py  # SharePoint REST API
│   │   └── generic_rest.py # Config-defined REST endpoints
│   └── tools/
│       └── registry.py    # Adapter name → class mapping
├── configs/               # Agent YAML configs
├── templates/             # Templates for bake.py
├── wheels/                # Pre-downloaded Python wheels
├── main.py                # CLI entry point
├── bake.py                # Agent scaffolding wizard
├── validate.py            # Post-install validation
├── prepare_offline.sh     # Wheel download for transport
├── Dockerfile             # Air-gapped Docker build
├── docker-compose.yaml    # Multi-agent deployment
├── .env.example           # Credential template
└── requirements.txt       # Python dependencies
```

## Running Multiple Agents

### Direct

```bash
# In separate terminals (or background them)
python main.py --config configs/confluence.yaml &
python main.py --config configs/sharepoint.yaml &
python main.py --config configs/my_custom.yaml &
```

### Docker Compose

```bash
docker compose up              # All agents
docker compose up atlas        # Just Confluence
docker compose up bastion      # Just SharePoint
```

## Adding Lab Services

Common lab services you might want to bake agents for:

| Service | Approach | Notes |
|---------|----------|-------|
| JIRA | `bake.py --from-rest` | REST API v2, bearer auth |
| GitLab | `bake.py --from-rest` | REST API, private token |
| Jenkins | `bake.py --from-rest` | REST API, basic auth |
| NetBox | `bake.py --from-rest` | REST API, token auth |
| Artifactory | `bake.py --from-rest` | REST API, token auth |
| SonarQube | `bake.py --from-rest` | REST API, token auth |
| Custom internal | `bake.py --from-template adapter` | If it has an API, you can wrap it |

## Design Notes

This follows the Culture Ship Mind pattern from the full Grid Framework: one codebase, many personalities. The difference is the lab edition is designed for:

- **Air-gapped deployment** — all dependencies bundled, no network required at install
- **Local inference only** — no cloud LLM calls, everything stays on-prem
- **Enterprise services** — Confluence and SharePoint instead of homelab services
- **Self-service extensibility** — bake.py lets you spin up new agents without touching framework code

The `@grid_tool` decorator is the key pattern. Any Python method with type hints becomes an LLM-callable tool automatically:

```python
@grid_tool(description="Search for documents")
async def search_docs(self, query: str, max_results: int = 10) -> dict:
    return await self._get("/api/search", params={"q": query, "limit": max_results})
```

The framework introspects the signature, builds the JSON schema, and registers it with the LLM. You write the API call, the framework handles everything else.
