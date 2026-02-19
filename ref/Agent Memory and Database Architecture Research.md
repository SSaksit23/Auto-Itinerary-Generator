# Agent Memory and Database Architecture Research

## Agent Memory Definition

Agent memory is the composition of system components and infrastructure layer that gives AI agents a persistent, evolving state across conversations and sessions. It enables agents to store, retrieve, update, and forget information over time: learning user preferences, retaining context from past interactions, and adapting behavior based on accumulated experience.

## Why Context Windows Are Not Enough

The expansion of context windows (hundreds of thousands to millions of tokens) creates an illusion that memory is solved. This is incorrect for several reasons:

**Context Window Limitations:**
- Models break well before advertised limits (e.g., 200K token model becomes unreliable around 130K)
- No sense of importance: every token treated equally
- Nothing persists: all information lost when session closes
- Cost scales linearly: paying per token with mostly irrelevant noise

**Key Distinction:**
- Bigger context windows = larger Post-it notes that get discarded
- True memory = persistent state stored externally that evolves over time

## Memory vs RAG

**RAG (Retrieval Augmented Generation):**
- Brings external knowledge into prompt at inference time
- Stateless: no awareness of previous interactions
- Helps agents answer better

**Agent Memory:**
- Persistent state across sessions
- Aware of user identity and past interactions
- Helps agents learn and adapt

**Formula:** Agent = LLM + Memory + Planning + Tool Use

## Four Types of Agent Memory (CoALA Framework)

The CoALA framework (Cognitive Architectures for Language Agents) from Princeton defines four memory types based on cognitive science and SOAR architecture:

### 1. Working Memory
- **Human Equivalent**: Brain's scratch pad; what you're actively thinking about
- **Agent Function**: Current conversation context, retrieved data, intermediate reasoning
- **Implementation**: Conversation buffers, sliding windows, rolling summaries, scratchpads
- **Persistence**: Session-scoped (lost when session ends)

### 2. Procedural Memory
- **Human Equivalent**: Muscle memory; knowing how to ride a bike without thinking
- **Agent Function**: System prompts, agent code, decision logic
- **Implementation**: Prompt templates, tool definitions, agent configurations
- **Persistence**: Static across sessions

### 3. Semantic Memory
- **Human Equivalent**: General knowledge; facts and concepts accumulated over lifetime
- **Agent Function**: User preferences, extracted facts, knowledge bases
- **Implementation**: Vector stores with similarity search, knowledge graphs
- **Persistence**: Long-term, searchable by relevance

### 4. Episodic Memory
- **Human Equivalent**: Autobiographical memory; recalling specific experiences from past
- **Agent Function**: Past action sequences, conversation logs, few-shot examples
- **Implementation**: Timestamped logs with metadata filtering
- **Persistence**: Long-term, searchable by time and context

## Memory Update Strategies

### Hot Path Memory
- Agent explicitly decides to remember something before responding
- Immediate memory updates available
- Trade-off: adds latency

### Background Memory
- Separate process extracts and stores memories during/after conversation
- No latency hit
- Trade-off: memories not immediately available

## Database Architecture for Agent Memory

Building agent memory at enterprise scale is fundamentally a **database problem** requiring integration of multiple data technologies:

### Required Components

1. **Vector Database**
   - Stores semantic embeddings
   - Enables similarity search for semantic memory
   - Examples: Pinecone, Weaviate, Milvus

2. **Graph Database**
   - Stores relationships between entities
   - Enables complex relationship queries
   - Examples: Neo4j, ArangoDB

3. **Relational Database**
   - Stores structured data with ACID guarantees
   - Manages transactions and consistency
   - Examples: PostgreSQL, MySQL, Oracle

4. **Time-Series Database**
   - Stores episodic memory with timestamps
   - Enables temporal queries and filtering
   - Examples: InfluxDB, TimescaleDB

5. **Document Store**
   - Stores unstructured conversation logs
   - Enables full-text search
   - Examples: MongoDB, Elasticsearch

### Unified Memory Infrastructure

Modern approaches like SurrealDB 3.0 aim to provide unified agent memory infrastructure combining:
- Graph relationships
- Semantic metadata
- Vector embeddings
- Temporal data
- Structured records

All in a single database system.

## Memory Management Patterns

### Virtual Context (Letta/MemGPT Approach)
- Treat context window like RAM
- Treat external storage like disk
- Agent pages data between tiers
- Creates "virtual context" that feels unlimited
- Agent manages its own memory using tools

### Memory Lifecycle
1. **Create**: Agent stores new information
2. **Retrieve**: Agent recalls relevant information
3. **Update**: Agent modifies existing information
4. **Forget**: Agent removes irrelevant or outdated information

## Application-Specific Memory

Memory is application-specific. What a coding agent remembers differs from what a research agent stores:

**Travel Planning Agent Memory:**
- User preferences (budget, travel style, dietary restrictions)
- Past trips and experiences
- Favorite destinations and hotels
- Travel dates and constraints
- Conversation history about current trip planning

## Enterprise-Scale Considerations

- **Scalability**: Handle thousands of concurrent agents
- **Consistency**: ACID transactions for critical data
- **Performance**: Sub-second retrieval for real-time interactions
- **Privacy**: Secure storage of user data
- **Compliance**: Data retention and deletion policies
- **Monitoring**: Track memory usage and performance

## Key Insights

1. Memory is not about bigger context windows
2. Persistent state is stored externally, not in prompts
3. Four memory types must work together
4. Database infrastructure is critical at scale
5. Memory is application-specific and requires design
6. Hot path vs background memory trade-offs matter
7. Integration of multiple database technologies needed
