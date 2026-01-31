"""
FastAPI REST API for the AI Insurance Assistant (Chatbot IA Assurance Tunisie)
Provides endpoints for chat, voice with interruptions, and health checks.
"""

import os
import re
import json
import base64
import asyncio
import struct
import uuid
import logging
from typing import Optional, List, Union
from datetime import datetime
from contextlib import asynccontextmanager
from pathlib import Path

import dotenv

logger = logging.getLogger(__name__)

# Load .env from the project root
env_path = Path(__file__).parent.parent.parent / ".env"
dotenv.load_dotenv(env_path)

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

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

from ai_insurance.crew import AiInsurance


# ============================================
# Azure GPT-Realtime Configuration
# ============================================

AZURE_REALTIME_API_KEY = os.getenv("AZURE_REALTIME_API_KEY")
AZURE_REALTIME_API_BASE = os.getenv("AZURE_REALTIME_API_BASE")


# ============================================
# Pydantic Models for Request/Response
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


class HealthResponse(BaseModel):
    """Response model for health check endpoint"""
    status: str
    voice_available: bool
    timestamp: str


class WebRTCTokenRequest(BaseModel):
    """Request model for WebRTC token endpoint"""
    voice: str = Field(default="cedar", description="Voice to use (cedar, shimmer, nova, alloy, echo, fable, onyx)")


class WebRTCTokenResponse(BaseModel):
    """Response model for WebRTC token endpoint"""
    token: str = Field(..., description="Ephemeral token for WebRTC")
    expires_at: Union[str, int] = Field(..., description="Token expiration time")
    webrtc_url: str = Field(..., description="WebRTC endpoint URL")
    ice_servers: list = Field(default_factory=list, description="ICE servers for WebRTC")


# ============================================
# Global State
# ============================================

# CrewAI instance - initialized once
crew_factory: Optional[AiInsurance] = None

