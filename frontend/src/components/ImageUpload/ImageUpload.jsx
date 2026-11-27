import React, { useState, useRef } from 'react';
import { UploadCloud, Image as ImageIcon, X, RefreshCw, ArrowRight, AlertCircle } from 'lucide-react';

export default function ImageUpload({ onImageReady, isProcessing }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState(null);
  const fileInputRef = useRef(null);

  const MAX_SIZE = 15 * 1024 * 1024; // 15MB
  const VALID_TYPES = ['image/jpeg', 'image/png', 'image/jpg'];

  const validateAndSetFile = (file) => {
    setError(null);
    if (!file) return;

    if (!VALID_TYPES.includes(file.type.toLowerCase())) {
      setError('Please upload a valid document image (JPG, JPEG, or PNG).');
      return;
    }

    if (file.size > MAX_SIZE) {
      setError(`File size (${(file.size / (1024 * 1024)).toFixed(1)}MB) exceeds the 15MB limit.`);
      return;
    }

    setSelectedFile(file);
    const objectUrl = URL.createObjectURL(file);
    setPreviewUrl(objectUrl);
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      validateAndSetFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      validateAndSetFile(e.target.files[0]);
    }
  };

  const handleRemove = () => {
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
    }
    setSelectedFile(null);
    setPreviewUrl(null);
    setError(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleContinue = () => {
    if (selectedFile && onImageReady) {
      onImageReady(selectedFile);
    }
  };

  return (
    <div className="w-full max-w-2xl mx-auto">
      {error && (
        <div className="mb-4 p-3 bg-red-50 border border-brand-error/30 rounded-xl flex items-center gap-3 text-brand-error text-sm">
          <AlertCircle className="w-5 h-5 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {!previewUrl ? (
        <div
          onDragEnter={handleDrag}
          onDragLeave={handleDrag}
          onDragOver={handleDrag}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`relative border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition-all duration-200 bg-white shadow-sm hover:shadow-md ${
            dragActive
              ? 'border-brand-golden bg-amber-50/50 scale-[1.01]'
              : 'border-brand-border hover:border-brand-golden'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".jpg,.jpeg,.png,image/jpeg,image/png"
            onChange={handleFileChange}
            className="hidden"
          />
          <div className="w-16 h-16 mx-auto mb-4 bg-brand-bg rounded-full flex items-center justify-center border border-brand-border">
            <UploadCloud className="w-8 h-8 text-brand-golden" />
          </div>
          <h3 className="text-lg font-semibold text-brand-text mb-1">
            Upload document image
          </h3>
          <p className="text-sm text-brand-muted mb-4">
            Drag & drop your bill or bank passbook here, or click to browse files
          </p>
          <div className="inline-flex items-center gap-2 text-xs font-medium text-brand-muted bg-brand-bg px-3 py-1.5 rounded-full border border-brand-border">
            <span>Supports JPG, JPEG, PNG</span>
            <span>•</span>
            <span>Max 15MB</span>
          </div>
        </div>
      ) : (
        <div className="bg-white rounded-2xl p-6 border border-brand-border shadow-sm">
          <div className="flex items-center justify-between mb-4 pb-3 border-b border-brand-border/60">
            <div className="flex items-center gap-2">
              <ImageIcon className="w-5 h-5 text-brand-golden" />
              <span className="font-semibold text-brand-text text-sm truncate max-w-xs">
                {selectedFile?.name}
              </span>
              <span className="text-xs text-brand-muted">
                ({(selectedFile?.size / (1024 * 1024)).toFixed(2)} MB)
              </span>
            </div>
            <button
              onClick={handleRemove}
              disabled={isProcessing}
              className="p-1.5 text-brand-muted hover:text-brand-error hover:bg-red-50 rounded-lg transition-colors"
              title="Remove image"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          <div className="relative rounded-xl overflow-hidden bg-brand-bg border border-brand-border max-h-[420px] flex items-center justify-center mb-6">
            <img
              src={previewUrl}
              alt="Selected preview"
              className="max-h-[420px] w-auto object-contain mx-auto"
            />
          </div>

          <div className="flex flex-col sm:flex-row gap-3 justify-end">
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isProcessing}
              className="px-4 py-2.5 rounded-xl border border-brand-border text-brand-text text-sm font-medium hover:bg-brand-bg flex items-center justify-center gap-2 transition-colors"
            >
              <RefreshCw className="w-4 h-4 text-brand-golden" />
              Replace Image
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept=".jpg,.jpeg,.png,image/jpeg,image/png"
              onChange={handleFileChange}
              className="hidden"
            />
            <button
              type="button"
              onClick={handleContinue}
              disabled={isProcessing}
              className="px-6 py-2.5 rounded-xl bg-brand-yellow hover:bg-brand-golden text-brand-text font-semibold text-sm shadow-sm hover:shadow transition-all flex items-center justify-center gap-2 disabled:opacity-50"
            >
              <span>{isProcessing ? 'Processing Document...' : 'Detect Corners & Align'}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
