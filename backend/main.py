"""
Car Damage Assessment API - FastAPI Application
===============================================
AI-powered solution for Tunisian insurance companies to optimize expert time
through automated damage detection, cost estimation, and fraud detection.
Includes AI Insurance Assistant with voice support.

Run with: uvicorn main:app --reload
"""
import os
import re
import json
import base64
import asyncio
import struct
import uuid
import logging
import tempfile
import shutil
from datetime import datetime
from typing import Optional, List, Union
from contextlib import asynccontextmanager
from pathlib import Path

import dotenv

# Load BACKEND .env FIRST (for car damage detection models)
backend_env = Path(__file__).parent / ".env"
if backend_env.exists():
    dotenv.load_dotenv(backend_env, override=False)
else:
    dotenv.load_dotenv(override=False)

# Load AI Insurance .env (for CrewAI and voice features) - MUST be before importing crew
ai_insurance_env = Path(__file__).parent / "ai_insurance" / ".env"
if ai_insurance_env.exists():
    dotenv.load_dotenv(ai_insurance_env, override=True)
    print(f"✅ Loaded AI Insurance env from: {ai_insurance_env}")

from fastapi import FastAPI, File, UploadFile, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

# Optional imports for voice
try:
    import websockets
    WEBSOCKETS_AVAILABLE = True
except ImportError:
    WEBSOCKETS_AVAILABLE = False

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False

# Try to import CrewAI insurance assistant
try:
    import sys
    # Add the ai_insurance src to path
    ai_insurance_path = Path(__file__).parent / "ai_insurance" / "src"
    if str(ai_insurance_path) not in sys.path:
        sys.path.insert(0, str(ai_insurance_path))
    
    from ai_insurance.crew import AiInsurance
    CREWAI_AVAILABLE = True
    print("✅ CrewAI module loaded successfully")
except ImportError as e:
    print(f"⚠️ CrewAI import failed: {e}")
    CREWAI_AVAILABLE = False
    AiInsurance = None

from src.config import (
    DEFAULT_PARTS_THRESHOLD,
    DEFAULT_DAMAGE_THRESHOLD,
    IMAGE_EXTENSIONS
)
from src.utils import get_device, filter_to_main_car, classify_severity
from src.models import load_models, detect_parts, detect_damages
from src.services import identify_car_make_model, estimate_repair_costs, map_damage_to_parts
from src.services.visualizer import generate_visualization_images
from src.schemas import AnalysisResponse, HealthResponse

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# ============================================
# Azure GPT-Realtime Configuration
# ============================================
AZURE_REALTIME_API_KEY = os.getenv("AZURE_REALTIME_API_KEY")
AZURE_REALTIME_API_BASE = os.getenv("AZURE_REALTIME_API_BASE")

# ============================================
# Pydantic Models for Chat/Voice
# ============================================

class ChatRequest(BaseModel):
    """Request model for chat endpoint"""
    message: str = Field(..., min_length=1, description="User message/question about insurance")
    session_id: Optional[str] = Field(default=None, description="Session ID for conversation context")
    username: Optional[str] = Field(default="Utilisateur", description="Display name")


class ChatResponse(BaseModel):
    """Response model for chat endpoint"""
    response: str = Field(..., description="AI assistant response")
    session_id: str = Field(..., description="Session ID used for this conversation")
    timestamp: str = Field(..., description="Response timestamp")


class ConversationPair(BaseModel):
    """Model for a single conversation pair"""
    user_query: str
    bot_response: str
    username: str
    timestamp: str


class ConversationHistoryResponse(BaseModel):
    """Response model for conversation history endpoint"""
    session_id: str
    conversations: List[ConversationPair]
    total_count: int


class WebRTCTokenRequest(BaseModel):
    """Request model for WebRTC token endpoint"""
    voice: str = Field(default="cedar", description="Voice to use")


class WebRTCTokenResponse(BaseModel):
    """Response model for WebRTC token endpoint"""
    token: str = Field(..., description="Ephemeral token for WebRTC")
    expires_at: Union[str, int] = Field(..., description="Token expiration time")
    webrtc_url: str = Field(..., description="WebRTC endpoint URL")
    ice_servers: list = Field(default_factory=list, description="ICE servers for WebRTC")


# Global model storage
models = {
    "parts_model": None,
    "damage_model": None,
    "device": None
}

# CrewAI instance
crew_factory: Optional[object] = None