# In-memory conversation storage (can be replaced with Redis)
conversation_storage: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and cleanup resources"""
    global crew_factory
    print("🚀 Initializing AI Insurance Assistant API...")
    crew_factory = AiInsurance()
    print("✅ CrewAI Insurance Assistant initialized")
    yield
    print("👋 Shutting down API...")


# ============================================
# FastAPI Application
# ============================================

app = FastAPI(
    title="AI Insurance Assistant API",
    description="Chatbot IA Assurance Tunisie - Conseil juridique sur le cadre légal des assurances (auto et CNAM)",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "*",  # Allow all origins for development
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================
# Helper Functions
# ============================================

def clean_for_speech(text: str) -> str:
    """Clean text for TTS - remove markdown, URLs, paths."""
    # Remove box/table drawing characters
    text = re.sub(r"[│┃║╎╏┆┇┊┋┌┐└┘├┤┬┴┼─━]+", " ", text)
    # Remove markdown
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'#+\s*', '', text)
    text = re.sub(r'\[(.+?)\]\(.+?\)', r'\1', text)
    text = re.sub(r'`(.+?)`', r'\1', text)
    text = re.sub(r'!\[.*?\]\(.*?\)', '', text)
    # Remove URLs
    text = re.sub(r'https?://\S+', '', text)
    # Remove file paths
    text = re.sub(r'[A-Za-z]:\\[^\s]+', '', text)
    text = re.sub(r'/[A-Za-z0-9/_-]+\.\w+', '', text)
    # Clean separators
    text = re.sub(r'\s*---+\s*', ' ', text)
    # Clean whitespace
    text = re.sub(r'\n\s*\n', '\n', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def process_question(session_id: str, username: str, question: str) -> str:
    """Process a question through the CrewAI insurance agents."""
    global crew_factory
    
    if crew_factory is None:
        crew_factory = AiInsurance()
    
    # Build conversation context from history
    conversation_context = ""
    if session_id in conversation_storage:
        history = conversation_storage[session_id][-5:]  # Last 5 exchanges
        for conv in history:
            conversation_context += f"Utilisateur: {conv['user_query']}\nAssistant: {conv['bot_response']}\n\n"
    
    inputs = {
        "question": question,
        "conversation_history": conversation_context if conversation_context else "Aucun historique précédent. C'est le début de la conversation."
    }
    
    try:
        crew = crew_factory.crew()
        result = crew.kickoff(inputs=inputs)
        output = getattr(result, "raw", str(result))
        
        # Store conversation pair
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
        print(f"❌ Error processing question: {exc}")
        return error_msg


# ============================================
# API Endpoints
# ============================================

@app.get("/", tags=["Root"])
async def root():
    """Root endpoint - API information"""
    return {
        "name": "AI Insurance Assistant API",
        "version": "1.0.0",
        "description": "Chatbot IA Assurance Tunisie - Conseil juridique sur le cadre légal des assurances",
        "endpoints": {
            "POST /api/chat": "Send a message to the AI assistant",
            "GET /api/history/{session_id}": "Get conversation history",
            "DELETE /api/history/{session_id}": "Clear conversation history",
            "GET /api/health": "Health check",
            "POST /api/realtime/token": "Get WebRTC token for voice",
            "WS /api/voice/{session_id}": "WebSocket for voice communication with interruptions",
        }
    }


@app.get("/api/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """Health check endpoint"""
    voice_available = bool(AZURE_REALTIME_API_KEY and AZURE_REALTIME_API_BASE and WEBSOCKETS_AVAILABLE)
    
    return HealthResponse(
        status="healthy",
        voice_available=voice_available,
        timestamp=datetime.now().isoformat()
    )


@app.post("/api/chat", response_model=ChatResponse, tags=["Chat"])
async def chat(request: ChatRequest):
    """
    Send a message to the AI insurance assistant.
    
    The assistant will:
    - Answer questions about Tunisian insurance law
    - Provide guidance on auto insurance and CNAM (health insurance)
    - Use RAG to retrieve relevant legal documents
    - Maintain conversation context across messages
    """
    # Generate session ID if not provided
    session_id = request.session_id or f"session_{uuid.uuid4().hex[:8]}"
    username = request.username or "Utilisateur"
    
    try:
        # Process through CrewAI in a thread pool to not block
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
        print(f"❌ Error in chat endpoint: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors du traitement de votre message: {str(e)}"
        )


@app.get("/api/history/{session_id}", response_model=ConversationHistoryResponse, tags=["History"])
async def get_history(session_id: str, limit: int = 10):
    """
    Get conversation history for a session.
    
    Args:
        session_id: The session ID to get history for
        limit: Maximum number of conversation pairs to return (default: 10)
    """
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
        print(f"❌ Error getting history: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de la récupération de l'historique: {str(e)}"
        )


@app.delete("/api/history/{session_id}", tags=["History"])
async def clear_history(session_id: str):
    """Clear conversation history for a session."""
    try:
        if session_id in conversation_storage:
            del conversation_storage[session_id]
            return {"success": True, "message": "Historique effacé avec succès"}
        return {"success": True, "message": "Aucun historique trouvé pour cette session"}
        
    except Exception as e:
        print(f"❌ Error clearing history: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Erreur lors de l'effacement de l'historique: {str(e)}"
        )


# ============================================
# WebRTC Realtime Token Endpoint
# ============================================

@app.post("/api/realtime/token", response_model=WebRTCTokenResponse, tags=["Voice"])
async def get_realtime_token(request: WebRTCTokenRequest = WebRTCTokenRequest()):
    """
    Generate an ephemeral token for WebRTC connection to Azure OpenAI Realtime.
    
    This token allows the frontend to establish a direct WebRTC connection
    for low-latency voice conversations.
    """
    if not AZURE_REALTIME_API_KEY or not AZURE_REALTIME_API_BASE:
        raise HTTPException(
            status_code=503,
            detail="Azure Realtime API not configured. Set AZURE_REALTIME_API_KEY and AZURE_REALTIME_API_BASE in .env"
        )
    
    if not HTTPX_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="httpx package not installed. Run: pip install httpx"
        )
    
    try:
        # Parse the base URL to extract the resource name
        api_base = AZURE_REALTIME_API_BASE.replace("wss://", "https://").replace("ws://", "http://")
        hostname = api_base.split("//")[1].split("/")[0]
        
        # Extract the Azure resource name
        if "cognitiveservices.azure.com" in hostname:
            azure_resource = hostname.replace(".cognitiveservices.azure.com", "")
        elif "openai.azure.com" in hostname:
            azure_resource = hostname.replace(".openai.azure.com", "")
        else:
            azure_resource = hostname.split(".")[0]
        
        # Azure OpenAI Realtime endpoints
        token_url = f"https://{azure_resource}.openai.azure.com/openai/v1/realtime/client_secrets"
        webrtc_calls_url = f"https://{azure_resource}.openai.azure.com/openai/v1/realtime/calls?api-version=2024-10-01-preview"
        
        # Extract deployment name from the original URL if available
        deployment_name = "gpt-realtime"
        if "deployment=" in AZURE_REALTIME_API_BASE:
            deployment_name = AZURE_REALTIME_API_BASE.split("deployment=")[1].split("&")[0]
        
        print(f"🔧 Azure resource: {azure_resource}")
        print(f"🔧 Token URL: {token_url}")
        print(f"🔧 Deployment: {deployment_name}")
        
        # Session configuration
        session_config = {
            "session": {
                "type": "realtime",
                "model": deployment_name,
                "instructions": """Tu es l'assistant vocal IA Assurance Tunisie.
                
                RÈGLE D'OR : ADAPTATION LINGUISTIQUE
                - Si l'utilisateur parle FRANÇAIS -> Réponds en FRANÇAIS.
                - Si l'utilisateur parle ARABE / TUNISIEN (Derja) -> Réponds en ARABE TUNISIEN.
                - Ne demande jamais quelle langue utiliser. Adapte-toi instantanément.

                MISSION :
                1. Écoute l'utilisateur.
                2. Consulte TOUJOURS 'query_insurance_assistant' pour l'expertise juridique assurance.
                3. Reformule la réponse de l'expert dans la langue détectée.

                TON ET STYLE :
                - Professionnel, calme et rassurant pour les questions d'assurance.
                - Phrases courtes, optimisées pour la synthèse vocale.

                RÈGLES TECHNIQUES :
                - NE LIS PAS de Markdown, URLs ou chemins de fichiers.
                - Dis "Je vous montre..." pour les documents.
                - Pour les références légales: cite le nom de la loi simplement.""",
                "audio": {
                    "output": {
                        "voice": request.voice,
                    },
                },
                "tools": [
                    {
                        "type": "function",
                        "name": "query_insurance_assistant",
                        "description": "Consult the insurance CrewAI expert system for legal advice on Tunisian insurance law (auto, CNAM).",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "query": {
                                    "type": "string",
                                    "description": "The user's question about insurance law or procedures."
                                }
                            },
                            "required": ["query"]
                        }
                    }
                ],
                "tool_choice": "auto",
            },
        }
        
        # Request ephemeral token
        async with httpx.AsyncClient() as client:
            response = await client.post(
                token_url,
                headers={
                    "api-key": AZURE_REALTIME_API_KEY,
                    "Content-Type": "application/json"
                },
                json=session_config,
                timeout=30.0
            )
            
            print(f"🔧 Response status: {response.status_code}")
            
            if response.status_code != 200:
                print(f"❌ Token request failed: {response.status_code} - {response.text}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to get ephemeral token: {response.text}"
                )
            
            data = response.json()
        
        # Extract token from response
        token = data.get("value", data.get("token", data.get("client_secret", {}).get("value", "")))
        
        return WebRTCTokenResponse(
            token=token,
            expires_at=data.get("expires_at", data.get("client_secret", {}).get("expires_at", "")),
            webrtc_url=webrtc_calls_url,
            ice_servers=data.get("ice_servers", [])
        )
        
    except httpx.HTTPError as e:
        print(f"❌ HTTP error getting token: {e}")
        raise HTTPException(
            status_code=502,
            detail=f"Failed to communicate with Azure: {str(e)}"
        )
    except Exception as e:
        print(f"❌ Error getting realtime token: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error generating token: {str(e)}"
        )


# ============================================
# Voice WebSocket with Interruption Support
# ============================================

class GPTRealtimeProxy:
    """
    Proxy between browser WebSocket and Azure GPT-Realtime.
    Handles bidirectional audio streaming with interruption support.
    """
    
    def __init__(self, session_id: str, client_ws: WebSocket):
        self.session_id = session_id
        self.client_ws = client_ws
        self.azure_stt_ws = None
        self.azure_tts_ws = None
        self.is_running = False
        self.is_speaking = False
        self.is_processing = False
        self.current_audio_level = 0.0
        self.has_audio_buffered = False
        
        # Audio buffer tracking for STT
        self._stt_buffer_bytes = 0
        self._min_commit_bytes = int(0.1 * 24000 * 2)  # 100ms at 24kHz PCM16
        
        # Response tracking
        self._response_lock = asyncio.Lock()
        self._current_turn_task: Optional[asyncio.Task] = None
        self._turn_seq = 0
        self.current_response_id: Optional[str] = None
        
        # Barge-in control
        self.allow_audio_during_speech = False
        self.stt_response_in_progress = False

    @staticmethod
    def _estimate_b64_decoded_size(b64: str) -> int:
        if not b64:
            return 0
        s = b64.strip()
        padding = 2 if s.endswith("==") else 1 if s.endswith("=") else 0
        return max(0, (len(s) * 3) // 4 - padding)
        
    def _build_ws_url(self) -> str:
        ws_url = AZURE_REALTIME_API_BASE.replace("https://", "wss://").replace("http://", "ws://")
        return ws_url

    async def connect_azure(self):
        """Connect to Azure GPT-Realtime WebSockets (STT + TTS)."""
        if not AZURE_REALTIME_API_KEY or not AZURE_REALTIME_API_BASE:
            raise ValueError("Azure GPT-Realtime credentials not configured")

        ws_url = self._build_ws_url()
        headers = {"api-key": AZURE_REALTIME_API_KEY}

        # STT connection: server VAD + Whisper transcription
        self.azure_stt_ws = await websockets.connect(
            ws_url,
            additional_headers=headers,
            ping_interval=20,
            ping_timeout=10
        )

        stt_session_config = {
            "type": "session.update",
            "session": {
                "modalities": ["text"],
                "instructions": "Tu es un service de transcription. Transcris uniquement l'audio utilisateur en français ou arabe. Ne réponds jamais.",
                "input_audio_format": "pcm16",
                "input_audio_transcription": {
                    "model": "whisper-1"
                },
                "turn_detection": {
                    "type": "server_vad",
                    "threshold": 0.5,
                    "prefix_padding_ms": 250,
                    "silence_duration_ms": 600
                }
            }
        }

        await self.azure_stt_ws.send(json.dumps(stt_session_config))

        while True:
            response = await self.azure_stt_ws.recv()
            data = json.loads(response)
            if data.get("type") in ["session.created", "session.updated"]:
                print(f"✅ GPT-Realtime STT session established for {self.session_id}")
                break

        # TTS connection: generate audio for CrewAI responses
        self.azure_tts_ws = await websockets.connect(
            ws_url,
            additional_headers=headers,
            ping_interval=20,
            ping_timeout=10
        )

        tts_session_config = {
            "type": "session.update",
            "session": {
                "modalities": ["text", "audio"],
                "instructions": """Tu es la VOIX d'un assistant assurance (appel téléphonique) en français.
                Tu transformes le texte reçu en paroles naturelles et professionnelles.
                
                STYLE:
                - Ton professionnel, calme et rassurant.
                - Phrases courtes, optimisées pour la synthèse vocale.
                - Ajoute des micro-pauses avec la ponctuation pour un rendu humain.
                
                FILTRAGE STRICT:
                - Ne lis jamais d'URLs http/https, ni de chemins de fichiers.
                - Ne lis pas le markdown (#, **, -, 1.), ni tableaux/métadonnées.
                - Ignore les sections comme 'FORMAT', 'SOURCE', séparateurs '---'.
                Ne dis jamais que tu filtres ou que tu réécris.""",
                "voice": "cedar",
                "output_audio_format": "pcm16",
                "turn_detection": None,
            },
        }

        await self.azure_tts_ws.send(json.dumps(tts_session_config))

        while True:
            response = await self.azure_tts_ws.recv()
            data = json.loads(response)
            if data.get("type") in ["session.created", "session.updated"]:
                print(f"✅ GPT-Realtime TTS session established for {self.session_id}")
                break
    
    def calculate_audio_level(self, audio_data: bytes) -> float:
        """Calculate RMS audio level from PCM16 data (0.0 to 1.0)."""
        try:
            samples = struct.unpack(f'{len(audio_data)//2}h', audio_data)
            if not samples:
                return 0.0
            rms = (sum(s * s for s in samples) / len(samples)) ** 0.5
            normalized = min(1.0, rms / 8000)
            return normalized
        except Exception:
            return 0.0
    
    async def _commit_and_request_transcription(self):
        """Commit audio buffer and request transcription."""
        if not self.azure_stt_ws:
            return
        if not self.has_audio_buffered:
            return
        if self._stt_buffer_bytes < self._min_commit_bytes:
            try:
                await self.azure_stt_ws.send(json.dumps({"type": "input_audio_buffer.clear"}))
            except Exception:
                pass
            self.has_audio_buffered = False
            self._stt_buffer_bytes = 0
            return

        try:
            await self.azure_stt_ws.send(json.dumps({"type": "input_audio_buffer.commit"}))
            if not self.stt_response_in_progress:
                self.stt_response_in_progress = True
                await self.azure_stt_ws.send(json.dumps({"type": "response.create"}))
            self.has_audio_buffered = False
            self._stt_buffer_bytes = 0
        except Exception as e:
            print(f"⚠️ Failed to commit audio buffer: {e}")
            try:
                await self.azure_stt_ws.send(json.dumps({"type": "input_audio_buffer.clear"}))
            except Exception:
                pass
            self.has_audio_buffered = False
            self._stt_buffer_bytes = 0

    async def _speak_text(self, text: str):
        """Convert text to speech and stream to client."""
        if not self.azure_tts_ws:
            return

        speak_text = clean_for_speech(text)
        if not speak_text:
            return

        self.is_speaking = True
        self.allow_audio_during_speech = False
        self.current_response_id = str(uuid.uuid4())
        
        # Clear STT buffer to prevent echo
        if self.azure_stt_ws:
            try:
                await self.azure_stt_ws.send(json.dumps({"type": "input_audio_buffer.clear"}))
                self.has_audio_buffered = False
                self._stt_buffer_bytes = 0
            except Exception:
                pass
        
        await self.client_ws.send_json({
            "type": "status", 
            "state": "speaking",
            "responseId": self.current_response_id
        })

        # Limit TTS duration
        max_tts_seconds = 20
        max_tts_bytes = max_tts_seconds * 24000 * 2
        spoken_bytes = 0

        msg = {
            "type": "conversation.item.create",
            "item": {
                "type": "message",
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": f"Transforme ce texte en message oral professionnel sur l'assurance. Garde l'essentiel, ton rassurant. 3-6 phrases max. Ne lis pas URLs/chemins. Texte: {speak_text}"
                    }
                ],
            },
        }
        await self.azure_tts_ws.send(json.dumps(msg))
        await self.azure_tts_ws.send(json.dumps({"type": "response.create"}))

        try:
            while self.is_running and self.azure_tts_ws:
                if not self.is_speaking:
                    break

                try:
                    response = await asyncio.wait_for(self.azure_tts_ws.recv(), timeout=0.25)
                except asyncio.TimeoutError:
                    continue

                data = json.loads(response)
                msg_type = data.get("type", "")

                if msg_type == "response.audio.delta":
                    audio_b64 = data.get("delta", "")
                    if audio_b64:
                        audio_data = base64.b64decode(audio_b64)
                        spoken_bytes += len(audio_data)
                        if spoken_bytes >= max_tts_bytes:
                            try:
                                await self.azure_tts_ws.send(json.dumps({"type": "response.cancel"}))
                            except Exception:
                                pass
                            break
                        audio_level = self.calculate_audio_level(audio_data)
                        await self.client_ws.send_json({
                            "type": "audio",
                            "data": audio_b64,
                            "level": audio_level,
                            "sampleRate": 24000,
                            "responseId": self.current_response_id
                        })
                elif msg_type == "response.done":
                    break
                elif msg_type == "error":
                    error = data.get("error", {})
                    await self.client_ws.send_json({
                        "type": "error",
                        "message": error.get("message", "Unknown error"),
                    })
                    break
        finally:
            self.is_speaking = False

    async def interrupt(self):
        """Immediately stop any ongoing TTS playback/generation (barge-in)."""
        print(f"🔴 INTERRUPT called! is_speaking was: {self.is_speaking}")
        self.is_speaking = False
        self.allow_audio_during_speech = True
        
        # Cancel Azure TTS response
        if self.azure_tts_ws:
            try:
                await self.azure_tts_ws.send(json.dumps({"type": "response.cancel"}))
            except Exception:
                pass
        
        # Notify client to stop playback
        try:
            await self.client_ws.send_json({"type": "status", "state": "listening"})
            await self.client_ws.send_json({
                "type": "control", 
                "action": "stop_playback",
                "responseId": self.current_response_id
            })
        except Exception:
            pass

    async def _handle_user_text_with_crew(self, transcript: str):
        """Process user transcript through CrewAI and speak the response."""
        async with self._response_lock:
            turn_seq = self._turn_seq
            self.is_processing = True
            try:
                await self.client_ws.send_json({"type": "status", "state": "processing"})

                session_id = f"voice_{self.session_id}"

                response_text = await asyncio.to_thread(
                    process_question,
                    session_id=session_id,
                    username="Voice User",
                    question=transcript,
                )

                # If a newer turn has started, skip this response
                if self._turn_seq != turn_seq:
                    return

                clean_response = clean_for_speech(response_text)
                await self.client_ws.send_json({
                    "type": "transcript",
                    "text": clean_response,
                    "speaker": "assistant",
                })

                await self._speak_text(clean_response)
            except asyncio.CancelledError:
                return
            except Exception as e:
                print(f"❌ CrewAI/TTS pipeline error: {e}")
                await self.client_ws.send_json({
                    "type": "error",
                    "message": str(e),
                })
            finally:
                self.is_processing = False
                self.is_speaking = False
                await self.client_ws.send_json({"type": "status", "state": "listening"})

    async def handle_azure_messages(self):
        """Process messages from Azure STT session."""
        try:
            while self.is_running and self.azure_stt_ws:
                try:
                    response = await asyncio.wait_for(self.azure_stt_ws.recv(), timeout=0.1)
                    data = json.loads(response)
                    msg_type = data.get("type", "")
                    
                    # User's speech transcription completed
                    if msg_type == "conversation.item.input_audio_transcription.completed":
                        transcript = data.get("transcript", "")
                        if transcript:
                            await self.client_ws.send_json({
                                "type": "transcript",
                                "text": transcript,
                                "speaker": "user"
                            })
                            
                            # Process through CrewAI
                            self._turn_seq += 1
                            if self._current_turn_task and not self._current_turn_task.done():
                                try:
                                    self._current_turn_task.cancel()
                                except Exception:
                                    pass
                            self._current_turn_task = asyncio.create_task(
                                self._handle_user_text_with_crew(transcript)
                            )
                    
                    # Speech started detection
                    elif msg_type == "input_audio_buffer.speech_started":
                        if self.is_speaking:
                            # User interrupted - trigger barge-in
                            await self.interrupt()
                        await self.client_ws.send_json({
                            "type": "status",
                            "state": "user_speaking"
                        })
                    
                    # Speech stopped detection
                    elif msg_type == "input_audio_buffer.speech_stopped":
                        if self.is_speaking:
                            continue
                        await self.client_ws.send_json({
                            "type": "status",
                            "state": "processing"
                        })
                        await self._commit_and_request_transcription()
                    
                    # STT response tracking
                    elif msg_type == "response.done":
                        self.stt_response_in_progress = False
                    
                    elif msg_type.startswith("response."):
                        continue
                    
                    # Error handling
                    elif msg_type == "error":
                        error = data.get("error", {})
                        error_msg = error.get("message", "Unknown error")
                        if "buffer too small" in error_msg or "active response in progress" in error_msg:
                            continue
                        await self.client_ws.send_json({
                            "type": "error",
                            "message": error_msg
                        })
                    
                except asyncio.TimeoutError:
                    continue
                except websockets.exceptions.ConnectionClosed:
                    print(f"⚠️ Azure connection closed for {self.session_id}")
                    break
                    
        except Exception as e:
            print(f"❌ Azure message handler error: {e}")
            await self.client_ws.send_json({
                "type": "error",
                "message": str(e)
            })
    
    async def forward_audio_to_azure(self, audio_b64: str):
        """Forward audio chunk from client to Azure."""
        if self.is_speaking and not self.allow_audio_during_speech:
            return
        if self.azure_stt_ws:
            msg = {
                "type": "input_audio_buffer.append",
                "audio": audio_b64
            }
            await self.azure_stt_ws.send(json.dumps(msg))
            self._stt_buffer_bytes += self._estimate_b64_decoded_size(audio_b64)
            self.has_audio_buffered = self._stt_buffer_bytes > 0
    
    async def send_text_to_azure(self, text: str):
        """Handle a text input from client (routes through CrewAI then speaks)."""
        if text:
            self._turn_seq += 1
            if self._current_turn_task and not self._current_turn_task.done():
                try:
                    self._current_turn_task.cancel()
                except Exception:
                    pass
            self._current_turn_task = asyncio.create_task(self._handle_user_text_with_crew(text))
    
    async def start(self):
        """Start the proxy connection."""
        self.is_running = True
        await self.connect_azure()
        
        # Start Azure message handler task
        asyncio.create_task(self.handle_azure_messages())
        
        await self.client_ws.send_json({
            "type": "status",
            "state": "connected",
            "message": "Connexion établie avec l'assistant vocal IA Assurance"
        })
    
    async def stop(self):
        """Stop the proxy connection."""
        self.is_running = False
        if self.azure_stt_ws:
            await self.azure_stt_ws.close()
            self.azure_stt_ws = None
        if self.azure_tts_ws:
            await self.azure_tts_ws.close()
            self.azure_tts_ws = None


class VoiceConnectionManager:
    """Manages WebSocket connections for voice calls"""
    
    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}
        self.active_proxies: dict[str, GPTRealtimeProxy] = {}
    
    async def connect(self, websocket: WebSocket, session_id: str):
        await websocket.accept()
        self.active_connections[session_id] = websocket
        print(f"🎤 Voice connection established: {session_id}")
    
    def disconnect(self, session_id: str):
        if session_id in self.active_connections:
            del self.active_connections[session_id]
            print(f"🔌 Voice connection closed: {session_id}")
        if session_id in self.active_proxies:
            del self.active_proxies[session_id]


voice_manager = VoiceConnectionManager()


@app.websocket("/api/voice/{session_id}")
async def voice_websocket(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint for real-time voice communication with interruption support.
    
    Protocol:
    - Client sends: {"type": "audio", "data": "<base64_pcm16_24khz>"} for audio chunks
    - Client sends: {"type": "text", "message": "<text>"} for text input
    - Client sends: {"type": "end"} to end session
    - Client sends: {"type": "interrupt"} to stop assistant speech immediately (barge-in)
    
    - Server sends: {"type": "audio", "data": "<base64>", "level": 0.0-1.0, "sampleRate": 24000}
    - Server sends: {"type": "transcript", "text": "<text>", "speaker": "user"|"assistant"}
    - Server sends: {"type": "status", "state": "connected"|"listening"|"user_speaking"|"processing"|"speaking"|"ended"}
    - Server sends: {"type": "error", "message": "<error_message>"}
    - Server sends: {"type": "control", "action": "stop_playback"} for barge-in
    """
    await voice_manager.connect(websocket, session_id)
    
    proxy = None
    
    try:
        # Check if Azure credentials are available
        if AZURE_REALTIME_API_KEY and AZURE_REALTIME_API_BASE and WEBSOCKETS_AVAILABLE:
            # Use GPT-Realtime proxy
            proxy = GPTRealtimeProxy(session_id, websocket)
            voice_manager.active_proxies[session_id] = proxy
            await proxy.start()
            
            # Handle client messages
            while True:
                try:
                    data = await websocket.receive_json()
                    msg_type = data.get("type", "")
                    
                    if msg_type == "end":
                        await websocket.send_json({
                            "type": "status",
                            "state": "ended",
                            "message": "Session terminée"
                        })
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
                    print(f"❌ Voice WebSocket error: {e}")
                    await websocket.send_json({
                        "type": "error",
                        "message": str(e)
                    })
        else:
            # Fallback: Text-only mode
            await websocket.send_json({
                "type": "status",
                "state": "connected",
                "mode": "text_only",
                "message": "Mode texte uniquement (GPT-Realtime non configuré)"
            })
            
            while True:
                try:
                    data = await websocket.receive_json()
                    msg_type = data.get("type", "")
                    
                    if msg_type == "end":
                        await websocket.send_json({
                            "type": "status",
                            "state": "ended"
                        })
                        break
                    
                    elif msg_type == "text":
                        text = data.get("message", "")
                        if text:
                            await websocket.send_json({
                                "type": "status",
                                "state": "processing"
                            })
                            
                            response = await asyncio.to_thread(
                                process_question,
                                session_id=f"voice_{session_id}",
                                username="Voice User",
                                question=text,
                            )
                            
                            await websocket.send_json({
                                "type": "transcript",
                                "text": response,
                                "speaker": "assistant"
                            })
                            await websocket.send_json({
                                "type": "status",
                                "state": "listening"
                            })
                    
                except WebSocketDisconnect:
                    break
                except Exception as e:
                    print(f"❌ Voice WebSocket error: {e}")
                    await websocket.send_json({
                        "type": "error",
                        "message": str(e)
                    })
                
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"❌ Voice connection error: {e}")
    finally:
        if proxy:
            await proxy.stop()
        voice_manager.disconnect(session_id)


# ============================================
# Error Handlers
# ============================================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    print(f"❌ Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "timestamp": datetime.now().isoformat()
        }
    )


# ============================================
# Entry Point
# ============================================

def run_api(host: str = "0.0.0.0", port: int = 8000, reload: bool = False):
    """Run the FastAPI server"""
    import uvicorn
    uvicorn.run(
        "ai_insurance.api:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )


if __name__ == "__main__":
    run_api()
