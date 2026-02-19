# System Architecture and Database Schema

This document outlines the proposed system architecture and database schema for the multi-agent travel planning application. The design integrates OpenClaw for agent orchestration, n8n for workflow automation, and a multi-faceted database for persistent storage and agent memory.

## 1. System Architecture

The system is designed around a modular, hub-and-spoke architecture with OpenClaw at its core, orchestrating a team of specialized AI agents. n8n provides a robust workflow automation layer, and a comprehensive database system underpins the entire application, providing both structured data storage and a sophisticated agent memory framework.

```mermaid
graph TD
    subgraph User Interface
        UI[Chat Interface e.g., WhatsApp, Telegram]
    end

    subgraph OpenClaw Agent Framework
        Gateway[OpenClaw Gateway]
        Orchestrator[Orchestrator Agent]
        Planner[Travel Planning Agent]
        Extractor[Extraction Agent]
        Content[Content Creator Agent]
        Writer[Writer Agent]
        Exporter[Export Agent]
    end

    subgraph Workflow Automation
        N8N[n8n Engine]
    end

    subgraph Data Layer
        DB[Database]
    end

    subgraph AI Model
        OpenAI[OpenAI LLM]
    end

    UI --> Gateway
    Gateway --> Orchestrator
    Orchestrator --> Planner
    Orchestrator --> Extractor
    Orchestrator --> Content
    Orchestrator --> Writer
    Orchestrator --> Exporter

    Planner <--> DB
    Extractor <--> DB
    Content <--> DB
    Writer <--> DB

    Exporter --> N8N
    N8N --> DB

    Orchestrator --> OpenAI
    Planner --> OpenAI
    Extractor --> OpenAI
    Content --> OpenAI
    Writer --> OpenAI
```

### Component Roles

| Component | Role |
|---|---|
| **User Interface** | The primary channel for user interaction, likely a messaging app integrated with the OpenClaw Gateway. |
| **OpenClaw Gateway** | The central control plane that receives user messages and routes them to the appropriate agent. It manages the multi-agent orchestration and communication. |
| **Orchestrator Agent** | The initial point of contact for a new travel request. It plans the overall task, assigns sub-tasks to specialized agents, and defines the trip parameters. |
| **Specialized Agents** | A team of agents, each with a specific function: Travel Planning, Extraction, Content Creation, Writing, and Exporting. |
| **n8n** | A workflow automation engine that handles multi-step processes, such as document generation and delivery, and integrates with external services. |
| **Database** | The persistent storage layer for the application, holding both structured travel data and the agent memory system. |
| **OpenAI** | The Large Language Model (LLM) provider that powers the intelligence of all the agents. |

## 2. Database Schema

The database schema is designed to support both the structured data of the travel plans and the dynamic, evolving nature of agent memory. A hybrid approach, combining relational and NoSQL-style features (like JSONB columns in PostgreSQL), is recommended.

### Travel Data Schema

```mermaid
erDiagram
    USERS {
        int user_id PK
        string username
        string email
        timestamp created_at
    }

    TRIPS {
        int trip_id PK
        int user_id FK
        string trip_name
        date start_date
        date end_date
        int duration_days
        int duration_nights
        string status
        timestamp created_at
    }

    DAILY_ITINERARIES {
        int itinerary_id PK
        int trip_id FK
        int day_number
        string activities
        timestamp created_at
    }

    FLIGHTS {
        int flight_id PK
        int trip_id FK
        string airline
        string flight_number
        string departure_airport
        string arrival_airport
        timestamp departure_time
        timestamp arrival_time
    }

    HOTELS {
        int hotel_id PK
        int trip_id FK
        string hotel_name
        string address
        int star_rating
        date check_in_date
        date check_out_date
    }

    ATTRACTIONS {
        int attraction_id PK
        int itinerary_id FK
        string attraction_name
        string description
        string location
    }

    MEALS {
        int meal_id PK
        int itinerary_id FK
        string meal_type
        string description
    }

    USERS ||--o{ TRIPS : has
    TRIPS ||--|{ DAILY_ITINERARIES : contains
    TRIPS ||--|{ FLIGHTS : includes
    TRIPS ||--|{ HOTELS : includes
    DAILY_ITINERARIES ||--|{ ATTRACTIONS : has
    DAILY_ITINERARIES ||--|{ MEALS : has
```

### Agent Memory Schema

The agent memory schema is designed to accommodate the four types of memory identified in the research phase. A flexible, scalable design is crucial.

```mermaid
erDiagram
    AGENTS {
        int agent_id PK
        string agent_name
        string agent_type
    }

    AGENT_MEMORY {
        int memory_id PK
        int agent_id FK
        int user_id FK
        string memory_type "(working, procedural, semantic, episodic)"
        jsonb content
        timestamp created_at
        timestamp last_accessed
    }

    AGENTS ||--|{ AGENT_MEMORY : has
    USERS ||--|{ AGENT_MEMORY : has
```

**`AGENT_MEMORY.content` (JSONB) Structure Examples:**

*   **Working Memory:** `{"session_id": "xyz", "history": [{"role": "user", "content": "..."}]}`
*   **Procedural Memory:** `{"prompt_template": "...", "tool_definitions": [...]}`
*   **Semantic Memory:** `{"embedding": [...], "fact": "User prefers window seats."}`
*   **Episodic Memory:** `{"timestamp": "...", "action": "booked_flight", "details": {...}}`