# In-memory conversation storage
conversation_storage: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load models on startup."""
    global crew_factory
    logger.info("Starting Car Damage Assessment API...")
    device = get_device()
    models["device"] = device
    
    try:
        parts_model, damage_model = load_models(device)
        models["parts_model"] = parts_model
        models["damage_model"] = damage_model
        logger.info("✅ Detection models loaded successfully!")
    except Exception as e:
        logger.error(f"Failed to load models: {e}")
        raise
    
    # Initialize CrewAI Insurance Assistant
    if CREWAI_AVAILABLE and AiInsurance:
        try:
            crew_factory = AiInsurance()
            logger.info("✅ CrewAI Insurance Assistant initialized")
        except Exception as e:
            logger.warning(f"⚠️ CrewAI initialization failed (voice/chat may not work): {e}")
            crew_factory = None
    else:
        logger.warning("⚠️ CrewAI not available - chat/voice features disabled")
    
    yield
    
    logger.info("Shutting down...")


app = FastAPI(
    title="Car Damage Assessment API",
    description="AI-powered damage assessment for Tunisian insurance companies with AI Insurance Assistant",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================
# Helper Functions for Chat/Voice
# ============================================

def clean_for_speech(text: str) -> str:
    """Clean text for TTS - remove markdown, URLs, paths."""
    text = re.sub(r"[│┃║╎╏┆┇┊┋┌┐└┘├┤┬┴┼─━]+", " ", text)
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'#+\s*', '', text)
    text = re.sub(r'\[(.+?)\]\(.+?\)', r'\1', text)
    text = re.sub(r'`(.+?)`', r'\1', text)
    text = re.sub(r'!\[.*?\]\(.*?\)', '', text)
    text = re.sub(r'https?://\S+', '', text)
    text = re.sub(r'[A-Za-z]:\\[^\s]+', '', text)
    text = re.sub(r'/[A-Za-z0-9/_-]+\.\w+', '', text)
    text = re.sub(r'\s*---+\s*', ' ', text)
    text = re.sub(r'\n\s*\n', '\n', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def process_question(session_id: str, username: str, question: str) -> str:
    """Process a question through the CrewAI insurance agents."""
    global crew_factory
    
    if not CREWAI_AVAILABLE or crew_factory is None:
        return "Le service de chat IA n'est pas disponible. Veuillez vérifier la configuration."
    
    # Build conversation context from history
    conversation_context = ""
    if session_id in conversation_storage:
        history = conversation_storage[session_id][-5:]
        for conv in history:
            conversation_context += f"Utilisateur: {conv['user_query']}\nAssistant: {conv['bot_response']}\n\n"
    
    # Initialize inputs with required template variables
    inputs = {
        "question_utilisateur": question,
        "conversation_history": conversation_context if conversation_context else "Aucun historique précédent.",
        "current_year": str(datetime.now().year),
        "urls_suggerees": "",
        "sources_pre_scrapees": ""
    }
    
    try:
        crew = crew_factory.crew()
        result = crew.kickoff(inputs=inputs)
        output = getattr(result, "raw", str(result))
        
        if session_id not in conversation_storage:
            conversation_storage[session_id] = []
        
        conversation_storage[session_id].append({
            "user_query": question,
            "bot_response": output,
            "username": username,
            "timestamp": datetime.now().isoformat()
        })
        
        return output
        
    except Exception as exc:
        error_msg = f"Une erreur est survenue lors du traitement: {str(exc)}"
        logger.error(f"❌ Error processing question: {exc}")
        return error_msg


def validate_image(file: UploadFile) -> None:
    """Validate uploaded image file."""
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Supported: {', '.join(IMAGE_EXTENSIONS)}"
        )


async def save_upload_file(upload_file: UploadFile) -> str:
    """Save uploaded file to temp directory and return path."""
    ext = os.path.splitext(upload_file.filename)[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        shutil.copyfileobj(upload_file.file, tmp)
        return tmp.name


# ============================================
# Root & Health Endpoints
# ============================================

@app.get("/", tags=["Root"])
async def root():
    """Root endpoint - API information"""
    return {
        "name": "Car Damage Assessment + AI Insurance Assistant API",
        "version": "1.0.0",
        "description": "AI-powered damage assessment and insurance assistant for Tunisia",
        "endpoints": {
            "Image Analysis": {
                "POST /analyze": "Full damage analysis with cost estimation",
                "POST /detect/parts": "Detect car parts only",
                "POST /detect/damage": "Detect damages only",
                "POST /identify/car": "Identify car make/model"
            },
            "AI Insurance Chat": {
                "POST /api/chat": "Send a message to the AI assistant",
                "GET /api/history/{session_id}": "Get conversation history",
                "DELETE /api/history/{session_id}": "Clear conversation history"
            },
            "Voice": {
                "POST /api/realtime/token": "Get WebRTC token for voice",
                "WS /api/voice/{session_id}": "WebSocket for voice communication"
            },
            "Health": {
                "GET /health": "Health check"
            }
        }
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        models_loaded=models["parts_model"] is not None and models["damage_model"] is not None,
        device=models["device"] or "not initialized"
    )


@app.get("/api/health", tags=["Health"])
async def api_health_check():
    """Extended health check with voice availability."""
    voice_available = bool(AZURE_REALTIME_API_KEY and AZURE_REALTIME_API_BASE and WEBSOCKETS_AVAILABLE)
    
    return {
        "status": "healthy",
        "models_loaded": models["parts_model"] is not None,
        "crew_ai_available": CREWAI_AVAILABLE and crew_factory is not None,
        "voice_available": voice_available,
        "timestamp": datetime.now().isoformat()
    }


# ============================================
# Chat Endpoints
# ============================================

@app.post("/api/chat", response_model=ChatResponse, tags=["Chat"])
async def chat(request: ChatRequest):
    """Send a message to the AI insurance assistant."""
    session_id = request.session_id or f"session_{uuid.uuid4().hex[:8]}"
    username = request.username or "Utilisateur"
    
    try:
        response = await asyncio.to_thread(
            process_question,
            session_id=session_id,
            username=username,
            question=request.message
        )
        
        return ChatResponse(
            response=response,
            session_id=session_id,
            timestamp=datetime.now().isoformat()
        )
        
    except Exception as e:
        logger.error(f"❌ Error in chat endpoint: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors du traitement de votre message: {str(e)}"
        )


@app.get("/api/history/{session_id}", response_model=ConversationHistoryResponse, tags=["History"])
async def get_history(session_id: str, limit: int = 10):
    """Get conversation history for a session."""
    try:
        conversations = conversation_storage.get(session_id, [])[-limit:]
        
        conversation_pairs = [
            ConversationPair(
                user_query=conv.get("user_query", ""),
                bot_response=conv.get("bot_response", ""),
                username=conv.get("username", "Unknown"),
                timestamp=conv.get("timestamp", "")
            )
            for conv in conversations
        ]
        
        return ConversationHistoryResponse(
            session_id=session_id,
            conversations=conversation_pairs,
            total_count=len(conversation_pairs)
        )
        
    except Exception as e:
        logger.error(f"❌ Error getting history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/history/{session_id}", tags=["History"])
async def clear_history(session_id: str):
    """Clear conversation history for a session."""
    if session_id in conversation_storage:
        del conversation_storage[session_id]
    return {"success": True, "message": "Historique effacé"}


# ============================================
# WebRTC Token Endpoint
# ============================================

@app.post("/api/realtime/token", response_model=WebRTCTokenResponse, tags=["Voice"])
async def get_realtime_token(request: WebRTCTokenRequest = WebRTCTokenRequest()):
    """Generate an ephemeral token for WebRTC connection to Azure OpenAI Realtime."""
    if not AZURE_REALTIME_API_KEY or not AZURE_REALTIME_API_BASE:
        raise HTTPException(status_code=503, detail="Azure Realtime API not configured")
    
    if not HTTPX_AVAILABLE:
        raise HTTPException(status_code=503, detail="httpx package not installed")
    
    try:
        api_base = AZURE_REALTIME_API_BASE.replace("wss://", "https://").replace("ws://", "http://")
        hostname = api_base.split("//")[1].split("/")[0]
        
        if "cognitiveservices.azure.com" in hostname:
            azure_resource = hostname.replace(".cognitiveservices.azure.com", "")
        elif "openai.azure.com" in hostname:
            azure_resource = hostname.replace(".openai.azure.com", "")
        else:
            azure_resource = hostname.split(".")[0]
        
        token_url = f"https://{azure_resource}.openai.azure.com/openai/v1/realtime/client_secrets"
        webrtc_calls_url = f"https://{azure_resource}.openai.azure.com/openai/v1/realtime/calls?api-version=2024-10-01-preview"
        
        deployment_name = "gpt-realtime"
        if "deployment=" in AZURE_REALTIME_API_BASE:
            deployment_name = AZURE_REALTIME_API_BASE.split("deployment=")[1].split("&")[0]
        
        session_config = {
            "session": {
                "type": "realtime",
                "model": deployment_name,
                "instructions": """Tu es l'assistant vocal IA Assurance Tunisie.
                Si l'utilisateur parle FRANÇAIS -> Réponds en FRANÇAIS.
                Si l'utilisateur parle ARABE / TUNISIEN -> Réponds en ARABE TUNISIEN.""",
                "audio": {"output": {"voice": request.voice}},
                "tools": [{
                    "type": "function",
                    "name": "query_insurance_assistant",
                    "description": "Consult the insurance CrewAI expert system.",
                    "parameters": {
                        "type": "object",
                        "properties": {"query": {"type": "string"}},
                        "required": ["query"]
                    }
                }],
                "tool_choice": "auto",
            },
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                token_url,
                headers={"api-key": AZURE_REALTIME_API_KEY, "Content-Type": "application/json"},
                json=session_config,
                timeout=30.0
            )
            
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail=f"Token request failed: {response.text}")
            
            data = response.json()
        
        token = data.get("value", data.get("token", data.get("client_secret", {}).get("value", "")))
        
        return WebRTCTokenResponse(
            token=token,
            expires_at=data.get("expires_at", data.get("client_secret", {}).get("expires_at", "")),
            webrtc_url=webrtc_calls_url,
            ice_servers=data.get("ice_servers", [])
        )
        
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Failed to communicate with Azure: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating token: {str(e)}")


