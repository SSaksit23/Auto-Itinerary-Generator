-- ============================================================
-- 02_agent_memory.sql  — CoALA four-type agent memory
-- ============================================================

-- Agent registry
CREATE TABLE IF NOT EXISTS agents (
    agent_id    SERIAL PRIMARY KEY,
    agent_name  VARCHAR(100) UNIQUE NOT NULL,    -- orchestrator, planner, extractor, etc.
    agent_type  VARCHAR(50)  NOT NULL,
    description TEXT,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

INSERT INTO agents (agent_name, agent_type, description) VALUES
    ('orchestrator',     'coordinator',      'Master agent — plans workflow and delegates tasks'),
    ('extractor',        'specialist',       'Parses quotation documents using Gemini Vision'),
    ('planner',          'specialist',       'Builds day-by-day itinerary structures'),
    ('content_creator',  'specialist',       'Writes Thai-language storytelling narratives'),
    ('writer',           'specialist',       'Assembles final DOCX using the GO1XNN template'),
    ('exporter',         'specialist',       'Triggers n8n to produce DOCX+PDF and deliver via LINE')
ON CONFLICT (agent_name) DO NOTHING;

-- Unified agent memory table (all four CoALA types)
CREATE TABLE IF NOT EXISTS agent_memory (
    memory_id       SERIAL PRIMARY KEY,
    agent_id        INTEGER NOT NULL REFERENCES agents(agent_id) ON DELETE CASCADE,
    user_id         INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    trip_id         INTEGER REFERENCES trips(trip_id) ON DELETE SET NULL,
    memory_type     VARCHAR(20) NOT NULL
                      CHECK (memory_type IN ('working','procedural','semantic','episodic')),
    content         JSONB NOT NULL,
    -- pgvector column for semantic similarity search (1536 dims for embedding-004)
    embedding       VECTOR(768),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    last_accessed   TIMESTAMPTZ DEFAULT NOW(),
    ttl             INTEGER,                     -- seconds; NULL = never expires
    is_archived     BOOLEAN DEFAULT FALSE
);

-- Indexes for efficient retrieval
CREATE INDEX IF NOT EXISTS idx_mem_agent_user   ON agent_memory(agent_id, user_id);
CREATE INDEX IF NOT EXISTS idx_mem_type         ON agent_memory(memory_type);
CREATE INDEX IF NOT EXISTS idx_mem_trip         ON agent_memory(trip_id);
CREATE INDEX IF NOT EXISTS idx_mem_created      ON agent_memory(created_at DESC);
-- IVFFlat index for vector similarity search
CREATE INDEX IF NOT EXISTS idx_mem_embedding
    ON agent_memory USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

-- Conversation sessions (working memory anchor)
CREATE TABLE IF NOT EXISTS sessions (
    session_id      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         INTEGER REFERENCES users(user_id) ON DELETE CASCADE,
    trip_id         INTEGER REFERENCES trips(trip_id) ON DELETE SET NULL,
    line_reply_token VARCHAR(255),
    state           VARCHAR(50) DEFAULT 'idle',
    -- state: idle | extracting | awaiting_override | planning | generating | done
    context         JSONB DEFAULT '{}',          -- current conversation context
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    expires_at      TIMESTAMPTZ DEFAULT NOW() + INTERVAL '24 hours'
);

CREATE INDEX IF NOT EXISTS idx_sessions_user    ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_state   ON sessions(state);
