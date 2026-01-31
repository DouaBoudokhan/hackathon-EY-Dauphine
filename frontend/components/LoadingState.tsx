"use client";

import { Car, Scan, Calculator, Shield } from "lucide-react";

interface LoadingStateProps {
  imageUrl: string | null;
}

const steps = [
  { icon: Car, label: "Identifying vehicle", sublabel: "Make, model, year" },
  { icon: Scan, label: "Detecting parts", sublabel: "23 car parts" },
  { icon: Scan, label: "Analyzing damage", sublabel: "6 damage types" },
  { icon: Calculator, label: "Estimating costs", sublabel: "TND pricing" },
  { icon: Shield, label: "Fraud check", sublabel: "Validating claim" },
];

export function LoadingState({ imageUrl }: LoadingStateProps) {
  return (
    <div className="bg-white rounded-2xl shadow-lg border border-slate-200 overflow-hidden">
      <div className="grid md:grid-cols-2 gap-0">
        {/* Image Preview */}
        <div className="relative bg-slate-900 min-h-[400px] flex items-center justify-center">
          {imageUrl ? (
            <>
              <img
                src={imageUrl}
                alt="Uploaded car"
                className="max-h-[500px] w-full object-contain opacity-50"
              />
              {/* Scanning overlay */}
              <div className="absolute inset-0 overflow-hidden">
                <div className="absolute inset-0 bg-gradient-to-b from-blue-500/20 via-transparent to-transparent animate-pulse" />
                <div className="absolute top-0 left-0 right-0 h-1 bg-blue-500 animate-[scan_2s_ease-in-out_infinite]" />
              </div>
              <div className="absolute inset-0 flex items-center justify-center">
                <div className="relative">
                  <div className="w-24 h-24 border-4 border-blue-500 rounded-full animate-spin border-t-transparent" />
                  <div className="absolute inset-0 flex items-center justify-center">
                    <Scan className="w-10 h-10 text-blue-400" />
                  </div>
                </div>
              </div>
            </>
          ) : (
            <div className="w-24 h-24 bg-slate-800 rounded-2xl flex items-center justify-center">
              <Car className="w-12 h-12 text-slate-600" />
            </div>
          )}
        </div>

        {/* Progress */}
        <div className="p-8">
          <h3 className="text-xl font-bold text-slate-900 mb-2">
            Analyzing Image
          </h3>
          <p className="text-slate-500 mb-8">
            Our AI is processing your car image...
          </p>

          <div className="space-y-4">
            {steps.map((step, index) => (
              <div key={index} className="flex items-center gap-4">
                <div className="relative">
                  <div
                    className="w-10 h-10 rounded-xl bg-blue-100 flex items-center justify-center"
                    style={{
                      animation: `pulse 1.5s ease-in-out ${index * 0.3}s infinite`,
                    }}
                  >
                    <step.icon className="w-5 h-5 text-blue-600" />
                  </div>
                  {index < steps.length - 1 && (
                    <div className="absolute top-10 left-1/2 w-0.5 h-4 bg-slate-200 -translate-x-1/2" />
                  )}
                </div>
                <div>
                  <p className="font-medium text-slate-900">{step.label}</p>
                  <p className="text-sm text-slate-500">{step.sublabel}</p>
                </div>
              </div>
            ))}
          </div>

          <div className="mt-8 p-4 bg-slate-50 rounded-xl">
            <p className="text-sm text-slate-600 text-center">
              ⏱️ This usually takes 10-30 seconds
            </p>
          </div>
        </div>
      </div>

      <style jsx>{`
        @keyframes scan {
          0%,
          100% {
            transform: translateY(0);
          }
          50% {
            transform: translateY(400px);
          }
        }
      `}</style>
    </div>
  );
}