# ============================================
# Voice WebSocket with Interruption Support
# ============================================

class GPTRealtimeProxy:
    """Proxy between browser WebSocket and Azure GPT-Realtime (Single Socket / Full Duplex)."""
    
    def __init__(self, session_id: str, client_ws: WebSocket):
        self.session_id = session_id
        self.client_ws = client_ws
        self.azure_ws = None
        self.is_running = False
        self.is_speaking = False  # Track if assistant is generating audio
        self.current_response_id: Optional[str] = None
        
        # Audio buffer settings
        self.sample_rate = 24000
        self.channels = 1
        
    @staticmethod
    def _build_ws_url() -> str:
        return AZURE_REALTIME_API_BASE.replace("https://", "wss://").replace("http://", "ws://")

    async def connect_azure(self):
        """Connect to Azure GPT-Realtime (Single Socket)."""
        if not AZURE_REALTIME_API_KEY or not AZURE_REALTIME_API_BASE:
            raise ValueError("Azure GPT-Realtime credentials not configured")

        ws_url = self._build_ws_url()
        headers = {"api-key": AZURE_REALTIME_API_KEY}

        self.azure_ws = await websockets.connect(
            ws_url, 
            additional_headers=headers, 
            ping_interval=20, 
            ping_timeout=10
        )

        # INSURANCE PROMPT (Adapted from original but optimized)
        # Note: We do NOT use the SAMU prompt as requested.
        system_instructions = """Tu es un Assistant Assurance Intelligent (Voice Mode).
        - Rôle: Expert poli, empathique et professionnel.
        - Tâche: Répondre aux questions sur les contrats, sinistres et procédures d'assurance.
        - STRICTEMENT SUR LA LANGUE:
          - Si l'utilisateur parle Français: Réponds en Français.
          - Si l'utilisateur parle Arabe (Standard ou Dialecte): Réponds en ARABE TUNISIEN (Derja).
          - Ne change jamais de langue sans raison.
        - Ton: Rassurant, clair, direct.
        - Règles orales:
          - Fais des phrases courtes (pas de listes à puces orales).
          - Ne lis jamais les URLs, IDs, ou chemins de fichiers.
          - Si une question est trop complexe, propose de basculer sur le chat écrit.
        """

        # Session Configuration (Single Socket Full Duplex)
        session_config = {
            "type": "session.update",
            "session": {
                "modalities": ["text", "audio"],
                "instructions": system_instructions,
                "voice": "cedar",  # Warm male voice
                "input_audio_format": "pcm16",
                "output_audio_format": "pcm16",
                "input_audio_transcription": {
                    "model": "whisper-1"
                },
                "turn_detection": {
                    "type": "server_vad",
                    "threshold": 0.6,  # 0.6 from user snippet (proven to work for them)
                    "prefix_padding_ms": 350,
                    "silence_duration_ms": 900
                },
                "input_audio_noise_reduction": {
                    "type": "far_field"  # Enabled as in user snippet
                },
                "tools": [
                    {
                        "type": "function",
                        "name": "ask_insurance_crew",
                        "description": "Utiliser cet outil pour TOUTE question spécifique sur l'assurance, les contrats, la législation ou les offres. Ne réponds PAS toi-même aux questions d'assurance, utilise cet outil.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "query": {"type": "string", "description": "La question complète de l'utilisateur"}
                            },
                            "required": ["query"]
                        }
                    }
                ],
                "tool_choice": "auto", 
            }
        }
        
        await self.azure_ws.send(json.dumps(session_config))

        # Wait for session creation
        while True:
            response = await self.azure_ws.recv()
            data = json.loads(response)
            if data.get("type") in ["session.created", "session.updated"]:
                logger.info(f"✅ GPT-Realtime Session Established (Single Socket) for {self.session_id}")
                break

    async def start(self):
        """Start the proxy (connect and spawn receive loop)."""
        self.is_running = True
        await self.connect_azure()
        # Spawn the receive loop as a background task
        asyncio.create_task(self._azure_receive_loop())
        await self.client_ws.send_json({"type": "status", "state": "listening"})

    async def _azure_receive_loop(self):
        """Background task to handle messages from Azure."""
        try:
            while self.is_running and self.azure_ws:
                try:
                    message = await self.azure_ws.recv()
                    data = json.loads(message)
                    msg_type = data.get("type", "")

                    if msg_type == "response.audio.delta":
                        delta = data.get("delta", "")
                        if delta:
                            await self.client_ws.send_json({
                                "type": "audio",
                                "data": delta,
                                "sampleRate": 24000
                            })

                    elif msg_type == "conversation.item.input_audio_transcription.completed":
                        transcript = data.get("transcript", "")
                        if transcript:
                            logger.info(f"User transcript: {transcript}")
                            await self.client_ws.send_json({
                                "type": "transcript",
                                "text": transcript,
                                "speaker": "user"
                            })
                            # Determine intent? For now just show it.
                            
                    elif msg_type == "response.audio_transcript.done":
                        text = data.get("transcript", "")
                        if text:
                            await self.client_ws.send_json({
                                "type": "transcript",
                                "text": text,
                                "speaker": "assistant"
                            })

                    elif msg_type == "input_audio_buffer.speech_started":
                        await self.client_ws.send_json({"type": "status", "state": "user_speaking"})
                        await self.client_ws.send_json({"type": "control", "action": "interrupt"})

                    elif msg_type == "response.function_call_arguments.done":
                        # Tool call triggered
                        call_id = data.get("call_id")
                        args = json.loads(data.get("arguments", "{}"))
                        function_name = data.get("name")
                        
                        if function_name == "ask_insurance_crew":
                            query = args.get("query")
                            logger.info(f"🛠️ Tool Call: ask_insurance_crew query='{query}'")
                            
                            # Notify client we are looking up info
                            await self.client_ws.send_json({"type": "status", "state": "processing"})
                            
                            # Execute CrewAI in thread
                            try:
                                result = await asyncio.to_thread(
                                    process_question,
                                    f"voice_{self.session_id}",
                                    "Voice User",
                                    query
                                )
                            except Exception as e:
                                result = f"Erreur lors de la recherche: {str(e)}"

                            # Send Output
                            await self.azure_ws.send(json.dumps({
                                "type": "conversation.item.create",
                                "item": {
                                    "type": "function_call_output",
                                    "call_id": call_id,
                                    "output": result
                                }
                            }))
                            # Trigger response generation based on tool output
                            await self.azure_ws.send(json.dumps({"type": "response.create"}))

                    elif msg_type == "response.created":
                        self.is_speaking = True
                    
                    elif msg_type == "response.done":
                        self.is_speaking = False
                        await self.client_ws.send_json({"type": "status", "state": "listening"})
                        
                    elif msg_type == "error":
                        self.is_speaking = False
                        logger.error(f"Azure Error: {data.get('error')}")

                except websockets.exceptions.ConnectionClosed:
                    logger.info("Azure WebSocket closed")
                    break
                except Exception as e:
                    logger.error(f"Error in Azure loop: {e}")
                    break
        except Exception as e:
            logger.error(f"Receive loop fatal error: {e}")
        finally:
            self.is_running = False

    async def forward_audio_to_azure(self, audio_b64: str):
        """Forward audio chunk from client to Azure."""
        # ECHO GATING: Ignore audio while AI is speaking to prevent self-interruption
        if not self.azure_ws or not self.is_running:
            return
            
        if self.is_speaking:
            return

        # audio_b64 is already base64 from client
        msg = {
            "type": "input_audio_buffer.append",
            "audio": audio_b64
        }
        try:
            await self.azure_ws.send(json.dumps(msg))
        except Exception as e:
            logger.error(f"Error forwarding audio: {e}")

    async def send_text_to_azure(self, text: str):
        """Send text message to Azure (as user)."""
        if not self.azure_ws or not self.is_running:
            return

        msg = {
            "type": "conversation.item.create",
            "item": {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": text}]
            }
        }
        await self.azure_ws.send(json.dumps(msg))
        await self.azure_ws.send(json.dumps({"type": "response.create"}))

    async def interrupt(self):
        """Manual interruption signal from client."""
        if not self.azure_ws:
            return
        await self.azure_ws.send(json.dumps({"type": "response.cancel"}))
        await self.client_ws.send_json({"type": "status", "state": "listening"})

    async def stop(self):
        """Stop the proxy."""
        self.is_running = False
        if self.azure_ws:
            await self.azure_ws.close()


class VoiceConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}
        self.active_proxies: dict[str, GPTRealtimeProxy] = {}
    
    async def connect(self, websocket: WebSocket, session_id: str):
        await websocket.accept()
        self.active_connections[session_id] = websocket
        logger.info(f"🎤 Voice connection established: {session_id}")
    
    def disconnect(self, session_id: str):
        self.active_connections.pop(session_id, None)
        self.active_proxies.pop(session_id, None)
        logger.info(f"🔌 Voice connection closed: {session_id}")


voice_manager = VoiceConnectionManager()


@app.websocket("/api/voice/{session_id}")
async def voice_websocket(websocket: WebSocket, session_id: str):
    """WebSocket endpoint for real-time voice communication with interruption support."""
    await voice_manager.connect(websocket, session_id)
    
    proxy = None
    
    try:
        if AZURE_REALTIME_API_KEY and AZURE_REALTIME_API_BASE and WEBSOCKETS_AVAILABLE:
            proxy = GPTRealtimeProxy(session_id, websocket)
            voice_manager.active_proxies[session_id] = proxy
            await proxy.start()
            
            while True:
                try:
                    data = await websocket.receive_json()
                    msg_type = data.get("type", "")
                    
                    if msg_type == "end":
                        await websocket.send_json({"type": "status", "state": "ended"})
                        break
                    elif msg_type == "audio":
                        audio_data = data.get("data", "")
                        if audio_data:
                            await proxy.forward_audio_to_azure(audio_data)
                    elif msg_type == "text":
                        text = data.get("message", "")
                        if text:
                            await proxy.send_text_to_azure(text)
                    elif msg_type == "interrupt":
                        await proxy.interrupt()
                    
                except WebSocketDisconnect:
                    break
                except Exception as e:
                    logger.error(f"Voice WebSocket error: {e}")
                    await websocket.send_json({"type": "error", "message": str(e)})
        else:
            # Fallback: Text-only mode
            await websocket.send_json({"type": "status", "state": "connected", "mode": "text_only"})
            
            while True:
                try:
                    data = await websocket.receive_json()
                    msg_type = data.get("type", "")
                    
                    if msg_type == "end":
                        await websocket.send_json({"type": "status", "state": "ended"})
                        break
                    elif msg_type == "text":
                        text = data.get("message", "")
                        if text:
                            await websocket.send_json({"type": "status", "state": "processing"})
                            response = await asyncio.to_thread(process_question, f"voice_{session_id}", "Voice User", text)
                            await websocket.send_json({"type": "transcript", "text": response, "speaker": "assistant"})
                            await websocket.send_json({"type": "status", "state": "listening"})
                    
                except WebSocketDisconnect:
                    break
                except Exception as e:
                    await websocket.send_json({"type": "error", "message": str(e)})
                
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"Voice connection error: {e}")
    finally:
        if proxy:
            await proxy.stop()
        voice_manager.disconnect(session_id)


