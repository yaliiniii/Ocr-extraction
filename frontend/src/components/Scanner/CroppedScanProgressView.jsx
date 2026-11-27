import React from 'react';
import { Sparkles, RefreshCw, Terminal, CheckCircle2 } from 'lucide-react';

/**
 * Dedicated view displaying ONLY the cropped document while scanning and extracting details.
 * Features an active scanning laser animation over the cropped document.
 */
export default function CroppedScanProgressView({
  croppedImageUrl,
  documentType,
  processingStage,
  uploadProgress,
}) {
  return (
    <div className="w-full max-w-4xl mx-auto space-y-6">
      {/* Top Banner */}
      <div className="bg-white rounded-2xl p-5 border border-brand-border shadow-sm flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="inline-flex items-center gap-1.5 px-3 py-0.5 rounded-full text-xs font-bold bg-amber-50 text-brand-golden border border-brand-border">
              <Sparkles className="w-3.5 h-3.5 text-brand-yellow fill-brand-yellow" />
              <span>Perspective Warped & Cropped</span>
            </span>
            <span className="text-xs text-brand-muted font-medium capitalize">
              {documentType === 'bill' ? 'Bill / Invoice' : 'Bank Passbook'}
            </span>
          </div>
          <h3 className="text-xl font-extrabold text-brand-text">
            Cropped Document
          </h3>
          <p className="text-xs text-brand-muted mt-0.5">
            Surroundings removed. Now extracting text with PaddleOCR and printing details in terminal.
          </p>
        </div>

        {/* Live Status Indicator */}
        <div className="flex items-center gap-2.5 px-4 py-2 rounded-xl bg-amber-50/80 border border-brand-border text-brand-golden">
          <RefreshCw className="w-4 h-4 animate-spin text-brand-golden" />
          <span className="text-xs font-bold">Scanning Cropped Document...</span>
        </div>
      </div>

      {/* Main Showcase: ONLY THE CROPPED DOCUMENT */}
      <div className="bg-white rounded-3xl p-4 sm:p-8 border border-brand-border shadow-md flex flex-col items-center justify-center">
        <div className="relative rounded-2xl overflow-hidden bg-gray-900 border-2 border-brand-golden/60 shadow-xl max-w-full max-h-[50vh] sm:max-h-[65vh]">
          {croppedImageUrl ? (
            <div className="relative">
              <img
                src={croppedImageUrl}
                alt="Only the cropped document"
                className="max-w-full max-h-[48vh] sm:max-h-[62vh] w-auto h-auto object-contain block mx-auto rounded-xl"
              />

              {/* Animated Document Laser Scanning Beam */}
              <div className="absolute inset-0 pointer-events-none overflow-hidden">
                <div
                  className="w-full h-1.5 bg-gradient-to-r from-transparent via-yellow-400 to-transparent shadow-[0_0_15px_#FACC15] animate-pulse"
                  style={{
                    position: 'absolute',
                    animation: 'scanLaser 2.2s ease-in-out infinite alternate',
                  }}
                />
              </div>
            </div>
          ) : (
            <div className="py-24 px-12 text-center text-white text-xs">
              <RefreshCw className="w-8 h-8 text-brand-yellow animate-spin mx-auto mb-3" />
              <span>Warping perspective & cropping document...</span>
            </div>
          )}
        </div>

        {/* Live Processing Pipeline Checklist */}
        <div className="w-full max-w-md mt-6 space-y-3">
          <div className="flex items-center justify-between text-xs font-bold text-brand-text">
            <span>{processingStage || 'Processing document...'}</span>
            <span className="text-brand-golden font-mono">{Math.max(uploadProgress, 35)}%</span>
          </div>

          {/* Progress bar */}
          <div className="w-full bg-brand-bg rounded-full h-2.5 border border-brand-border overflow-hidden">
            <div
              className="bg-brand-yellow h-full transition-all duration-300 rounded-full"
              style={{ width: `${Math.max(uploadProgress, 40)}%` }}
            />
          </div>

          <div className="pt-2 flex flex-col gap-1.5 text-[11px] text-brand-muted">
            <div className="flex items-center gap-2 text-emerald-800">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
              <span>Four corners confirmed & perspective crop completed</span>
            </div>
            <div className="flex items-center gap-2 text-brand-golden font-medium">
              <RefreshCw className="w-3.5 h-3.5 text-brand-golden animate-spin flex-shrink-0" />
              <span>Reading text & matching details (Name, Fees, College, Date)...</span>
            </div>
            <div className="flex items-center gap-2 text-brand-text/70">
              <Terminal className="w-3.5 h-3.5 text-brand-golden flex-shrink-0" />
              <span>Clean JSON output will print directly in your terminal</span>
            </div>
          </div>
        </div>
      </div>

      {/* Laser beam keyframe animation styles */}
      <style>{`
        @keyframes scanLaser {
          0% {
            top: 0%;
            opacity: 0.8;
          }
          50% {
            opacity: 1;
          }
          100% {
            top: 96%;
            opacity: 0.8;
          }
        }
      `}</style>
    </div>
  );
}
