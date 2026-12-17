import asyncio
import hmac
import json
import logging
import os
import tempfile
import threading
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.api_core.client_options import ClientOptions
from google.cloud import documentai
from paddleocr import PPStructureV3
from starlette.concurrency import run_in_threadpool

from normalization import google_items, paddle_items

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("control-frescos-ocr")

API_TOKEN = os.getenv("OCR_API_TOKEN", "")
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
GOOGLE_PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "")
GOOGLE_LOCATION = os.getenv("GOOGLE_DOCUMENT_AI_LOCATION", "")
GOOGLE_PROCESSOR_ID = os.getenv("GOOGLE_DOCUMENT_AI_PROCESSOR_ID", "")

if len(API_TOKEN) < 32:
    raise RuntimeError("OCR_API_TOKEN must be set to a random secret of at least 32 characters.")
if MAX_UPLOAD_BYTES <= 0:
    raise RuntimeError("MAX_UPLOAD_BYTES must be greater than zero.")

app = FastAPI(title="Control Frescos PRO OCR", docs_url=None, redoc_url=None)
origins = [
    origin.strip()
    for origin in os.getenv(
        "OCR_ALLOWED_ORIGINS",
        "capacitor://localhost,http://localhost,https://localhost",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

bearer = HTTPBearer(auto_error=False)
_pipeline: PPStructureV3 | None = None
_pipeline_lock = threading.Lock()
_google_client: documentai.DocumentProcessorServiceClient | None = None


def require_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> None:
    if not credentials or credentials.scheme.lower() != "bearer" or not hmac.compare_digest(
        credentials.credentials, API_TOKEN
    ):
        raise HTTPException(status_code=401, detail="Token de acceso inválido.")


def _jsonable_result(result: Any) -> Any:
    value = getattr(result, "json", None)
    if callable(value):
        value = value()
    if value is not None:
        if isinstance(value, str):
            return json.loads(value)
        return value

    saver = getattr(result, "save_to_json", None)
    if callable(saver):
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "paddle-result.json"
            saver(str(output_path))
            return json.loads(output_path.read_text(encoding="utf-8"))
    if isinstance(result, dict):
        return result
    raise TypeError("Unsupported PaddleOCR result format.")


def _run_paddle(image: bytes, mime_type: str) -> dict[str, Any]:
    global _pipeline
    suffix = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/tiff": ".tiff",
    }[mime_type]
    with _pipeline_lock:
        if _pipeline is None:
            _pipeline = PPStructureV3(
                text_recognition_model_name="latin_PP-OCRv5_mobile_rec"
            )
        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / f"invoice-image{suffix}"
            image_path.write_bytes(image)
            results = _pipeline.predict(input=str(image_path))
            payload = [_jsonable_result(result) for result in results]
    items, raw_text = paddle_items(payload)
    return {"items": items, "raw_text": raw_text}


def _get_google_client() -> documentai.DocumentProcessorServiceClient:
    global _google_client
    if not (GOOGLE_PROJECT_ID and GOOGLE_LOCATION and GOOGLE_PROCESSOR_ID):
        raise RuntimeError("Google Document AI processor is not configured.")
    if _google_client is None:
        endpoint = f"{GOOGLE_LOCATION}-documentai.googleapis.com"
        _google_client = documentai.DocumentProcessorServiceClient(
            client_options=ClientOptions(api_endpoint=endpoint)
        )
    return _google_client


def _run_google(image: bytes, mime_type: str) -> dict[str, Any]:
    client = _get_google_client()
    name = client.processor_path(GOOGLE_PROJECT_ID, GOOGLE_LOCATION, GOOGLE_PROCESSOR_ID)
    request = documentai.ProcessRequest(
        name=name,
        raw_document=documentai.RawDocument(content=image, mime_type=mime_type),
    )
    result = client.process_document(request=request)
    items, raw_text = google_items(result.document)
    return {"items": items, "raw_text": raw_text}


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/compare", dependencies=[Depends(require_token)])
async def compare(file: UploadFile = File(...)) -> dict[str, Any]:
    mime_type = (file.content_type or "").lower()
    signatures = {
        "image/jpeg": lambda image: image.startswith(b"\xff\xd8\xff"),
        "image/png": lambda image: image.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": lambda image: len(image) >= 12 and image[:4] == b"RIFF" and image[8:12] == b"WEBP",
        "image/tiff": lambda image: image.startswith((b"II*\x00", b"MM\x00*")),
    }
    if mime_type not in signatures:
        raise HTTPException(status_code=415, detail="Formato no compatible. Usá JPG, PNG, WEBP o TIFF.")
    image = await file.read(MAX_UPLOAD_BYTES + 1)
    if not image:
        raise HTTPException(status_code=400, detail="El archivo está vacío.")
    if not signatures[mime_type](image):
        raise HTTPException(status_code=415, detail="El contenido del archivo no coincide con su formato.")
    if len(image) > MAX_UPLOAD_BYTES:
        max_megabytes = MAX_UPLOAD_BYTES / (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail=f"La imagen supera el límite permitido de {max_megabytes:g} MB.",
        )

    paddle_task = run_in_threadpool(_run_paddle, image, mime_type)
    google_task = run_in_threadpool(_run_google, image, mime_type)
    results = await asyncio.gather(paddle_task, google_task, return_exceptions=True)
    errors = [result for result in results if isinstance(result, Exception)]
    if errors:
        for error in errors:
            logger.error("OCR provider failed: %s", type(error).__name__)
        raise HTTPException(
            status_code=502,
            detail="No se pudo completar la comparación con ambos motores OCR. Verificá la configuración del servicio.",
        )
    return {"paddle": results[0], "google": results[1]}
