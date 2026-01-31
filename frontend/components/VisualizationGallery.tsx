"use client";

import { useState } from "react";
import { Visualizations } from "@/lib/api";
import { Eye, Layers, Target, Image as ImageIcon, X, ZoomIn } from "lucide-react";
import { cn } from "@/lib/utils";

interface VisualizationGalleryProps {
  visualizations: Visualizations;
  originalImageUrl: string | null;
}

type TabType = "original" | "parts" | "damage" | "combined";

export function VisualizationGallery({
  visualizations,
  originalImageUrl,
}: VisualizationGalleryProps) {
  const [activeTab, setActiveTab] = useState<TabType>("combined");
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [modalImage, setModalImage] = useState<string | null>(null);

  const tabs = [
    {
      id: "original" as TabType,
      label: "Original",
      icon: ImageIcon,
      image: originalImageUrl,
      color: "text-slate-400 bg-slate-800/50",
      activeColor: "text-white bg-slate-700/80 border-slate-500/30",
    },
    {
      id: "combined" as TabType,
      label: "Vue Combinée",
      icon: Eye,
      image: visualizations.combined_image,
      color: "text-indigo-400 bg-indigo-500/10",
      activeColor: "text-white bg-indigo-600 border-indigo-500/50",
    },
    {
      id: "parts" as TabType,
      label: "Pièces",
      icon: Layers,
      image: visualizations.parts_image,
      color: "text-blue-400 bg-blue-500/10",
      activeColor: "text-white bg-blue-600 border-blue-500/50",
    },
    {
      id: "damage" as TabType,
      label: "Dommages",
      icon: Target,
      image: visualizations.damage_image,
      color: "text-red-400 bg-red-500/10",
      activeColor: "text-white bg-red-600 border-red-500/50",
    },
  ];

  const activeImage = tabs.find((t) => t.id === activeTab)?.image;

  const openModal = (image: string | null) => {
    if (image) {
      setModalImage(image);
      setIsModalOpen(true);
    }
  };

  return (
    <>
      <div className="bg-slate-900/40 border border-white/5 rounded-2xl overflow-hidden backdrop-blur-sm">
        <div className="p-4 border-b border-white/5 flex flex-col sm:flex-row justify-between items-center gap-4">
          <h3 className="text-white font-bold flex items-center gap-2">
            <Eye className="w-5 h-5 text-indigo-400" />
            Analyse Visuelle
          </h3>

          {/* Tab Navigation */}
          <div className="flex flex-wrap items-center gap-2">
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.id;
              const hasImage = !!tab.image;

              return (
                <button
                  key={tab.id}
                  onClick={() => hasImage && setActiveTab(tab.id)}
                  disabled={!hasImage}
                  className={cn(
                    "flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium transition-all border border-transparent",
                    isActive ? tab.activeColor : tab.color,
                    isActive && "shadow-lg shadow-indigo-500/20",
                    !hasImage && "opacity-30 cursor-not-allowed",
                    hasImage && !isActive && "hover:bg-white/10 hover:border-white/10"
                  )}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {tab.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Image Display */}
        <div className="relative bg-slate-950/50 min-h-[300px] flex items-center justify-center">
          {activeImage ? (
            <div className="relative w-full h-full group cursor-zoom-in" onClick={() => openModal(activeImage)}>
              <img
                src={activeImage}
                alt={`${activeTab} visualization`}
                className="w-full h-auto max-h-[400px] object-contain mx-auto transition-transform duration-300 group-hover:scale-[1.02]"
              />
              <div className="absolute inset-0 bg-black/0 group-hover:bg-black/10 transition-colors flex items-center justify-center opacity-0 group-hover:opacity-100">
                <div className="bg-black/60 backdrop-blur-md text-white px-4 py-2 rounded-full flex items-center gap-2 shadow-xl transform translate-y-2 group-hover:translate-y-0 transition-all">
                  <ZoomIn className="w-4 h-4" /> Agrandir
                </div>
              </div>
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center p-10 text-slate-500">
              <ImageIcon className="w-12 h-12 mb-3 opacity-20" />
              <p>Visualisation non disponible</p>
            </div>
          )}
        </div>

        {/* Legend Overlay - Minimalist */}
        <div className="px-4 py-3 bg-slate-900/60 border-t border-white/5 backdrop-blur-md">
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-xs">
            <span className="text-slate-400 font-medium uppercase tracking-wider">Légende:</span>

            {activeTab === "parts" && (
              <div className="flex items-center gap-4">
                <div className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-green-500 shadow-[0_0_8px_rgba(34,197,94,0.6)]" /> <span className="text-slate-300">Pare-chocs</span></div>
                <div className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-purple-500 shadow-[0_0_8px_rgba(168,85,247,0.6)]" /> <span className="text-slate-300">Capôt/Toit</span></div>
                <div className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-blue-500 shadow-[0_0_8px_rgba(59,130,246,0.6)]" /> <span className="text-slate-300">Roues/Portes</span></div>
              </div>
            )}

            {activeTab === "damage" && (
              <div className="flex items-center gap-4">
                <div className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-red-600 shadow-[0_0_8px_rgba(220,38,38,0.8)]" /> <span className="text-slate-300">Bosses (Dents)</span></div>
                <div className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-amber-600 shadow-[0_0_8px_rgba(217,119,6,0.8)]" /> <span className="text-slate-300">Rayures (Scratches)</span></div>
                <div className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-blue-700 shadow-[0_0_8px_rgba(29,78,216,0.8)]" /> <span className="text-slate-300">Bris de Glace</span></div>
              </div>
            )}

            {(activeTab === "combined" || activeTab === "original") && (
              <span className="text-slate-500 italic">Vue composite des détections IA</span>
            )}
          </div>
        </div>
      </div>

      {/* Full Screen Modal */}
      {isModalOpen && modalImage && (
        <div
          className="fixed inset-0 z-[100] bg-black/95 backdrop-blur-xl flex items-center justify-center p-4 animate-in fade-in duration-200"
          onClick={() => setIsModalOpen(false)}
        >
          <button
            onClick={() => setIsModalOpen(false)}
            className="absolute top-6 right-6 p-3 bg-white/10 hover:bg-white/20 text-white rounded-full transition-colors"
          >
            <X className="w-6 h-6" />
          </button>

          <img
            src={modalImage}
            alt="Full size"
            className="max-w-full max-h-[90vh] object-contain shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          />

          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 bg-black/60 text-white/80 px-4 py-2 rounded-full text-sm backdrop-blur-md">
            Cliquer n'importe où pour fermer
          </div>
        </div>
      )}
    </>
  );
}
