# OpenClaw Agent Framework Research

## Core Architecture Overview

OpenClaw is an **operating system for AI agents** that runs on personal infrastructure (laptop, VPS, cloud container). It separates the interface layer from the assistant runtime, enabling persistent AI assistants accessible through multiple messaging platforms.

### Hub-and-Spoke Architecture

**Gateway (Control Plane)**
- WebSocket server connecting messaging platforms and control interfaces
- Routes messages to Agent Runtime
- Manages multi-channel access (WhatsApp, iMessage, Slack, Telegram, Discord, Signal, Teams, etc.)

**Agent Runtime**
- Executes AI loop end-to-end
- Assembles context from session history and memory
- Invokes LLM models
- Executes tool calls against system capabilities
- Persists updated state

## Key Components

### 1. Channel Adapters
- Dedicated adapters for each messaging platform
- Normalize inbound/outbound messages
- Built-in support: Telegram, Discord, Slack, iMessage, WhatsApp
- Extensible via channel plugins

### 2. Control Interfaces
- Web UI
- CLI
- macOS app
- Mobile apps

### 3. Authentication & Access Control
- Device pairing
- Channel-level access control
- Session-based security boundaries
- Tool sandboxing

### 4. Data Storage & State Management
- Session state and compaction
- Memory search capabilities
- Vector stores and knowledge graphs
- SQLite default storage
- Embedding provider selection
- Credential management

## Multi-Agent Capabilities

### Multi-Agent Routing
- Isolated sessions per agent
- Workspace-level isolation
- Sender-based routing
- Each agent instance can have independent configuration

### Agent-to-Agent Communication
- Session Tools for inter-agent communication
- Allows one agent to send prompts to another
- Simple multi-agent orchestration without complex coordination

### Scheduled Actions
- Cron jobs support
- External webhook triggers
- Persistent background tasks

## Extensibility Model

OpenClaw uses a plugin-based architecture with four extension points:

1. **Channel Plugins**: Additional messaging platforms
2. **Memory Plugins**: Alternative storage backends
3. **Tool Plugins**: Custom capabilities beyond bash, browser, file operations
4. **Provider Plugins**: Custom LLM providers or self-hosted models

Plugin discovery is automatic via `openclaw.extensions` field in package.json.

## Message Flow (6 Phases)

1. **Ingestion**: Message arrives via channel adapter
2. **Access Control & Routing**: Validates permissions, routes to correct agent
3. **Context Assembly**: Retrieves session history and memory
4. **Model Invocation**: Calls LLM with assembled context
5. **Tool Execution**: Executes tool calls in sandboxed environment
6. **Response Delivery**: Formats and sends response back through channel

## Security Architecture

- Network security with SSH tunnels or Tailscale
- Authentication & device pairing
- Channel-level access control
- Tool sandboxing
- Session-based security boundaries
- Prompt injection defense
- Tool policy and precedence management

## Deployment Options

- Local Development (macOS/Linux)
- Production macOS (Menu Bar App)
- Linux/VM (Remote Gateway)
- Fly.io (Container Deployment)
- SSH Tunnel (recommended)
- Tailscale Serve (tailnet-only HTTPS)

## Key Insights

- OpenClaw treats AI as an **infrastructure problem**, not just prompt engineering
- Provides structured execution environment with proper session management
- Model API calls go to Anthropic/OpenAI; orchestration stays on user infrastructure
- Designed for developers and power users who want personal AI assistants
- Unprecedented growth: 180,000+ GitHub stars in 8 weeks