# ============================================
# Image Analysis Endpoints
# ============================================


@app.post("/analyze", tags=["Image Analysis"])
async def analyze_image(
    file: UploadFile = File(...),
    parts_threshold: float = Query(DEFAULT_PARTS_THRESHOLD, ge=0.0, le=1.0),
    damage_threshold: float = Query(DEFAULT_DAMAGE_THRESHOLD, ge=0.0, le=1.0),
    focus_main_car: bool = Query(True),
    # Optional user inputs
    car_model: Optional[str] = Query(None, description="User-provided car model (e.g., 'Toyota Camry')"),
    fabrication_year: Optional[str] = Query(None, description="User-provided fabrication/manufacture year (e.g., '2019')"),
    user_description: Optional[str] = Query(None, description="User's description of the damage/accident"),
    user_declared_cost: Optional[float] = Query(None, ge=0, description="User's declared/estimated repair cost in TND")
):
    """
    Full damage analysis - detects parts, damages, maps them, and estimates costs.
    
    Optional user inputs for fraud detection:
    - car_model: If provided, will be used instead of AI detection
    - fabrication_year: If provided, will be used instead of AI detection
    - user_description: User's account of the damage for comparison
    - user_declared_cost: User's estimated cost for fraud comparison
    """
    validate_image(file)
    tmp_path = await save_upload_file(file)
    
    try:
        import cv2
        img = cv2.imread(tmp_path)
        if img is None:
            raise HTTPException(status_code=400, detail="Failed to read image")
        img_shape = img.shape[:2]
        
        # Identify car (use user input if provided, otherwise AI detection)
        logger.info("Identifying car make and model...")
        car_info = identify_car_make_model(tmp_path)
        
        # Override with user-provided data if available
        user_provided_car = False
        if car_model:
            # Parse car_model (could be "Make Model" format)
            parts = car_model.strip().split(' ', 1)
            if len(parts) >= 2:
                car_info['make'] = parts[0]
                car_info['model'] = parts[1]
            else:
                car_info['model'] = car_model
            car_info['confidence'] = 'user_provided'
            user_provided_car = True
        if fabrication_year:
            car_info['year'] = fabrication_year
            if not user_provided_car:
                car_info['confidence'] = 'user_provided_year'
        
        # Detect parts
        part_detections = detect_parts(tmp_path, models["parts_model"], parts_threshold)
        
        if focus_main_car and len(part_detections) > 0:
            part_detections = filter_to_main_car(part_detections, img_shape)

        # Remove masks from parts response (not JSON serializable)
        parts_for_response = [{k: v for k, v in d.items() if k != 'mask'} for d in part_detections]
        
        # Detect damages
        damage_detections = detect_damages(tmp_path, models["damage_model"], damage_threshold)
        
        # Remove masks from response (not JSON serializable)
        damages_for_response = [{k: v for k, v in d.items() if k != 'mask'} for d in damage_detections]
        
        # Map damages to parts
        damage_mappings = map_damage_to_parts(damage_detections, part_detections)
        
        # Calculate severity
        total_damage_percentage = sum(d.get('mask_percentage', 0) for d in damage_detections)
        severity = classify_severity(damage_mappings, total_damage_percentage)
        
        # Generate visualization images
        logger.info("Generating visualization images...")
        visualizations = generate_visualization_images(
            image_path=tmp_path,
            parts=part_detections,
            damages=damage_detections,  # Pass with masks for overlay
            damage_mappings=damage_mappings
        )
        
        # Estimate costs if damages found
        cost_estimate = None
        fraud_analysis = None
        if len(damage_detections) > 0:
            logger.info("Estimating repair costs...")
            cost_estimate = estimate_repair_costs(
                car_info=car_info,
                damage_mappings=damage_mappings,
                damages_detected=damages_for_response,
                user_description=user_description,
                user_declared_cost=user_declared_cost
            )
            
            # Extract fraud analysis if user declared cost was provided
            if user_declared_cost and cost_estimate and 'cost_summary' in cost_estimate:
                ai_cost = cost_estimate['cost_summary'].get('total_estimated_cost_tnd', 0)
                cost_difference = user_declared_cost - ai_cost
                cost_difference_percent = (cost_difference / ai_cost * 100) if ai_cost > 0 else 0
                
                fraud_analysis = {
                    'user_declared_cost_tnd': user_declared_cost,
                    'ai_estimated_cost_tnd': ai_cost,
                    'cost_difference_tnd': round(cost_difference, 2),
                    'cost_difference_percent': round(cost_difference_percent, 2),
                    'risk_level': 'HIGH' if abs(cost_difference_percent) > 50 else 'MEDIUM' if abs(cost_difference_percent) > 25 else 'LOW',
                    'flags': []
                }
                
                if cost_difference_percent > 50:
                    fraud_analysis['flags'].append(f'User declared cost is {cost_difference_percent:.1f}% higher than AI estimate')
                elif cost_difference_percent > 25:
                    fraud_analysis['flags'].append(f'User declared cost is {cost_difference_percent:.1f}% higher than AI estimate - review recommended')
                elif cost_difference_percent < -25:
                    fraud_analysis['flags'].append(f'User declared cost is {abs(cost_difference_percent):.1f}% lower than AI estimate - possible underreporting')
        
        return {
            "image_name": file.filename,
            "image_shape": {"height": img_shape[0], "width": img_shape[1]},
            "car_identification": {
                "make": car_info.get('make', 'Unknown'),
                "model": car_info.get('model', 'Unknown'),
                "year": car_info.get('year', 'Unknown'),
                "confidence": car_info.get('confidence', 'unknown')
            },
            "user_input": {
                "car_model": car_model,
                "fabrication_year": fabrication_year,
                "user_description": user_description,
                "user_declared_cost": user_declared_cost
            },
            "parts_detected": parts_for_response,
            "damages_detected": damages_for_response,
            "damage_mappings": damage_mappings,
            "cost_estimate": cost_estimate,
            "fraud_analysis": fraud_analysis,
            "visualizations": {
                "parts_image": visualizations.get('parts_image'),
                "damage_image": visualizations.get('damage_image'),
                "combined_image": visualizations.get('combined_image')
            },
            "expert_review": {
                "status": "pending",
                "expert_notes": None,
                "adjusted_cost": None,
                "reviewed_by": None,
                "reviewed_at": None
            },
            "analysis_phases": [
                {"phase": 1, "name": "Car Identification", "status": "completed", "description": "Identified vehicle make, model, and year using AI vision" if not car_model else "Used user-provided vehicle information"},
                {"phase": 2, "name": "Parts Detection", "status": "completed", "description": f"Detected {len(part_detections)} car parts using YOLO model"},
                {"phase": 3, "name": "Damage Detection", "status": "completed", "description": f"Found {len(damage_detections)} damage areas using segmentation"},
                {"phase": 4, "name": "Damage Mapping", "status": "completed", "description": f"Mapped damages to {len(set(m['part_name'] for m in damage_mappings if m['part_name'] != 'unknown'))} affected parts"},
                {"phase": 5, "name": "Cost Estimation", "status": "completed" if cost_estimate else "skipped", "description": "Estimated repair costs in TND with fraud analysis" if cost_estimate else "No damages detected - cost estimation skipped"},
                {"phase": 6, "name": "Fraud Analysis", "status": "completed" if fraud_analysis else "skipped", "description": f"Risk level: {fraud_analysis['risk_level']}" if fraud_analysis else "No user declared cost provided for comparison"}
            ],
            "summary": {
                "total_parts": len(part_detections),
                "total_damages": len(damage_detections),
                "total_damage_percentage": round(total_damage_percentage, 4),
                "severity": severity,
                "unique_damage_types": list(set(d['class'] for d in damage_detections)),
                "affected_parts": list(set(m['part_name'] for m in damage_mappings if m['part_name'] != 'unknown'))
            },
            "timestamp": datetime.now().isoformat()
        }
        
    finally:
        os.unlink(tmp_path)


