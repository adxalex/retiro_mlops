"""Configuracion centralizada del sistema RAG - Parque de El Retiro."""
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

# --- Rutas ---
DATA_DIR = "data"
CHROMA_DIR = os.getenv("CHROMA_DIR", "chroma")
COLLECTION_NAME = "retiro_madrid"
PROYECT_DIR=Path(__file__).resolve().parent
FALLBACK_JSON=PROYECT_DIR/'src'/'tools'/'fallback'/'aemet.json'
IMAGE_DEFAULT_NAME='Historia_Retiro.png'
IMAGE_DEFAULT_PATH=PROYECT_DIR/'src'/'tools'/'fallback'/IMAGE_DEFAULT_NAME

# Modelos estables seleccionados para el MVP.
# gemini-embedding-001 devuelve un vector por texto y mantiene compatibilidad
# con el procesamiento por lotes actual de embed.py.
LLM_MODEL = "gemini-3.6-flash"
EMBEDDING_MODEL = "gemini-embedding-001"

# --- Chunking ---
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50

# --- Embeddings ---
EMBED_BATCH_SIZE = 32  # chunks por lote enviado a la API de Gemini embeddings

# Control de cuota para indexaciones grandes con el nivel gratuito de Gemini.
# Solo se aplica cuando Gemini responde con 429 RESOURCE_EXHAUSTED.
EMBED_MAX_RETRIES = 3
EMBED_RETRY_DELAY_SECONDS = 60

# Checkpoint local para reanudar indexaciones interrumpidas.
EMBED_CHECKPOINT_PATH = ".cache/embeddings/retiro_madrid.json"

EMBED_RESUME = "true"

# --- Indexación ---
INDEX_BATCH_SIZE = 100  # vectores por lote en collection.upsert()
HNSW_SPACE = "cosine"  # métrica del índice (contrato compartido)

# --- Retrieval ---
TOP_K = 3

# Límite opcional para experimentos de indexación.
# None indica que se procesa el corpus completo.
# Si se establece un límite, el orquestador debe aplicarlo antes de generar
# embeddings mediante embed.limitar_chunks().
MAX_CHUNKS = None

# Fichero JSONL donde se anota cada consulta (output/ está en .gitignore).
LOG_FILE = "output/consultas.jsonl"


# --- Contexto de visita (AEMET y horario del parque) ---
ESTACION_RETIRO = "3195"  # estación AEMET Madrid-Retiro
CODIGO_MUNICIPAL="28079"
AREA_ALERTA="72"

URL_AEMET = (
    "https://opendata.aemet.es/opendata/api/observacion/convencional/datos/estacion/"
)

BASE_URL_AEMET = "https://opendata.aemet.es/opendata/api/"

EP_OBSERVACIONES= f"observacion/convencional/datos/estacion/{ESTACION_RETIRO}"
EP_PREVISIONES= f"prediccion/especifica/municipio/horaria/{CODIGO_MUNICIPAL}"
EP_AVISOS=f"avisos_cap/ultimoelaborado/area/{AREA_ALERTA}"

TIEMPO_MAXIMO = 8  # segundos de espera por petición a AEMET

# Umbrales de viento del protocolo del Retiro 2026
# (corpus: seguridad_protocolo_alertas_retiro.pdf).
VIENTO_NARANJA_KMH = 45.0
VIENTO_ROJA_KMH = 60.0

# Horario del parque (corpus: informacion_practica_guia_visitante_retiro.pdf).
HORA_APERTURA = 6
HORA_CIERRE_INVIERNO = 22  # octubre a marzo
HORA_CIERRE_VERANO = 24  # abril a septiembre
MESES_VERANO = range(4, 10)

# El horario es hora local de Madrid, no la del servidor.
ZONA_HORARIA = "Europe/Madrid"

AVISO_NO_OFICIAL = (
    "Comparación orientativa con los umbrales del protocolo. El estado oficial "
    "del parque se publica en los paneles de los accesos y en @MADRID."
)


# --- Generación ---
# Sin calibrar todavía. 0.0 significa que la compuerta de score no descarta nada
# y la abstención recae en el centinela del prompt: es preferible a inventarse un
# umbral que silencie respuestas correctas. Calibrarlo con
# scripts/validation/calibrar_umbral.py sobre el índice real y fijarlo en .env.
SCORE_MINIMO = 0.65

# Texto fijo en español. Si el banco de preguntas crece en otros idiomas,
# convendría traducirlo según el idioma detectado en la consulta.
MENSAJE_ABSTENCION = (
    "No he encontrado esa informacion en los documentos del Parque del Retiro "
    "que tengo disponibles. Puedes consultarlo en la web municipal "
    "(madrid.es) o en esmadrid.com."
)

# --- Índice preconstruido ---
# --- Índice preconstruido ---
INDEX_URL = os.getenv(
    "INDEX_URL",
    "https://github.com/adxalex/retiro_mlops/releases/download/v1.0/chroma.zip"
)

INDEX_SHA256 = os.getenv(
    "INDEX_SHA256",
    "66a9e585f4ced91453ad52da8895fcc8b3d498c5f678c86d06569db8c4ca19d5"
)

# Límites de ejecución del agente
MAX_ITER = 6
MAX_STEPS_ESPECIALISTA = 3

# --- Interfaz Streamlit del agente ---
IMAGEN_MAX_BYTES = 5 * 1024 * 1024  # 5 MB; el valor exacto se acepta
IMAGEN_MIME_PERMITIDOS = ("image/png", "image/jpeg")
IMAGEN_ANCHO_MINIATURA = 120  # píxeles
# Primeros bytes que identifican cada formato admitido.
FIRMAS_IMAGEN = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
}
# Variables de entorno cuyo valor nunca debe llegar a la pantalla.
VARIABLES_SECRETAS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "AEMET_API_KEY")
MASCARA = "***"
# Campos de cada evento de traza que muestra el panel de depuración.
CAMPOS_TRAZA = ("ts", "origen", "nombre", "status", "preview")

# --- API HTTP ---
# Se leen del entorno: en local desde .env y en Render desde su panel.
API_KEY = os.getenv("API_KEY", "")
DATABASE_URL = os.getenv("DATABASE_URL", "")
# "or" cubre también el valor vacío de un .env copiado de .env.example.
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE") or "30")
ASK_TIMEOUT_SECONDS = float(os.getenv("ASK_TIMEOUT_SECONDS") or "60")
# Orígenes permitidos por CORS, separados por comas; vacío = ninguno.
CORS_ORIGINS = [
    origen.strip()
    for origen in os.getenv("CORS_ORIGINS", "").split(",")
    if origen.strip()
]

# Límites de entrada del contrato HTTP.
PREGUNTA_MAX_CHARS = 2000
COMENTARIO_MAX_CHARS = 500
THREAD_ID_MAX_CHARS = 64

DB_CONNECT_TIMEOUT_SECONDS = 3  # espera máxima de conexión a PostgreSQL
# Prefijos de ruta que exigen api_key.
RUTAS_PROTEGIDAS = ("/ask", "/approve", "/threads/")