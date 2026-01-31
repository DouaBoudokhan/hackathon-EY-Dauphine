"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import {
  Phone,
  PhoneOff,
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  X,
  MessageSquare,
  Send,
  Loader2,
  AlertCircle,
} from "lucide-react";

interface VoiceCallProps {
  isOpen: boolean;
  onClose: () => void;
}

type CallState =
  | "idle"
  | "connecting"
  | "connected"
  | "listening"
  | "user_speaking"
  | "processing"
  | "speaking"
  | "ended"
  | "error";

interface Transcript {
  id: string;
  text: string;
  speaker: "user" | "assistant";
  timestamp: Date;
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
const WS_BASE_URL = API_BASE_URL.replace("http://", "ws://").replace("https://", "wss://");

export function VoiceCall({ isOpen, onClose }: VoiceCallProps) {
  const [callState, setCallState] = useState<CallState>("idle");
  const [isMuted, setIsMuted] = useState(false);
  const [isSpeakerOn, setIsSpeakerOn] = useState(true);
  const [transcripts, setTranscripts] = useState<Transcript[]>([]);
  const [audioLevel, setAudioLevel] = useState(0);
  const [assistantAudioLevel, setAssistantAudioLevel] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [textInput, setTextInput] = useState("");
  const [showTextInput, setShowTextInput] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const playbackQueueRef = useRef<AudioBuffer[]>([]);
  const isPlayingRef = useRef(false);
  const currentResponseIdRef = useRef<string | null>(null);
  const transcriptsEndRef = useRef<HTMLDivElement>(null);
  const currentSourceRef = useRef<AudioBufferSourceNode | null>(null);

  // Auto-scroll transcripts
  useEffect(() => {
    transcriptsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [transcripts]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      cleanup();
    };
  }, []);

  const cleanup = useCallback(() => {
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
    if (processorRef.current) {
      processorRef.current.disconnect();
      processorRef.current = null;
    }
    // Stop any playing audio source
    if (currentSourceRef.current) {
      try {
        currentSourceRef.current.stop();
        currentSourceRef.current.disconnect();
      } catch (e) { /* ignore */ }
      currentSourceRef.current = null;
    }
    if (audioContextRef.current) {
      audioContextRef.current.close();
      audioContextRef.current = null;
    }
    playbackQueueRef.current = [];
    isPlayingRef.current = false;
  }, []);

  const playAudioQueue = useCallback(async () => {
    if (isPlayingRef.current || playbackQueueRef.current.length === 0) return;
    if (!audioContextRef.current || !isSpeakerOn) return;

    isPlayingRef.current = true;

    while (playbackQueueRef.current.length > 0 && isSpeakerOn && isPlayingRef.current) {
      const buffer = playbackQueueRef.current.shift();
      if (!buffer || !audioContextRef.current) break;

      const source = audioContextRef.current.createBufferSource();
      source.buffer = buffer;
      source.connect(audioContextRef.current.destination);

      // Track current source for immediate interruption
      currentSourceRef.current = source;

      await new Promise<void>((resolve) => {
        source.onended = () => {
          if (currentSourceRef.current === source) {
            currentSourceRef.current = null;
          }
          resolve();
        };
        source.start();
      });
    }

    isPlayingRef.current = false;
    currentSourceRef.current = null;
    setAssistantAudioLevel(0);
  }, [isSpeakerOn]);

  const stopPlayback = useCallback(() => {
    // Immediately stop any currently playing audio source
    if (currentSourceRef.current) {
      try {
        currentSourceRef.current.stop();
        currentSourceRef.current.disconnect();
      } catch (e) {
        // Ignore if already stopped
      }
      currentSourceRef.current = null;
    }
    playbackQueueRef.current = [];
    isPlayingRef.current = false;
    setAssistantAudioLevel(0);
  }, []);

  const startCall = useCallback(async () => {
    setCallState("connecting");
    setErrorMessage(null);
    setTranscripts([]);

    try {
      // Initialize audio context
      audioContextRef.current = new AudioContext({ sampleRate: 24000 });

      // Get microphone access
      mediaStreamRef.current = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          sampleRate: 24000,
        },
      });

