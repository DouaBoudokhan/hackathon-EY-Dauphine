"use client";

import { useState } from "react";
import Image from "next/image";
import { ImageUpload } from "@/components/ImageUpload";
import { AnalysisResults } from "@/components/AnalysisResults";
import { LoadingState } from "@/components/LoadingState";
import { VoiceCall } from "@/components/VoiceCall";
import { TextChat } from "@/components/TextChat";
import { analyzeImage, identifyCar, AnalysisResponse, CarIdentification } from "@/lib/api";
import { Car, Shield, AlertTriangle, Phone, Sparkles, Zap, CheckCircle } from "lucide-react";
import { motion } from "framer-motion";

export default function Home() {
  const [isLoading, setIsLoading] = useState(false);
  const [results, setResults] = useState<AnalysisResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploadedImage, setUploadedImage] = useState<string | null>(null);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [isVoiceCallOpen, setIsVoiceCallOpen] = useState(false);
  
  // Optional user inputs for fraud detection
  const [carModel, setCarModel] = useState("");
  const [fabricationYear, setFabricationYear] = useState("");
  const [userDescription, setUserDescription] = useState("");
  const [userDeclaredCost, setUserDeclaredCost] = useState("");
  const [showOptionalFields, setShowOptionalFields] = useState(false);
  
  // Validation/confirmation state
  const [showValidationDialog, setShowValidationDialog] = useState(false);
  const [aiDetectedCar, setAiDetectedCar] = useState<CarIdentification | null>(null);
  const [validationMessage, setValidationMessage] = useState("");

  const handleImageSelect = (file: File) => {
    // Just set the image preview and file, don't analyze yet
    const imageUrl = URL.createObjectURL(file);
    setUploadedImage(imageUrl);
    setUploadedFile(file);
    setError(null);
    setResults(null);
  };

  const handleAnalyze = async () => {
    if (!uploadedFile) return;
    
    // If user provided car info, validate it first
    if (carModel || fabricationYear) {
      try {
        setIsLoading(true);
        const aiCar = await identifyCar(uploadedFile);
        setAiDetectedCar(aiCar);
        
        // Check for mismatch
        let hasMismatch = false;
        let message = "";
        
        if (carModel) {
          const userModelLower = carModel.toLowerCase();
          const aiModelLower = `${aiCar.make} ${aiCar.model}`.toLowerCase();
          
          if (!aiModelLower.includes(userModelLower) && !userModelLower.includes(aiModelLower.split(' ')[1])) {
            hasMismatch = true;
            message += `🤔 You entered "${carModel}" but our AI detected "${aiCar.make} ${aiCar.model}". `;
          }
        }
        
        if (fabricationYear && fabricationYear !== aiCar.year) {
          hasMismatch = true;
          message += `📅 You entered year "${fabricationYear}" but our AI detected "${aiCar.year}". `;
        }
        
        if (hasMismatch) {
          setValidationMessage(message + "\n\nWhich information would you like to use?");
          setShowValidationDialog(true);
          setIsLoading(false);
          return; // Wait for user choice
        }
        
        setIsLoading(false);
      } catch (err) {
        console.error("Validation error:", err);
        // Continue with analysis even if validation fails
      }
    }
    
    // Proceed with full analysis
    runFullAnalysis();
  };
  
  const runFullAnalysis = async () => {
    if (!uploadedFile) return;
    
    setIsLoading(true);
    setError(null);
    setResults(null);
    setShowValidationDialog(false);

    try {
      const response = await analyzeImage(uploadedFile, {
        carModel: carModel || undefined,
        fabricationYear: fabricationYear || undefined,
        userDescription: userDescription || undefined,
        userDeclaredCost: userDeclaredCost ? parseFloat(userDeclaredCost) : undefined,
      });
      setResults(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis failed");
    } finally {
      setIsLoading(false);
    }
  };
  
  const handleUseAiDetection = () => {
    if (aiDetectedCar) {
      setCarModel(`${aiDetectedCar.make} ${aiDetectedCar.model}`);
      setFabricationYear(aiDetectedCar.year);
    }
    runFullAnalysis();
  };
  
  const handleUseUserInput = () => {
    runFullAnalysis();
  };

  const handleReset = () => {
    setResults(null);
    setError(null);
    setUploadedImage(null);
    setUploadedFile(null);
    setCarModel("");
    setFabricationYear("");
    setUserDescription("");
    setUserDeclaredCost("");
    setShowOptionalFields(false);
  };

  // Animation variants
  const container = {
    hidden: { opacity: 0 },
    show: {
      opacity: 1,
      transition: {
        staggerChildren: 0.1
      }
    }
  };

  const item = {
    hidden: { opacity: 0, y: 20 },
    show: { opacity: 1, y: 0 }
  };

  return (
    <main className="min-h-screen relative overflow-x-hidden selection:bg-indigo-500/30 bg-slate-950 text-white">

      {/* Background Ambience */}
      <div className="fixed inset-0 pointer-events-none z-0">
        <div className="absolute top-[-20%] right-[-10%] w-[800px] h-[800px] bg-indigo-600/20 rounded-full blur-[120px] animate-pulse-glow" />
        <div className="absolute bottom-[-20%] left-[-10%] w-[600px] h-[600px] bg-cyan-500/20 rounded-full blur-[100px] animate-pulse-glow [animation-delay:2s]" />
        <div className="absolute inset-0 bg-[url('/grid.svg')] opacity-20 mask-image-gradient" /> {/* Optional grid texture if available, or just leave as is */}
      </div>

      {/* Header */}
      <header className="fixed top-0 w-full z-40 bg-slate-950/80 backdrop-blur-xl border-b border-indigo-500/20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              {/* LOGO */}
              <div className="flex items-center gap-0">
                <div className="relative w-64 h-20">
                  <Image
                    src="/logo.png"
                    alt="IntegriCar Logo"
                    fill
                    className="object-contain object-left"
                    priority
                  />
                </div>
                <p className="hidden sm:block text-xs text-indigo-300 font-bold tracking-widest uppercase pt-2 -ml-8">
                  AI Powered Assurance
                </p>
              </div>
            </div>

            <button
              onClick={() => setIsVoiceCallOpen(true)}
              className="group relative px-5 py-2.5 bg-indigo-600/10 hover:bg-indigo-600/20 border border-indigo-500/30 hover:border-indigo-400 rounded-xl transition-all overflow-hidden"
            >
              <div className="absolute inset-0 bg-gradient-to-r from-indigo-600/10 to-cyan-500/10 opacity-0 group-hover:opacity-100 transition-opacity" />
              <div className="flex items-center gap-2 relative z-10">
                <div className="p-1.5 bg-gradient-to-br from-indigo-500 to-cyan-500 rounded-lg shadow-lg shadow-indigo-500/20 group-hover:scale-110 transition-transform">
                  <Phone className="w-3.5 h-3.5 text-white" />
                </div>
                <span className="text-sm font-semibold text-white transition-colors">
                  Assistant Vocal
                </span>
              </div>
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <div className="pt-36 pb-20 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        {!results && !isLoading && (
          <motion.div
            variants={container}
            initial="hidden"
            animate="show"
            className="space-y-20"
          >
            {/* Hero Section */}
            <motion.div variants={item} className="text-center space-y-8 max-w-5xl mx-auto">
              <div className="inline-flex items-center gap-2 px-6 py-2.5 rounded-full bg-slate-900/50 border border-indigo-500/30 text-indigo-300 text-sm font-semibold animate-float shadow-lg shadow-indigo-900/20">
                <Sparkles className="w-4 h-4 text-cyan-400" />
                <span>Nouvelle Génération d'Assurance</span>
              </div>

              <h2 className="text-5xl sm:text-7xl font-extrabold text-white tracking-tight leading-[1.1] drop-shadow-2xl">
                Expertise <br />
                <span className="text-transparent bg-clip-text bg-gradient-to-r from-indigo-400 via-cyan-400 to-emerald-400 animate-gradient-x">
                  IntegriCar AI
                </span>
              </h2>

              <p className="text-xl text-slate-300 max-w-2xl mx-auto leading-relaxed font-light">
                Transparence totale et rapidité inégalée.
                L'alliance de l'intégrité et de l'intelligence artificielle pour vos sinistres.
              </p>
            </motion.div>

            {/* Upload Section - Centerpiece */}
            <motion.div variants={item} className="relative z-20 max-w-3xl mx-auto">
              {/* Glow Effect */}
              <div className="absolute -inset-1 bg-gradient-to-r from-indigo-500 via-violet-500 to-cyan-500 rounded-[2rem] blur-2xl opacity-40 animate-pulse-glow" />

              <div className="relative bg-slate-900/80 backdrop-blur-2xl rounded-[1.8rem] border border-white/10 p-3 shadow-2xl ring-1 ring-white/10">
                <ImageUpload onUpload={handleImageSelect} />
                
                {/* Show image preview and analyze button */}
                {uploadedImage && !results && !isLoading && (
                  <div className="mt-4 px-3">
                    <div className="relative rounded-xl overflow-hidden border border-indigo-500/20 mb-4">
                      <Image
                        src={uploadedImage}
                        alt="Preview"
                        width={800}
                        height={600}
                        className="w-full h-auto"
                      />
                    </div>
                  </div>
                )}
                
                {/* Optional Fields Section */}
                {uploadedImage && !results && !isLoading && (
                  <div className="mt-4 px-3 pb-3">
                    <button
                      onClick={() => setShowOptionalFields(!showOptionalFields)}
                      className="w-full text-left px-4 py-3 bg-slate-800/50 hover:bg-slate-800/80 border border-indigo-500/20 hover:border-indigo-500/40 rounded-xl transition-all text-sm text-slate-300 hover:text-white flex items-center justify-between"
                    >
                      <span className="flex items-center gap-2">
                        <Shield className="w-4 h-4 text-indigo-400" />
                        Optional: Add vehicle info & claim details for fraud detection
                      </span>
                      <span className="text-xs text-indigo-400">
                        {showOptionalFields ? "Hide" : "Show"}
                      </span>
                    </button>
                    
                    {showOptionalFields && (
                      <motion.div
                        initial={{ opacity: 0, height: 0 }}
                        animate={{ opacity: 1, height: "auto" }}
                        exit={{ opacity: 0, height: 0 }}
                        className="mt-3 space-y-3"
                      >
                        <div className="grid md:grid-cols-2 gap-3">
                          <div>
                            <label className="block text-xs text-slate-400 mb-1.5 ml-1">
                              Car Model (e.g., "Toyota Camry")
                            </label>
                            <input
                              type="text"
                              value={carModel}
                              onChange={(e) => setCarModel(e.target.value)}
                              placeholder="Optional"
                              className="w-full px-4 py-2.5 bg-slate-950/50 border border-slate-700 hover:border-indigo-500/40 focus:border-indigo-500 rounded-lg text-white placeholder:text-slate-500 text-sm transition-all focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                            />
                          </div>
                          
                          <div>
                            <label className="block text-xs text-slate-400 mb-1.5 ml-1">
                              Fabrication Year
                            </label>
                            <input
                              type="text"
                              value={fabricationYear}
                              onChange={(e) => setFabricationYear(e.target.value)}
                              placeholder="e.g., 2019"
                              className="w-full px-4 py-2.5 bg-slate-950/50 border border-slate-700 hover:border-indigo-500/40 focus:border-indigo-500 rounded-lg text-white placeholder:text-slate-500 text-sm transition-all focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                            />
                          </div>
                        </div>
                        
                        <div>
                          <label className="block text-xs text-slate-400 mb-1.5 ml-1">
                            Damage Description
                          </label>
                          <textarea
                            value={userDescription}
                            onChange={(e) => setUserDescription(e.target.value)}
                            placeholder="Describe the damage/accident..."
                            rows={3}
                            className="w-full px-4 py-2.5 bg-slate-950/50 border border-slate-700 hover:border-indigo-500/40 focus:border-indigo-500 rounded-lg text-white placeholder:text-slate-500 text-sm transition-all focus:outline-none focus:ring-2 focus:ring-indigo-500/20 resize-none"
                          />
                        </div>
                        
                        <div>
                          <label className="block text-xs text-slate-400 mb-1.5 ml-1">
                            Declared Repair Cost (TND)
                          </label>
                          <input
                            type="number"
                            value={userDeclaredCost}
                            onChange={(e) => setUserDeclaredCost(e.target.value)}
                            placeholder="e.g., 3500"
                            className="w-full px-4 py-2.5 bg-slate-950/50 border border-slate-700 hover:border-indigo-500/40 focus:border-indigo-500 rounded-lg text-white placeholder:text-slate-500 text-sm transition-all focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                          />
                        </div>
                        
                        <p className="text-xs text-slate-500 italic mt-2 ml-1">
                          💡 This information helps detect potential fraud by comparing your declaration with AI analysis
                        </p>
                      </motion.div>
                    )}
                    
                    {/* Analyze Button */}
                    <button
                      onClick={handleAnalyze}
                      disabled={!uploadedFile}
                      className="w-full mt-4 px-6 py-4 bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 disabled:from-slate-700 disabled:to-slate-700 disabled:cursor-not-allowed rounded-xl font-semibold text-white shadow-lg shadow-indigo-500/30 hover:shadow-indigo-500/50 transition-all transform hover:scale-[1.02] active:scale-[0.98] flex items-center justify-center gap-2"
                    >
                      <Sparkles className="w-5 h-5" />
                      Start AI Analysis
                    </button>
                  </div>
                )}
              </div>
            </motion.div>

            {/* Features */}
            <motion.div variants={container} className="grid md:grid-cols-3 gap-6 pt-10">
              {[
                {
                  icon: <Car className="w-8 h-8 text-indigo-400" />,
                  title: "Reconnaissance auto",
                  desc: "Identification automatique de la marque, modèle et année via Vision IA.",
                  color: "indigo"
                },
                {
                  icon: <AlertTriangle className="w-8 h-8 text-red-400" />,
                  title: "Détection Sinistre",
                  desc: "Analyse millimétrée des rayures, impacts et déformations.",
                  color: "red"
                },
                {
                  icon: <Shield className="w-8 h-8 text-emerald-400" />,
                  title: "Estimation & Confiance",
                  desc: "Calcul précis du coût en Dinars et détection anti-fraude.",
                  color: "emerald"
                }
              ].map((feature, i) => (
                <motion.div
                  key={i}
                  variants={item}
                  className="group relative p-8 rounded-3xl bg-slate-900/40 border border-white/5 hover:bg-slate-800/60 hover:border-indigo-500/30 transition-all duration-500 hover:-translate-y-2 overflow-hidden"
                >
                  <div className={`absolute top-0 right-0 p-32 bg-${feature.color}-500/10 blur-[60px] rounded-full -mr-16 -mt-16 transition-opacity opacity-0 group-hover:opacity-100`} />

                  <div className={`w-16 h-16 rounded-2xl bg-slate-950 border border-white/10 flex items-center justify-center mb-6 shadow-lg shadow-${feature.color}-900/20 group-hover:scale-110 transition-transform duration-500`}>
                    {feature.icon}
                  </div>

                  <h3 className="text-xl font-bold text-white mb-3 relative z-10">{feature.title}</h3>
                  <p className="text-slate-400 leading-relaxed relative z-10 font-light">
                    {feature.desc}
                  </p>
                </motion.div>
              ))}
            </motion.div>
          </motion.div>
        )}

        {/* Error Display */}
        {error && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-6 p-6 bg-red-500/10 border border-red-500/20 rounded-2xl backdrop-blur-sm"
          >
            <div className="flex items-center gap-3 text-red-400">
              <AlertTriangle className="w-6 h-6" />
              <span className="font-semibold text-lg">Erreur d'analyse : {error}</span>
            </div>
          </motion.div>
        )}
        
        {/* Validation Dialog */}
        {showValidationDialog && aiDetectedCar && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm px-4"
            onClick={() => setShowValidationDialog(false)}
          >
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              onClick={(e) => e.stopPropagation()}
              className="bg-slate-900 border border-indigo-500/30 rounded-2xl p-8 max-w-2xl w-full shadow-2xl shadow-indigo-500/20"
            >
              <div className="flex items-start gap-4 mb-6">
                <div className="p-3 bg-yellow-500/10 rounded-xl">
                  <AlertTriangle className="w-8 h-8 text-yellow-500" />
                </div>
                <div className="flex-1">
                  <h3 className="text-2xl font-bold text-white mb-2">
                    Vehicle Information Mismatch
                  </h3>
                  <p className="text-slate-400 whitespace-pre-line">
                    {validationMessage}
                  </p>
                </div>
              </div>
              
              <div className="grid md:grid-cols-2 gap-4 mb-6">
                {/* Your Input */}
                <div className="p-4 bg-slate-800/50 border border-slate-700 rounded-xl">
                  <div className="text-xs text-slate-500 uppercase font-semibold mb-2">Your Input</div>
                  <div className="space-y-2">
                    {carModel && (
                      <div>
                        <span className="text-xs text-slate-400">Model:</span>
                        <div className="text-white font-semibold">{carModel}</div>
                      </div>
                    )}
                    {fabricationYear && (
                      <div>
                        <span className="text-xs text-slate-400">Year:</span>
                        <div className="text-white font-semibold">{fabricationYear}</div>
                      </div>
                    )}
                  </div>
                </div>
                
                {/* AI Detection */}
                <div className="p-4 bg-indigo-500/10 border border-indigo-500/30 rounded-xl">
                  <div className="text-xs text-indigo-400 uppercase font-semibold mb-2">AI Detected</div>
                  <div className="space-y-2">
                    <div>
                      <span className="text-xs text-slate-400">Model:</span>
                      <div className="text-white font-semibold">{aiDetectedCar.make} {aiDetectedCar.model}</div>
                    </div>
                    <div>
                      <span className="text-xs text-slate-400">Year:</span>
                      <div className="text-white font-semibold">{aiDetectedCar.year}</div>
                    </div>
                    <div>
                      <span className="text-xs text-slate-400">Confidence:</span>
                      <div className="text-indigo-400 text-sm capitalize">{aiDetectedCar.confidence}</div>
                    </div>
                  </div>
                </div>
              </div>
              
              <div className="flex flex-col sm:flex-row gap-3">
                <button
                  onClick={handleUseAiDetection}
                  className="flex-1 px-6 py-3 bg-indigo-600 hover:bg-indigo-500 rounded-xl font-semibold text-white transition-all flex items-center justify-center gap-2"
                >
                  <Sparkles className="w-5 h-5" />
                  Use AI Detection
                </button>
                <button
                  onClick={handleUseUserInput}
                  className="flex-1 px-6 py-3 bg-slate-700 hover:bg-slate-600 rounded-xl font-semibold text-white transition-all"
                >
                  Keep My Input
                </button>
                <button
                  onClick={() => setShowValidationDialog(false)}
                  className="px-6 py-3 bg-slate-800 hover:bg-slate-700 border border-slate-600 rounded-xl font-semibold text-slate-300 transition-all"
                >
                  Edit
                </button>
              </div>
              
              <p className="text-xs text-slate-500 mt-4 text-center">
                💡 We won't block your analysis - you can proceed with either option
              </p>
            </motion.div>
          </motion.div>
        )}

        {/* Loading State */}
        {isLoading && <LoadingState imageUrl={uploadedImage} />}

        {/* Results */}
        {results && !isLoading && (
          <AnalysisResults
            results={results}
            imageUrl={uploadedImage}
            onReset={handleReset}
          />
        )}
      </div>

      {/* Footer */}
      {!isLoading && !results && (
        <motion.footer
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1 }}
          className="border-t border-white/5 bg-slate-950/50 backdrop-blur-md mt-auto mb-20 sm:mb-0"
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
            <div className="grid md:grid-cols-2 gap-8 items-center">
              <div>
                <p className="text-sm text-slate-500 font-medium">
                  © 2025 IntegriCar - Tunisian Insurance Tech.
                </p>
                <div className="flex gap-6 mt-4">
                  <div className="flex items-center gap-2 text-xs text-slate-400">
                    <CheckCircle className="w-4 h-4 text-emerald-500" />
                    GDPR Compliant
                  </div>
                  <div className="flex items-center gap-2 text-xs text-slate-400">
                    <Zap className="w-4 h-4 text-amber-500" />
                    Real-time AI
                  </div>
                </div>
              </div>
            </div>
          </div>
        </motion.footer>
      )}

      {/* Modals & Overlays */}
      <VoiceCall
        isOpen={isVoiceCallOpen}
        onClose={() => setIsVoiceCallOpen(false)}
      />

      {/* Text Chat Floating Widget */}
      <TextChat />

    </main>
  );
}