@app.post("/detect/parts", tags=["Image Analysis"])
async def detect_parts_only(
    file: UploadFile = File(...),
    threshold: float = Query(DEFAULT_PARTS_THRESHOLD, ge=0.0, le=1.0)
):
    """Detect car parts only."""
    validate_image(file)
    tmp_path = await save_upload_file(file)
    
    try:
        detections = detect_parts(tmp_path, models["parts_model"], threshold)
        parts_for_response = [{k: v for k, v in d.items() if k != 'mask'} for d in detections]
        return {
            "image_name": file.filename,
            "parts_detected": parts_for_response,
            "total_parts": len(detections),
            "timestamp": datetime.now().isoformat()
        }
    finally:
        os.unlink(tmp_path)


@app.post("/detect/damage", tags=["Image Analysis"])
async def detect_damage_only(
    file: UploadFile = File(...),
    threshold: float = Query(DEFAULT_DAMAGE_THRESHOLD, ge=0.0, le=1.0)
):
    """Detect damages only."""
    validate_image(file)
    tmp_path = await save_upload_file(file)
    
    try:
        detections = detect_damages(tmp_path, models["damage_model"], threshold)
        damages_for_response = [{k: v for k, v in d.items() if k != 'mask'} for d in detections]
        
        return {
            "image_name": file.filename,
            "damages_detected": damages_for_response,
            "total_damages": len(detections),
            "timestamp": datetime.now().isoformat()
        }
    finally:
        os.unlink(tmp_path)


@app.post("/identify/car", tags=["Image Analysis"])
async def identify_car(file: UploadFile = File(...)):
    """Identify car make, model, and year using GPT-4o Vision."""
    validate_image(file)
    tmp_path = await save_upload_file(file)
    
    try:
        car_info = identify_car_make_model(tmp_path)
        return {
            "image_name": file.filename,
            "car_identification": car_info,
            "timestamp": datetime.now().isoformat()
        }
    finally:
        os.unlink(tmp_path)


# ============================================
# Error Handlers
# ============================================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    logger.error(f"❌ Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "timestamp": datetime.now().isoformat()
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