      // Generate session ID
      const sessionId = `voice_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;

      // Connect WebSocket
      const ws = new WebSocket(`${WS_BASE_URL}/api/voice/${sessionId}`);
      wsRef.current = ws;

      ws.onopen = () => {
        console.log("WebSocket connected");
        setupAudioProcessing();
      };

      ws.onmessage = async (event) => {
        const data = JSON.parse(event.data);
        handleWebSocketMessage(data);
      };

      ws.onerror = (error) => {
        console.error("WebSocket error:", error);
        setCallState("error");
        setErrorMessage("Connection error. Please try again.");
      };

      ws.onclose = () => {
        console.log("WebSocket closed");
        if (callState !== "ended" && callState !== "idle") {
          setCallState("ended");
        }
      };
    } catch (error) {
      console.error("Failed to start call:", error);
      setCallState("error");
      setErrorMessage(
        error instanceof Error ? error.message : "Failed to start call"
      );
      cleanup();
    }
  }, [callState, cleanup]);

  const isMutedRef = useRef(false);

  // Sync ref
  useEffect(() => {
    isMutedRef.current = isMuted;
  }, [isMuted]);

  // Ref to track if we recently triggered an interrupt (debounce)
  const lastInterruptTimeRef = useRef<number>(0);
  const INTERRUPT_DEBOUNCE_MS = 500;
  const BARGE_IN_THRESHOLD = 0.12;

  const setupAudioProcessing = useCallback(() => {
    if (!audioContextRef.current || !mediaStreamRef.current) return;

    const source = audioContextRef.current.createMediaStreamSource(
      mediaStreamRef.current
    );

    // Create script processor for audio capture
    const processor = audioContextRef.current.createScriptProcessor(4096, 1, 1);
    processorRef.current = processor;

    processor.onaudioprocess = (e) => {
      // Use ref to check mute state reliably without stale closures
      if (isMutedRef.current || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;

      const inputData = e.inputBuffer.getChannelData(0);

      // Calculate audio level for visualization
      let sum = 0;
      for (let i = 0; i < inputData.length; i++) {
        sum += inputData[i] * inputData[i];
      }
      const rms = Math.sqrt(sum / inputData.length);
      const normalizedLevel = Math.min(1, rms * 10);
      setAudioLevel(normalizedLevel);

      // Automatic barge-in: if user speaks loudly while assistant is playing audio
      if (isPlayingRef.current && normalizedLevel > BARGE_IN_THRESHOLD) {
        const now = Date.now();
        if (now - lastInterruptTimeRef.current > INTERRUPT_DEBOUNCE_MS) {
          lastInterruptTimeRef.current = now;
          console.log("🎤 Barge-in detected - user speaking while assistant plays");
          // Send interrupt to backend and stop local playback
          wsRef.current?.send(JSON.stringify({ type: "interrupt" }));
          stopPlayback();
        }
      }

      // Convert to PCM16
      const pcm16 = new Int16Array(inputData.length);
      for (let i = 0; i < inputData.length; i++) {
        const s = Math.max(-1, Math.min(1, inputData[i]));
        pcm16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
      }

      // Convert to base64 and send
      const base64 = btoa(
        String.fromCharCode(...new Uint8Array(pcm16.buffer))
      );
      wsRef.current.send(JSON.stringify({ type: "audio", data: base64 }));
    };

    source.connect(processor);
    processor.connect(audioContextRef.current.destination);
  }, [isMuted, stopPlayback]);

  const handleWebSocketMessage = useCallback(
    async (data: any) => {
      switch (data.type) {
        case "status":
          if (data.state === "connected") {
            setCallState("listening");
          } else if (data.state === "listening") {
            setCallState("listening");
          } else if (data.state === "user_speaking") {
            setCallState("user_speaking");
          } else if (data.state === "processing") {
            setCallState("processing");
          } else if (data.state === "speaking") {
            setCallState("speaking");
            if (data.responseId) {
              currentResponseIdRef.current = data.responseId;
            }
          } else if (data.state === "ended") {
            setCallState("ended");
          }
          break;

        case "transcript":
          setTranscripts((prev) => [
            ...prev,
            {
              id: `${Date.now()}_${Math.random()}`,
              text: data.text,
              speaker: data.speaker,
              timestamp: new Date(),
            },
          ]);
          break;

        case "audio":
          if (data.data && audioContextRef.current && isSpeakerOn) {
            try {
              // Decode base64 to PCM16
              const binaryString = atob(data.data);
              const bytes = new Uint8Array(binaryString.length);
              for (let i = 0; i < binaryString.length; i++) {
                bytes[i] = binaryString.charCodeAt(i);
              }

              // Convert PCM16 to Float32
              const pcm16 = new Int16Array(bytes.buffer);
              const float32 = new Float32Array(pcm16.length);
              for (let i = 0; i < pcm16.length; i++) {
                float32[i] = pcm16[i] / 32768;
              }

              // Create audio buffer
              const audioBuffer = audioContextRef.current.createBuffer(
                1,
                float32.length,
                24000
              );
              audioBuffer.getChannelData(0).set(float32);

              // Update audio level visualization
              if (data.level) {
                setAssistantAudioLevel(data.level);
              }

              // Add to playback queue
              playbackQueueRef.current.push(audioBuffer);
              playAudioQueue();
            } catch (error) {
              console.error("Error processing audio:", error);
            }
          }
          break;

        case "control":
          if (data.action === "stop_playback") {
            stopPlayback();
          }
          break;

        case "error":
          setErrorMessage(data.message);
          break;
      }
    },
    [isSpeakerOn, playAudioQueue, stopPlayback]
  );

  const endCall = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "end" }));
    }
    setCallState("ended");
    cleanup();
  }, [cleanup]);

  const interruptAssistant = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "interrupt" }));
      stopPlayback();
    }
  }, [stopPlayback]);

  const sendTextMessage = useCallback(() => {
    if (!textInput.trim() || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;

    wsRef.current.send(JSON.stringify({ type: "text", message: textInput }));
    setTranscripts((prev) => [
      ...prev,
      {
        id: `${Date.now()}_${Math.random()}`,
        text: textInput,
        speaker: "user",
        timestamp: new Date(),
      },
    ]);
    setTextInput("");
  }, [textInput]);

  const toggleMute = useCallback(() => {
    setIsMuted((prev) => !prev);
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getAudioTracks().forEach((track) => {
        track.enabled = isMuted;
      });
    }
  }, [isMuted]);

  const handleClose = useCallback(() => {
    if (callState !== "idle" && callState !== "ended") {
      endCall();
    }
    cleanup();
    setCallState("idle");
    onClose();
  }, [callState, endCall, cleanup, onClose]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={handleClose}
      />

      {/* Voice Call Modal */}
      <div className="relative w-full max-w-lg mx-4 bg-gradient-to-br from-slate-900 via-blue-900 to-slate-900 rounded-3xl shadow-2xl overflow-hidden">
        {/* Close Button */}
        <button
          onClick={handleClose}
          className="absolute top-4 right-4 z-10 p-2 rounded-full bg-white/10 hover:bg-white/20 transition-colors"
        >
          <X className="w-5 h-5 text-white" />
        </button>

        {/* Header */}
        <div className="relative px-6 pt-8 pb-4 text-center">
          <h2 className="text-xl font-semibold text-white mb-1">
            مساعد التأمين | Assistant Assurance
          </h2>
          <p className="text-xs text-blue-300/60 mb-2">
            🇹🇳 Parlez en français ou en arabe • تحدث بالفرنسية أو العربية
          </p>
          <p className="text-sm text-blue-200/80">
            {callState === "idle" && "Appuyez pour commencer • اضغط للبدء"}
            {callState === "connecting" && "Connexion... • جاري الاتصال"}
            {callState === "connected" && "Connecté • متصل"}
            {callState === "listening" && "À l'écoute... • في الاستماع"}
            {callState === "user_speaking" && "Vous parlez... • أنت تتحدث"}
            {callState === "processing" && "Traitement... • جاري المعالجة"}
            {callState === "speaking" && "Assistant parle... • المساعد يتحدث"}
            {callState === "ended" && "Appel terminé • انتهت المكالمة"}
            {callState === "error" && "Erreur de connexion • خطأ في الاتصال"}
          </p>
        </div>

        {/* Wave Visualization Area */}
        <div className="relative h-48 flex items-center justify-center overflow-hidden">
          {/* Background Waves */}
          <div className="absolute inset-0 flex items-center justify-center">
            <WaveVisualization
              isActive={callState === "listening" || callState === "user_speaking" || callState === "speaking"}
              userLevel={callState === "user_speaking" ? audioLevel : 0}
              assistantLevel={callState === "speaking" ? assistantAudioLevel : 0}
              state={callState}
            />
          </div>

          {/* Center Avatar */}
          <div className="relative z-10">
            <div
              className={`w-24 h-24 rounded-full flex items-center justify-center transition-all duration-300 ${callState === "speaking"
                  ? "bg-gradient-to-br from-green-400 to-emerald-600 shadow-lg shadow-green-500/50"
                  : callState === "user_speaking"
                    ? "bg-gradient-to-br from-blue-400 to-blue-600 shadow-lg shadow-blue-500/50"
                    : callState === "processing"
                      ? "bg-gradient-to-br from-yellow-400 to-orange-500 shadow-lg shadow-yellow-500/50"
                      : "bg-gradient-to-br from-slate-600 to-slate-700"
                }`}
            >
              {callState === "processing" ? (
                <Loader2 className="w-10 h-10 text-white animate-spin" />
              ) : callState === "speaking" ? (
                <Volume2 className="w-10 h-10 text-white" />
              ) : (
                <Mic className="w-10 h-10 text-white" />
              )}
            </div>

            {/* Pulse rings */}
            {(callState === "speaking" || callState === "user_speaking") && (
              <>
                <div className="absolute inset-0 rounded-full animate-ping-slow bg-current opacity-20" />
                <div className="absolute inset-0 rounded-full animate-ping-slower bg-current opacity-10" />
              </>
            )}
          </div>
        </div>

        {/* Error Message */}
        {errorMessage && (
          <div className="mx-6 mb-4 p-3 bg-red-500/20 border border-red-500/30 rounded-xl flex items-center gap-2">
            <AlertCircle className="w-5 h-5 text-red-400" />
            <span className="text-sm text-red-200">{errorMessage}</span>
          </div>
        )}

        {/* Transcripts */}
        <div className="mx-6 mb-4 h-32 overflow-y-auto rounded-xl bg-black/30 p-3 space-y-2">
          {transcripts.length === 0 ? (
            <p className="text-center text-blue-200/50 text-sm py-4">
              Conversation will appear here...
            </p>
          ) : (
            transcripts.map((t) => (
              <div
                key={t.id}
                className={`text-sm ${t.speaker === "user"
                    ? "text-blue-300 text-right"
                    : "text-green-300 text-left"
                  }`}
              >
                <span className="opacity-60 text-xs">
                  {t.speaker === "user" ? "You" : "Assistant"}:
                </span>
                <p className="mt-0.5">{t.text}</p>
              </div>
            ))
          )}
          <div ref={transcriptsEndRef} />
        </div>

        {/* Text Input (optional) */}
        {showTextInput && callState !== "idle" && callState !== "ended" && (
          <div className="mx-6 mb-4 flex gap-2">
            <input
              type="text"
              value={textInput}
              onChange={(e) => setTextInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && sendTextMessage()}
              placeholder="Type a message..."
              className="flex-1 px-4 py-2 rounded-xl bg-white/10 border border-white/20 text-white placeholder:text-white/40 focus:outline-none focus:border-blue-400"
            />
            <button
              onClick={sendTextMessage}
              disabled={!textInput.trim()}
              className="p-2 rounded-xl bg-blue-500 hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              <Send className="w-5 h-5 text-white" />
            </button>
          </div>
        )}

        {/* Controls */}
        <div className="px-6 pb-8">
          <div className="flex items-center justify-center gap-4">
            {/* Mute Button */}
            {callState !== "idle" && callState !== "ended" && (
              <button
                onClick={toggleMute}
                className={`p-4 rounded-full transition-all ${isMuted
                    ? "bg-red-500/20 text-red-400"
                    : "bg-white/10 text-white hover:bg-white/20"
                  }`}
              >
                {isMuted ? <MicOff className="w-6 h-6" /> : <Mic className="w-6 h-6" />}
              </button>
            )}

            {/* Call/End Button */}
            {callState === "idle" || callState === "ended" ? (
              <button
                onClick={startCall}
                className="p-5 rounded-full bg-gradient-to-r from-green-500 to-emerald-600 hover:from-green-600 hover:to-emerald-700 shadow-lg shadow-green-500/30 transition-all transform hover:scale-105"
              >
                <Phone className="w-8 h-8 text-white" />
              </button>
            ) : (
              <button
                onClick={endCall}
                className="p-5 rounded-full bg-gradient-to-r from-red-500 to-red-600 hover:from-red-600 hover:to-red-700 shadow-lg shadow-red-500/30 transition-all transform hover:scale-105"
              >
                <PhoneOff className="w-8 h-8 text-white" />
              </button>
            )}

            {/* Speaker Button */}
            {callState !== "idle" && callState !== "ended" && (
              <button
                onClick={() => setIsSpeakerOn((prev) => !prev)}
                className={`p-4 rounded-full transition-all ${!isSpeakerOn
                    ? "bg-red-500/20 text-red-400"
                    : "bg-white/10 text-white hover:bg-white/20"
                  }`}
              >
                {isSpeakerOn ? <Volume2 className="w-6 h-6" /> : <VolumeX className="w-6 h-6" />}
              </button>
            )}

            {/* Text Input Toggle */}
            {callState !== "idle" && callState !== "ended" && (
              <button
                onClick={() => setShowTextInput((prev) => !prev)}
                className={`p-4 rounded-full transition-all ${showTextInput
                    ? "bg-blue-500/20 text-blue-400"
                    : "bg-white/10 text-white hover:bg-white/20"
                  }`}
              >
                <MessageSquare className="w-6 h-6" />
              </button>
            )}

            {/* Interrupt Button */}
            {callState === "speaking" && (
              <button
                onClick={interruptAssistant}
                className="p-4 rounded-full bg-yellow-500/20 text-yellow-400 hover:bg-yellow-500/30 transition-all animate-pulse"
              >
                <X className="w-6 h-6" />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

// Wave Visualization Component
function WaveVisualization({
  isActive,
  userLevel,
  assistantLevel,
  state,
}: {
  isActive: boolean;
  userLevel: number;
  assistantLevel: number;
  state: CallState;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const animationRef = useRef<number>();
  const timeRef = useRef(0);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;
    const centerY = height / 2;

    const animate = () => {
      timeRef.current += 0.02;
      ctx.clearRect(0, 0, width, height);

      // Determine colors based on state
      let primaryColor = "rgba(59, 130, 246, 0.5)"; // Blue
      let secondaryColor = "rgba(59, 130, 246, 0.3)";

      if (state === "speaking") {
        primaryColor = "rgba(34, 197, 94, 0.6)"; // Green
        secondaryColor = "rgba(34, 197, 94, 0.3)";
      } else if (state === "user_speaking") {
        primaryColor = "rgba(59, 130, 246, 0.6)"; // Blue
        secondaryColor = "rgba(59, 130, 246, 0.3)";
      } else if (state === "processing") {
        primaryColor = "rgba(234, 179, 8, 0.6)"; // Yellow
        secondaryColor = "rgba(234, 179, 8, 0.3)";
      }

      const level = Math.max(userLevel, assistantLevel, 0.1);

      // Draw multiple wave layers
      for (let layer = 0; layer < 3; layer++) {
        ctx.beginPath();
        ctx.moveTo(0, centerY);

        const amplitude = (20 + level * 60) * (1 - layer * 0.25);
        const frequency = 0.02 + layer * 0.005;
        const speed = timeRef.current * (1 + layer * 0.3);

        for (let x = 0; x <= width; x++) {
          const y =
            centerY +
            Math.sin(x * frequency + speed) * amplitude +
            Math.sin(x * frequency * 2 + speed * 1.5) * (amplitude * 0.3);
          ctx.lineTo(x, y);
        }

        ctx.lineTo(width, height);
        ctx.lineTo(0, height);
        ctx.closePath();

        const gradient = ctx.createLinearGradient(0, centerY - amplitude, 0, height);
        gradient.addColorStop(0, layer === 0 ? primaryColor : secondaryColor);
        gradient.addColorStop(1, "transparent");
        ctx.fillStyle = gradient;
        ctx.fill();
      }

      // Draw center glow
      if (isActive) {
        const glowRadius = 50 + level * 30;
        const gradient = ctx.createRadialGradient(
          width / 2,
          centerY,
          0,
          width / 2,
          centerY,
          glowRadius
        );
        gradient.addColorStop(0, state === "speaking" ? "rgba(34, 197, 94, 0.3)" : "rgba(59, 130, 246, 0.3)");
        gradient.addColorStop(1, "transparent");
        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, width, height);
      }

      animationRef.current = requestAnimationFrame(animate);
    };

    animate();

    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, [isActive, userLevel, assistantLevel, state]);

  return (
    <canvas
      ref={canvasRef}
      width={400}
      height={200}
      className="w-full h-full"
    />
  );
}

export default VoiceCall;
