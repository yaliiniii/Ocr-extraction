import React, { useState } from 'react';
import {
  CheckCircle2,
  AlertTriangle,
  XCircle,
  RotateCcw,
  Eye,
  ScanLine,
  SlidersHorizontal,
  ChevronDown,
  ChevronUp,
  Plus,
  Trash2,
  Sparkles,
  FolderArchive,
  Check,
  Terminal,
  Maximize2
} from 'lucide-react';

export default function ResultsView({
  scanResult,
  originalImageFile,
  documentType,
  onReset,
  onViewStored
}) {
  // Initialize dynamic fields list from backend
  const [fields, setFields] = useState(() => {
    if (scanResult?.dynamic_fields && scanResult.dynamic_fields.length > 0) {
      return scanResult.dynamic_fields;
    }
    const sData = scanResult?.structured_data || {};
    const fallback = [];
    const ignoreKeys = ['document_type', 'processing_status', 'fields_detail', 'dynamic_fields'];
    for (const [k, v] of Object.entries(sData)) {
      if (!ignoreKeys.includes(k) && v !== null && v !== '') {
        const prettyLabel = k
          .split('_')
          .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
          .join(' ');
        fallback.push({
          key: k,
          label: prettyLabel,
          value: String(v),
          confidence: 0.9,
          needs_review: false,
        });
      }
    }
    return fallback;
  });

  const [showRawText, setShowRawText] = useState(false);
  const [showAddField, setShowAddField] = useState(false);
  const [newFieldLabel, setNewFieldLabel] = useState('');
  const [newFieldValue, setNewFieldValue] = useState('');
  const [isZoomed, setIsZoomed] = useState(false);

  // Update existing field value
  const handleFieldValueChange = (index, newValue) => {
    setFields((prev) => {
      const updated = [...prev];
      updated[index] = { ...updated[index], value: newValue, needs_review: false };
      return updated;
    });
  };

  // Remove field
  const handleRemoveField = (index) => {
    setFields((prev) => prev.filter((_, i) => i !== index));
  };

  // Add custom field
  const handleAddCustomField = (e) => {
    e.preventDefault();
    if (!newFieldLabel.trim()) return;
    const key = newFieldLabel.toLowerCase().replace(/[^a-z0-9]/g, '_');
    setFields((prev) => [
      ...prev,
      {
        key,
        label: newFieldLabel.trim(),
        value: newFieldValue.trim(),
        confidence: 1.0,
        needs_review: false,
      },
    ]);
    setNewFieldLabel('');
    setNewFieldValue('');
    setShowAddField(false);
  };

  const originalUrl = originalImageFile ? URL.createObjectURL(originalImageFile) : null;
  const croppedUrl = scanResult?.corrected_image_base64 || originalUrl;

  const statusConfig = {
    completed: {
      label: 'Extraction Complete',
      icon: CheckCircle2,
      bg: 'bg-green-50',
      text: 'text-brand-success',
      border: 'border-green-200',
    },
    partial: {
      label: 'Partial Match (Review Required)',
      icon: AlertTriangle,
      bg: 'bg-amber-50',
      text: 'text-brand-golden',
      border: 'border-brand-border',
    },
    warning: {
      label: 'Low Confidence (Review Required)',
      icon: AlertTriangle,
      bg: 'bg-amber-50',
      text: 'text-brand-golden',
      border: 'border-brand-border',
    },
    failed: {
      label: 'Processing Failed',
      icon: XCircle,
      bg: 'bg-red-50',
      text: 'text-brand-error',
      border: 'border-red-200',
    },
  };

  const currentStatus = statusConfig[scanResult?.processing_status] || statusConfig.completed;
  const StatusIcon = currentStatus.icon;

  const cropDims = scanResult?.corrected_dimensions || scanResult?.original_dimensions || { width: 0, height: 0 };

  const extractionAccuracy = (() => {
    if (typeof scanResult?.extraction_accuracy === 'number') {
      return scanResult.extraction_accuracy;
    }
    const confs = fields
      .map((f) => f.confidence)
      .filter((c) => typeof c === 'number' && !Number.isNaN(c));
    if (confs.length === 0) return null;
    const avg = confs.reduce((sum, c) => sum + c, 0) / confs.length;
    return Math.round(avg * 1000) / 10;
  })();

  const accuracyStyle =
    extractionAccuracy == null
      ? ''
      : extractionAccuracy >= 85
        ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
        : extractionAccuracy >= 65
          ? 'bg-amber-50 text-amber-800 border-amber-200'
          : 'bg-red-50 text-red-700 border-red-200';

  return (
    <div className="w-full max-w-6xl mx-auto space-y-6">
      {/* Top Banner & Status */}
      <div className="bg-white rounded-2xl p-6 border border-brand-border shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <span className="uppercase tracking-wider text-xs font-bold text-brand-muted">
              {documentType === 'bill' ? 'Bill / Invoice' : 'Bank Passbook'}
            </span>
            <div
              className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold border ${currentStatus.bg} ${currentStatus.text} ${currentStatus.border}`}
            >
              <StatusIcon className="w-3.5 h-3.5" />
              <span>{currentStatus.label}</span>
            </div>
            {extractionAccuracy !== null && (
              <div
                className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold border ${accuracyStyle}`}
                title="Overall OCR and field extraction accuracy"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>Accuracy: {extractionAccuracy.toFixed(1)}%</span>
              </div>
            )}
          </div>
          <h2 className="text-xl font-bold text-brand-text">
            {fields.length > 0
              ? `${fields.length} Detail${fields.length > 1 ? 's' : ''} Detected from Document`
              : 'Scan & Extraction Results'}
          </h2>
          <div className="flex flex-wrap items-center gap-3 mt-1 text-xs text-brand-muted">
            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-800 bg-emerald-50 px-2 py-0.5 rounded-md border border-emerald-200">
              <Check className="w-3 h-3 text-emerald-600" />
              <span>Auto-saved to Stored Documents</span>
            </span>
            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-brand-text/90 bg-amber-50 px-2 py-0.5 rounded-md border border-brand-border">
              <Terminal className="w-3 h-3 text-brand-golden" />
              <span>JSON Details Printed in Terminal</span>
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2.5 self-end md:self-auto">
          {onViewStored && (
            <button
              onClick={onViewStored}
              className="px-3.5 py-2 rounded-xl border border-brand-border bg-white text-brand-text font-semibold text-xs shadow-xs hover:bg-brand-bg hover:border-brand-golden transition-all flex items-center gap-1.5"
            >
              <FolderArchive className="w-3.5 h-3.5 text-brand-golden" />
              <span>All Stored Bills</span>
            </button>
          )}

          <button
            onClick={onReset}
            className="px-4 py-2 rounded-xl bg-brand-yellow hover:bg-brand-golden text-brand-text font-semibold text-xs shadow-sm hover:shadow transition-all flex items-center gap-2"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Scan Another</span>
          </button>
        </div>
      </div>

      {/* Warnings Banner if any */}
      {scanResult?.warnings && scanResult.warnings.length > 0 && (
        <div className="p-4 bg-amber-50/70 border border-brand-border rounded-xl">
          <div className="flex items-center gap-2 text-xs font-semibold text-brand-golden mb-1">
            <AlertTriangle className="w-4 h-4 flex-shrink-0" />
            <span>Processing Notes:</span>
          </div>
          <ul className="text-xs text-brand-text/80 pl-6 list-disc space-y-0.5">
            {scanResult.warnings.map((w, idx) => (
              <li key={idx}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Main 2-Column Showcase: CROPPED DOCUMENT (LEFT) + EXTRACTED DETAILS (RIGHT) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 sm:gap-6 items-start">
        {/* Left Column: ONLY THE CROPPED DOCUMENT */}
        <div className="lg:col-span-5 space-y-3">
          <div className="bg-white rounded-2xl p-4 sm:p-5 border border-brand-border shadow-sm flex flex-col">
            <div className="flex items-center justify-between mb-3 pb-2 border-b border-brand-border/60">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-brand-golden" />
                <h4 className="font-bold text-sm text-brand-text">Cropped Document</h4>
              </div>
              <div className="flex items-center gap-2">
                {cropDims.width > 0 && (
                  <span className="text-[11px] font-mono text-brand-muted">
                    {cropDims.width} × {cropDims.height} px
                  </span>
                )}
                <button
                  onClick={() => setIsZoomed(!isZoomed)}
                  className="p-1 text-brand-muted hover:text-brand-text transition-colors"
                  title="Expand / Zoom"
                >
                  <Maximize2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            {/* ONLY the Cropped Image Showcase */}
            <div className="relative rounded-xl overflow-hidden bg-gray-900 border border-brand-border flex items-center justify-center min-h-[220px] sm:min-h-[380px] p-2">
              {croppedUrl ? (
                <img
                  src={croppedUrl}
                  alt="Only the cropped document"
                  className={`w-auto object-contain rounded-lg transition-all ${
                    isZoomed ? 'max-h-[80vh]' : 'max-h-[320px] sm:max-h-[460px]'
                  }`}
                />
              ) : (
                <p className="text-xs text-gray-400">No cropped image available</p>
              )}
            </div>

            <div className="mt-3 flex items-center justify-between text-[11px] text-brand-muted">
              <span className="text-emerald-700 font-semibold flex items-center gap-1">
                <Check className="w-3 h-3 text-emerald-600" />
                <span>Perspective corrected</span>
              </span>
              <span>Only document area retained</span>
            </div>
          </div>
        </div>

        {/* Right Column: EXTRACTED DYNAMIC DETAILS */}
        <div className="lg:col-span-7 space-y-4">
          <div className="bg-white rounded-2xl p-6 border border-brand-border shadow-sm">
            <div className="flex items-center justify-between mb-5 pb-3 border-b border-brand-border/60">
              <div>
                <h3 className="text-base font-bold text-brand-text flex items-center gap-2">
                  <SlidersHorizontal className="w-4 h-4 text-brand-golden" />
                  <span>Extracted Document Details</span>
                </h3>
                <p className="text-xs text-brand-muted mt-0.5">
                  Actual details extracted from the bill. Click any value to edit.
                </p>
              </div>

              <button
                onClick={() => setShowAddField(!showAddField)}
                className="px-3.5 py-1.5 rounded-xl border border-brand-border bg-brand-bg hover:bg-brand-yellow/30 text-brand-text text-xs font-semibold flex items-center gap-1.5 transition-colors"
              >
                <Plus className="w-3.5 h-3.5 text-brand-golden" />
                <span>Add Field</span>
              </button>
            </div>

            {/* Add Custom Field Form */}
            {showAddField && (
              <form
                onSubmit={handleAddCustomField}
                className="mb-5 p-4 bg-brand-bg/80 border border-brand-border rounded-xl flex flex-col sm:flex-row items-center gap-3"
              >
                <input
                  type="text"
                  placeholder="Field Name (e.g. Semester, Branch)"
                  value={newFieldLabel}
                  onChange={(e) => setNewFieldLabel(e.target.value)}
                  className="w-full sm:w-1/3 px-3 py-2 bg-white rounded-lg border border-brand-border text-xs text-brand-text focus:outline-none focus:ring-2 focus:ring-brand-golden"
                />
                <input
                  type="text"
                  placeholder="Value (e.g. 5th Sem, Mechanical)"
                  value={newFieldValue}
                  onChange={(e) => setNewFieldValue(e.target.value)}
                  className="w-full sm:w-1/2 px-3 py-2 bg-white rounded-lg border border-brand-border text-xs text-brand-text focus:outline-none focus:ring-2 focus:ring-brand-golden"
                />
                <div className="flex items-center gap-2 w-full sm:w-auto justify-end">
                  <button
                    type="submit"
                    className="px-4 py-2 bg-brand-yellow hover:bg-brand-golden text-brand-text font-semibold text-xs rounded-lg transition-colors"
                  >
                    Save
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowAddField(false)}
                    className="px-3 py-2 text-xs text-brand-muted hover:text-brand-text"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}

            {/* Dynamic Fields Grid */}
            {fields.length > 0 ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                {fields.map((f, idx) => {
                  const confidence = f.confidence != null ? (f.confidence * 100).toFixed(0) : null;
                  const needsReview = f.needs_review || !f.value;

                  return (
                    <div
                      key={idx}
                      className={`group p-3.5 rounded-xl border transition-all ${
                        needsReview
                          ? 'border-brand-golden/70 bg-amber-50/40'
                          : 'border-brand-border bg-white hover:border-brand-golden/60'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1.5">
                        <label className="text-xs font-bold text-brand-text uppercase tracking-wider truncate max-w-[180px]">
                          {f.label}
                        </label>
                        <div className="flex items-center gap-1.5">
                          {confidence && (
                            <span className="text-[10px] font-mono text-brand-muted">
                              {confidence}%
                            </span>
                          )}
                          {needsReview ? (
                            <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-brand-yellow/30 text-brand-golden border border-brand-border">
                              Verify
                            </span>
                          ) : (
                            <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-green-100 text-brand-success">
                              Extracted
                            </span>
                          )}
                          <button
                            type="button"
                            onClick={() => handleRemoveField(idx)}
                            className="opacity-0 group-hover:opacity-100 p-1 text-brand-muted hover:text-brand-error transition-opacity"
                            title="Remove field"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>

                      <input
                        type="text"
                        value={f.value ?? ''}
                        onChange={(e) => handleFieldValueChange(idx, e.target.value)}
                        placeholder="Enter value"
                        className="w-full px-3 py-2 bg-white rounded-lg border border-brand-border/80 text-brand-text text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-brand-golden focus:border-brand-golden transition-all"
                      />
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="text-center py-10 bg-brand-bg/50 rounded-xl border border-dashed border-brand-border">
                <p className="text-sm font-medium text-brand-text">No labeled details detected automatically.</p>
                <p className="text-xs text-brand-muted mt-1">
                  You can click "+ Add Field" above to add details manually.
                </p>
              </div>
            )}
          </div>

          {/* Raw OCR Text Accordion */}
          <div className="bg-white rounded-2xl border border-brand-border shadow-sm overflow-hidden">
            <button
              onClick={() => setShowRawText(!showRawText)}
              className="w-full p-4 flex items-center justify-between text-left hover:bg-brand-bg transition-colors"
            >
              <div className="flex items-center gap-2">
                <ScanLine className="w-4 h-4 text-brand-golden" />
                <span className="text-sm font-semibold text-brand-text">
                  Extracted OCR Lines ({scanResult?.extracted_text_blocks?.length || 0} lines)
                </span>
              </div>
              {showRawText ? (
                <ChevronUp className="w-4 h-4 text-brand-muted" />
              ) : (
                <ChevronDown className="w-4 h-4 text-brand-muted" />
              )}
            </button>
            {showRawText && (
              <div className="p-4 border-t border-brand-border/60 bg-gray-50/50">
                <pre className="font-mono text-xs text-brand-text bg-white p-4 rounded-xl border border-brand-border overflow-x-auto max-h-56 leading-relaxed whitespace-pre-wrap">
                  {scanResult?.raw_text || 'No raw text extracted.'}
                </pre>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
