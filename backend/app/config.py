import os
from pathlib import Path

try:
	from dotenv import load_dotenv
except Exception:
	load_dotenv = None


def _load_env_files() -> None:
	if not load_dotenv:
		return

	base_dir = Path(__file__).resolve().parent
	backend_env = base_dir.parent / ".env"
	root_env = base_dir.parent.parent / ".env"

	if backend_env.exists():
		load_dotenv(dotenv_path=backend_env, override=False)
	if root_env.exists():
		load_dotenv(dotenv_path=root_env, override=False)


_load_env_files()

SECRET_KEY = os.getenv("SECRET_KEY", "change_me_in_production")
ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "medication_reconciliation")

OPENFDA_API_KEY = os.getenv("OPENFDA_API_KEY")
_raw_groq_key = os.getenv("GROQ_API_KEY") or os.getenv("GROQ_API")
GROQ_API_KEY = _raw_groq_key.strip() if isinstance(_raw_groq_key, str) and _raw_groq_key.strip() else None
GROQ_MODEL = (os.getenv("GROQ_MODEL", "llama-3.1-8b-instant") or "llama-3.1-8b-instant").strip()
GROQ_TIMEOUT_SECONDS = float(os.getenv("GROQ_TIMEOUT_SECONDS", "8"))
DDI_GROQ_MIN_WORDS = int(os.getenv("DDI_GROQ_MIN_WORDS", "40"))
DDI_GROQ_MAX_CHARS = int(os.getenv("DDI_GROQ_MAX_CHARS", "4000"))

READMISSION_MODEL_DIR = os.getenv(
	"READMISSION_MODEL_DIR",
	os.path.join(
		os.path.dirname(__file__),
		"data",
		"model_artifacts",
		"readmission_risk_model_v1",
	),
)

CORS_ORIGINS = [
	origin.strip()
	for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
	if origin.strip()
]