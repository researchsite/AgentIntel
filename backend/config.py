import os
from dotenv import load_dotenv

load_dotenv()

# OpenAI (fast path — used when OPENAI_API_KEY is set)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_ANALYSIS_MODEL = os.getenv("OPENAI_ANALYSIS_MODEL", "gpt-4.1-nano")
OPENAI_ROUTING_MODEL = os.getenv("OPENAI_ROUTING_MODEL", "gpt-4.1-nano")

# Ollama (local fallback when no OpenAI key)
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_ANALYSIS_MODEL = os.getenv("OLLAMA_ANALYSIS_MODEL", "qwen2.5:7b")
OLLAMA_ROUTING_MODEL = os.getenv("OLLAMA_ROUTING_MODEL", "llama3.2:3b")

# Active models — auto-selected based on available key
USE_OPENAI = bool(OPENAI_API_KEY and not OPENAI_API_KEY.startswith("your_"))

# Sponsor: Guild.ai
GUILD_API_KEY = os.getenv("GUILD_API_KEY", "")
GUILD_ORG = os.getenv("GUILD_ORG", "")
GUILD_WORKSPACE = os.getenv("GUILD_WORKSPACE", "sham~agentintel")
GUILD_AGENT_NAME = os.getenv("GUILD_AGENT_NAME", "agentintel-swarm")

# Sponsor: Band
BAND_API_KEY = os.getenv("BAND_API_KEY", "")
BAND_AGENT_KEY = os.getenv("BAND_AGENT_KEY", "")  # persisted after first register
BAND_ROOM_ID = os.getenv("BAND_ROOM_ID", "agentintel-swarm")
BAND_BASE_URL = os.getenv("BAND_BASE_URL", "https://app.band.ai")

# Sponsor: Actian VectorAI DB (Qdrant-compatible REST API, no auth for local)
ACTIAN_HOST = os.getenv("ACTIAN_HOST", "localhost")
ACTIAN_PORT = os.getenv("ACTIAN_PORT", "6573")
ACTIAN_DB = os.getenv("ACTIAN_DB", "agentintel")
ACTIAN_API_KEY = os.getenv("ACTIAN_API_KEY", "")  # empty = no auth (local)

# Sources
TARGET_URLS = [
    "https://platform.openai.com/docs/guides/agents",
    "https://platform.openai.com/docs/guides/tools",
    "https://platform.openai.com/docs/guides/tools-web-search",
    "https://platform.openai.com/docs/guides/conversation-state",
    "https://platform.openai.com/docs/guides/background",
]

COMPETITOR_URLS = {
    "LangChain": [
        "https://python.langchain.com/docs/introduction/",
        "https://python.langchain.com/docs/how_to/agent_executor/",
    ],
    "CrewAI": [
        "https://docs.crewai.com/introduction",
        "https://docs.crewai.com/concepts/crews",
        "https://docs.crewai.com/concepts/flows",
        "https://docs.crewai.com/concepts/memory",
    ],
}

# Evolution loop
EVOLUTION_INTERVAL_SECONDS = int(os.getenv("EVOLUTION_INTERVAL_SECONDS", "300"))
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "0"))  # 0 = infinite

# Output
CITED_MD_PATH = os.getenv("CITED_MD_PATH", "../cited.md")
VECTOR_STORE_PATH = os.getenv("VECTOR_STORE_PATH", "./data/vectorstore.json")
