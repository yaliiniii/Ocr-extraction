import React from 'react';
import { Scan, FolderArchive, FileText } from 'lucide-react';

export default function Navbar({
  documentType,
  setDocumentType,
  currentView,
  setCurrentView,
  storedCount = 0
}) {
  return (
    <header className="sticky top-0 z-30 bg-white/95 backdrop-blur-md border-b border-brand-border">
      <div className="max-w-6xl mx-auto px-3 sm:px-6 h-14 sm:h-16 flex items-center justify-between">
        {/* Brand Logo & Title */}
        <div
          onClick={() => setCurrentView('home')}
          className="flex items-center gap-2.5 sm:gap-3 cursor-pointer group"
        >
          <div className="w-8 h-8 sm:w-10 sm:h-10 rounded-xl bg-brand-yellow flex items-center justify-center shadow-sm group-hover:bg-brand-golden transition-colors flex-shrink-0">
            <Scan className="w-4 h-4 sm:w-5 sm:h-5 text-brand-text" />
          </div>
          <div>
            <h1 className="text-xs sm:text-base font-bold text-brand-text leading-tight group-hover:text-amber-950 transition-colors">
              Smart Scanner
            </h1>
            <p className="text-[10px] sm:text-[11px] text-brand-muted font-medium hidden sm:block">
              Bill & Bank Passbook AI OCR
            </p>
          </div>
        </div>

        {/* Navigation & Document Type Switcher */}
        <div className="flex items-center gap-1.5 sm:gap-3">
          {/* Main Navigation Tabs: Scanner vs Stored Documents */}
          <div className="bg-brand-bg p-1 rounded-xl border border-brand-border flex items-center text-xs font-semibold">
            <button
              onClick={() => setCurrentView('home')}
              className={`px-2.5 sm:px-3 py-1.5 rounded-lg transition-all flex items-center gap-1 sm:gap-1.5 text-xs ${
                currentView === 'home' || currentView === 'results'
                  ? 'bg-brand-yellow text-brand-text shadow-sm'
                  : 'text-brand-muted hover:text-brand-text'
              }`}
            >
              <Scan className="w-3.5 h-3.5 flex-shrink-0" />
              <span>Scan</span>
            </button>
            <button
              onClick={() => setCurrentView('stored')}
              className={`px-2.5 sm:px-3 py-1.5 rounded-lg transition-all flex items-center gap-1 sm:gap-1.5 text-xs ${
                currentView === 'stored'
                  ? 'bg-brand-yellow text-brand-text shadow-sm'
                  : 'text-brand-muted hover:text-brand-text'
              }`}
            >
              <FolderArchive className="w-3.5 h-3.5 flex-shrink-0" />
              <span>Stored</span>
              {storedCount > 0 && (
                <span className="ml-0.5 px-1.5 py-0.2 rounded-full text-[10px] bg-amber-950/10 text-brand-text font-bold">
                  {storedCount}
                </span>
              )}
            </button>
          </div>

          {/* Document Type Switcher (Only on scanner / results) */}
          {(currentView === 'home' || currentView === 'results') && (
            <div className="hidden sm:flex bg-brand-bg p-1 rounded-xl border border-brand-border items-center text-xs font-semibold">
              <button
                onClick={() => setDocumentType('bill')}
                className={`px-2.5 py-1.5 rounded-lg transition-all ${
                  documentType === 'bill'
                    ? 'bg-white text-brand-text shadow-xs border border-brand-border'
                    : 'text-brand-muted hover:text-brand-text'
                }`}
              >
                Bill
              </button>
              <button
                onClick={() => setDocumentType('bank_passbook')}
                className={`px-2.5 py-1.5 rounded-lg transition-all ${
                  documentType === 'bank_passbook'
                    ? 'bg-white text-brand-text shadow-xs border border-brand-border'
                    : 'text-brand-muted hover:text-brand-text'
                }`}
              >
                Passbook
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
