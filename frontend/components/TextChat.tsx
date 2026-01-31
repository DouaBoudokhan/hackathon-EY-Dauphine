"use client";

import { useState, useEffect, useRef } from "react";
import { Send, MessageSquare, X, Minimize2, Maximize2, Sparkles, AlertCircle, Scale, FileText, Info } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { sendChatMessage } from "@/lib/api";
import ReactMarkdown from "react-markdown";

interface Message {
    id: string;
    text: string;
    sender: "user" | "assistant";
    timestamp: Date;
}

export function TextChat() {
    const [isOpen, setIsOpen] = useState(false);
    const [isExpanded, setIsExpanded] = useState(false);
    const [messages, setMessages] = useState<Message[]>([
        {
            id: "welcome",
            text: "## Bonjour ! 👋\n\nJe suis votre **Assistant IA Assurance Tunisie**. Je suis expert en **Assurance Automobile** et je peux vous aider sur :\n\n- 🚗 **Sinistres & Accidents**\n- ⚖️ **Cadre Réglementaire (Lois & Décrets Auto)**\n- 📋 **Procédures de Déclaration et Délais**\n- ⚙️ **Conformité & Obligations Légales**\n\nComment puis-je vous éclairer sur votre assurance auto aujourd'hui ?",
            sender: "assistant",
            timestamp: new Date(),
        },
    ]);
    const [inputValue, setInputValue] = useState("");
    const [isTyping, setIsTyping] = useState(false);
    const [sessionId, setSessionId] = useState<string>("");
    const messagesEndRef = useRef<HTMLDivElement>(null);

    // Auto-scroll
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages, isTyping]);

    // Initialize session ID
    useEffect(() => {
        if (isOpen && !sessionId) {
            setSessionId(`text_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`);
        }
    }, [isOpen, sessionId]);

    const handleSend = async () => {
        if (!inputValue.trim()) return;

        const userMessageText = inputValue.trim();
        setInputValue("");

        // Add User Message locally
        const newUserMsg: Message = {
            id: Date.now().toString(),
            text: userMessageText,
            sender: "user",
            timestamp: new Date()
        };
        setMessages(prev => [...prev, newUserMsg]);
        setIsTyping(true);

        try {
            const response = await sendChatMessage({
                message: userMessageText,
                session_id: sessionId,
                username: "Utilisateur"
            });

            const assistantMsg: Message = {
                id: Date.now().toString() + "_ai",
                text: response.response,
                sender: "assistant",
                timestamp: new Date()
            };
            setMessages(prev => [...prev, assistantMsg]);
        } catch (error) {
            console.error("Chat error:", error);
            const errorMsg: Message = {
                id: Date.now().toString() + "_err",
                text: "> ⚠️ **Erreur de connexion**\n\nDésolé, je ne parviens pas à joindre le centre d'expertise. Veuillez vérifier votre connexion et réessayer.",
                sender: "assistant",
                timestamp: new Date()
            };
            setMessages(prev => [...prev, errorMsg]);
        } finally {
            setIsTyping(false);
        }
    };

    const MarkdownComponents = {
        h2: ({ ...props }) => (
            <div className="flex items-center gap-2 mb-3 mt-4 first:mt-0">
                {props.children?.toString().toLowerCase().includes("cadre") ? (
                    <Scale className="w-5 h-5 text-indigo-400" />
                ) : props.children?.toString().toLowerCase().includes("source") ? (
                    <FileText className="w-5 h-5 text-cyan-400" />
                ) : props.children?.toString().toLowerCase().includes("avertissement") ? (
                    <AlertCircle className="w-5 h-5 text-amber-400" />
                ) : (
                    <Info className="w-5 h-5 text-blue-400" />
                )}
                <h2 className="text-sm font-extrabold uppercase tracking-wider text-indigo-300/90" {...props} />
            </div>
        ),
        p: ({ ...props }) => <p className="text-sm leading-relaxed mb-2 last:mb-0 text-slate-200" {...props} />,
        li: ({ ...props }) => <li className="text-sm mb-1 text-slate-300 ml-4 list-disc" {...props} />,
        strong: ({ ...props }) => <strong className="font-bold text-white" {...props} />,
        blockquote: ({ ...props }) => (
            <blockquote className="border-l-4 border-amber-500/50 bg-amber-500/10 px-4 py-2 my-2 rounded-r-lg italic text-amber-200" {...props} />
        ),
    };

    return (
        <>
            {/* Floating Button */}
            <AnimatePresence>
                {!isOpen && (
                    <motion.button
                        initial={{ scale: 0, opacity: 0, y: 20 }}
                        animate={{ scale: 1, opacity: 1, y: 0 }}
                        exit={{ scale: 0, opacity: 0, y: 20 }}
                        whileHover={{ scale: 1.1 }}
                        whileTap={{ scale: 0.9 }}
                        onClick={() => setIsOpen(true)}
                        className="fixed bottom-6 right-6 z-50 p-5 bg-gradient-to-br from-indigo-600 via-blue-600 to-cyan-500 rounded-2xl shadow-2xl shadow-indigo-500/40 hover:shadow-indigo-500/60 transition-all group"
                    >
                        <MessageSquare className="w-8 h-8 text-white group-hover:rotate-12 transition-transform" />
                        <span className="absolute -top-1 -right-1 flex h-4 w-4">
                            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-cyan-400 opacity-75"></span>
                            <span className="relative inline-flex rounded-full h-4 w-4 bg-cyan-500"></span>
                        </span>
                    </motion.button>
                )}
            </AnimatePresence>

            {/* Chat Window */}
            <AnimatePresence>
                {isOpen && (
                    <motion.div
                        initial={{ opacity: 0, y: 100, scale: 0.9 }}
                        animate={{ opacity: 1, y: 0, scale: 1 }}
                        exit={{ opacity: 0, y: 100, scale: 0.9 }}
                        className={`fixed z-50 bg-slate-950/90 backdrop-blur-3xl border border-white/10 shadow-[0_32px_64px_-16px_rgba(0,0,0,0.5)] overflow-hidden flex flex-col transition-all duration-500 ease-out
              ${isExpanded ? "inset-4 rounded-3xl" : "bottom-6 right-6 w-[450px] max-w-[90vw] h-[700px] max-h-[85vh] rounded-[2rem]"}
            `}
                    >
                        {/* Background Decoration */}
                        <div className="absolute inset-0 pointer-events-none opacity-30">
                            <div className="absolute top-0 left-0 w-64 h-64 bg-indigo-600/20 blur-[80px] rounded-full -translate-x-1/2 -translate-y-1/2" />
                            <div className="absolute bottom-0 right-0 w-64 h-64 bg-cyan-600/20 blur-[80px] rounded-full translate-x-1/2 translate-y-1/2" />
                        </div>

                        {/* Header */}
                        <div className="relative p-5 bg-gradient-to-r from-slate-900/80 to-slate-950/80 border-b border-indigo-500/20 flex items-center justify-between z-10">
                            <div className="flex items-center gap-4">
                                <div className="relative">
                                    <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-indigo-500 via-blue-500 to-cyan-400 flex items-center justify-center shadow-lg shadow-indigo-500/20 overflow-hidden">
                                        <Sparkles className="w-7 h-7 text-white animate-pulse" />
                                    </div>
                                    <div className="absolute -bottom-1 -right-1 w-4 h-4 bg-green-500 border-2 border-slate-900 rounded-full animate-pulse shadow-sm" />
                                </div>
                                <div>
                                    <h3 className="font-black text-white text-lg tracking-tight">Expert IntegriCar</h3>
                                    <div className="flex items-center gap-1.5 opacity-80">
                                        <span className="text-[10px] bg-indigo-500/20 text-indigo-300 px-2 py-0.5 rounded-full font-bold uppercase tracking-wider">Tunisian AI</span>
                                    </div>
                                </div>
                            </div>

                            <div className="flex items-center gap-2">
                                <button
                                    onClick={() => setIsExpanded(!isExpanded)}
                                    className="p-2.5 hover:bg-white/5 rounded-xl text-white/50 hover:text-white transition-all hover:scale-105 active:scale-95"
                                >
                                    {isExpanded ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
                                </button>
                                <button
                                    onClick={() => setIsOpen(false)}
                                    className="p-2.5 hover:bg-red-500/10 rounded-xl text-white/50 hover:text-red-400 transition-all hover:scale-105 active:scale-95"
                                >
                                    <X className="w-5 h-5" />
                                </button>
                            </div>
                        </div>

                        {/* Messages Area */}
                        <div className="relative flex-1 overflow-y-auto p-6 space-y-8 scrollbar-thin scrollbar-thumb-slate-800 scrollbar-track-transparent z-10">
                            {messages.map((msg, index) => (
                                <motion.div
                                    key={msg.id}
                                    initial={{ opacity: 0, x: msg.sender === "user" ? 20 : -20, y: 10 }}
                                    animate={{ opacity: 1, x: 0, y: 0 }}
                                    transition={{ duration: 0.4, delay: 0.1, ease: "easeOut" }}
                                    className={`flex ${msg.sender === "user" ? "justify-end" : "justify-start"}`}
                                >
                                    <div className={`relative group max-w-[85%] ${msg.sender === "user" ? "items-end" : "items-start"}`}>
                                        <div className={`
                                            px-5 py-4 rounded-3xl shadow-xl backdrop-blur-sm transition-all duration-300
                                            ${msg.sender === "user"
                                                ? "bg-gradient-to-br from-indigo-500 to-indigo-700 text-white rounded-tr-sm ring-1 ring-white/20"
                                                : "bg-slate-900/60 text-slate-100 border border-indigo-500/20 rounded-tl-sm ring-1 ring-white/5"
                                            }
                                            hover:ring-indigo-500/40
                                        `}>
                                            <div className="prose prose-invert prose-sm max-w-none">
                                                {msg.sender === "assistant" ? (
                                                    <ReactMarkdown components={MarkdownComponents}>
                                                        {msg.text}
                                                    </ReactMarkdown>
                                                ) : (
                                                    <p className="text-sm leading-relaxed">{msg.text}</p>
                                                )}
                                            </div>

                                            <div className={`flex items-center gap-1.5 mt-2 opacity-40 transition-opacity group-hover:opacity-100`}>
                                                <span className="text-[10px] font-medium">
                                                    {msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                                                </span>
                                            </div>
                                        </div>

                                        {/* Avatar Decoration */}
                                        <div className={`absolute top-0 ${msg.sender === "user" ? "-right-2 translate-x-1/2" : "-left-2 -translate-x-1/2"} -translate-y-1/4`}>
                                            <div className={`w-6 h-6 rounded-lg ${msg.sender === "user" ? "bg-indigo-400" : "bg-slate-800"} border border-white/10 flex items-center justify-center shadow-lg`}>
                                                {msg.sender === "user" ? <div className="text-[10px] font-bold">U</div> : <Sparkles className="w-3 h-3 text-cyan-400" />}
                                            </div>
                                        </div>
                                    </div>
                                </motion.div>
                            ))}

                            {isTyping && (
                                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex justify-start">
                                    <div className="bg-slate-900/40 border border-white/5 rounded-3xl rounded-tl-sm px-6 py-4 flex gap-2 items-center shadow-inner">
                                        <div className="flex gap-1">
                                            <span className="w-2 h-2 bg-indigo-500 rounded-full animate-bounce [animation-delay:-0.3s]"></span>
                                            <span className="w-2 h-2 bg-blue-500 rounded-full animate-bounce [animation-delay:-0.15s]"></span>
                                            <span className="w-2 h-2 bg-cyan-500 rounded-full animate-bounce"></span>
                                        </div>
                                        <span className="text-xs font-bold text-indigo-300/60 uppercase tracking-widest pl-2">Consultation des sources...</span>
                                    </div>
                                </motion.div>
                            )}
                            <div ref={messagesEndRef} />
                        </div>

                        {/* Input Area */}
                        <div className="relative p-6 bg-slate-900/40 border-t border-indigo-500/10 z-10">
                            <div className="relative group">
                                <div className="absolute -inset-1 bg-gradient-to-r from-indigo-500 to-cyan-500 rounded-2xl blur opacity-20 group-focus-within:opacity-40 transition duration-500" />
                                <div className="relative">
                                    <input
                                        type="text"
                                        value={inputValue}
                                        onChange={(e) => setInputValue(e.target.value)}
                                        onKeyDown={(e) => e.key === "Enter" && !isTyping && handleSend()}
                                        placeholder="Décrivez votre sinistre ou posez une question légale..."
                                        disabled={isTyping}
                                        className="w-full bg-slate-950/80 border-2 border-white/5 hover:border-white/10 focus:border-indigo-500/50 rounded-2xl py-4 pl-5 pr-14 text-white placeholder:text-slate-500 focus:outline-none transition-all shadow-inner disabled:opacity-50 disabled:cursor-not-allowed"
                                    />
                                    <button
                                        onClick={handleSend}
                                        disabled={!inputValue.trim() || isTyping}
                                        className="absolute right-2 top-2 bottom-2 px-4 bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-800 text-white rounded-xl disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-lg shadow-indigo-600/20 active:scale-95 flex items-center justify-center overflow-hidden group/btn"
                                    >
                                        <Send className="w-5 h-5 group-hover/btn:translate-x-1 group-hover/btn:-translate-y-1 transition-transform" />
                                    </button>
                                </div>
                            </div>
                            <div className="flex items-center justify-center gap-4 mt-3">
                                <div className="flex items-center gap-1.5 opacity-40 hover:opacity-80 transition-opacity cursor-default">
                                    <Scale className="w-3 h-3" />
                                    <span className="text-[10px] font-bold uppercase tracking-tight">Expertise Légale</span>
                                </div>
                                <div className="w-1 h-1 bg-white/20 rounded-full" />
                                <div className="flex items-center gap-1.5 opacity-40 hover:opacity-80 transition-opacity cursor-default">
                                    <Info className="w-3 h-3" />
                                    <span className="text-[10px] font-bold uppercase tracking-tight">Réponses Certifiées</span>
                                </div>
                            </div>
                        </div>

                    </motion.div>
                )}
            </AnimatePresence>
        </>
    );
}
