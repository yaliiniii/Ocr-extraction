import React, { useState, useEffect } from 'react';
import Navbar from './components/Navbar';
import ImageUpload from './components/ImageUpload/ImageUpload';
import CameraScanner from './components/CameraScanner/CameraScanner';
import ResultsView from './components/Results/ResultsView';
import StoredDocumentsView from './components/StoredDocuments/StoredDocumentsView';
import CornerReviewView from './components/Scanner/CornerReviewView';
import CroppedScanProgressView from './components/Scanner/CroppedScanProgressView';
import { scanDocument, detectCorners, getStoredDocuments, getStoredDocument } from './services/api';
import {
  FileSpreadsheet,
  Building2,
  Upload,
  Camera,
  CheckCircle,
  Sparkles,
  AlertCircle,
  RefreshCw,
  ArrowRight,
  FolderArchive,
  Calendar,
  Clock,
  Eye,
  Hash,
  Terminal
} from 'lucide-react';

export default function App() {
  const [documentType, setDocumentType] = useState('bill'); // 'bill' | 'bank_passbook'
  const [inputMode, setInputMode] = useState(null); // null | 'upload' | 'camera'
  const [currentView, setCurrentView] = useState('home'); // 'home' | 'detecting_corners' | 'review_corners' | 'scanning_cropped' | 'results' | 'stored'

  const [imageFile, setImageFile] = useState(null);
  const [detectedCorners, setDetectedCorners] = useState(null);
  const [imageDimensions, setImageDimensions] = useState(null);
  const [croppedPreviewUrl, setCroppedPreviewUrl] = useState(null);

  const [isProcessing, setIsProcessing] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [processingStage, setProcessingStage] = useState('');
  const [scanResult, setScanResult] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);

  // Stored documents tracking
  const [storedCount, setStoredCount] = useState(0);
  const [recentDocs, setRecentDocs] = useState([]);

  const refreshStoredData = async () => {
    try {
      const data = await getStoredDocuments();
      if (data?.documents) {
        setStoredCount(data.documents.length);
        setRecentDocs(data.documents.slice(0, 3));
      }
    } catch (err) {
      console.warn('Could not load stored documents count:', err);
    }
  };

  useEffect(() => {
    refreshStoredData();
  }, []);

  /**
   * Step 1: User captures or uploads an image.
   * Runs DocAligner corner detection and navigates to the 4-corner review screen.
   */
  const handleImageReady = async (file) => {
    setImageFile(file);
    setErrorMessage(null);
    setCurrentView('detecting_corners');
    setProcessingStage('Detecting 4 document corners with DocAligner...');

    try {
      const res = await detectCorners(file);
      if (res && res.corners) {
        setDetectedCorners(res.corners);
        setImageDimensions(res.dimensions);
      } else {
        setDetectedCorners(null);
      }
      setCurrentView('review_corners');
    } catch (err) {
      console.warn('Corner detection error, falling back to manual adjustment:', err);
      setDetectedCorners(null);
      setCurrentView('review_corners');
    } finally {
      setProcessingStage('');
    }
  };

  /**
   * Fast Auto-Crop Path for Live Camera Scanner:
   * 4 corners were already detected live before taking picture.
   * Picture is taken, automatically cropped (excess background removed),
   * and transitions DIRECTLY to displaying ONLY the cropped document and scanning it!
   */
  const handleAutoCroppedCapture = async (file, confirmedCorners, croppedData) => {
    setImageFile(file);
    setDetectedCorners(confirmedCorners);
    if (croppedData?.dataUrl) {
      setCroppedPreviewUrl(croppedData.dataUrl);
    }

    // Immediately display ONLY that cropped document!
    setCurrentView('scanning_cropped');
    setIsProcessing(true);
    setUploadProgress(25);
    setProcessingStage('Document automatically cropped. Running PaddleOCR & structured extraction...');

    try {
      const timer1 = setTimeout(() => {
        setUploadProgress(55);
        setProcessingStage('Running PaddleOCR text recognition on cropped document...');
      }, 1200);

      const timer2 = setTimeout(() => {
        setUploadProgress(85);
        setProcessingStage('Extracting document details (Name, Fees, College, Date)...');
      }, 2800);

      const result = await scanDocument(
        file,
        documentType,
        (progress) => setUploadProgress(Math.max(progress, 30)),
        confirmedCorners
      );

      clearTimeout(timer1);
      clearTimeout(timer2);

      if (result?.corrected_image_base64) {
        setCroppedPreviewUrl(result.corrected_image_base64);
      }

      setScanResult(result);
      setCurrentView('results');
      refreshStoredData();
    } catch (err) {
      console.error('Scan processing error:', err);
      const detail =
        err.response?.data?.detail ||
        err.response?.data?.message ||
        err.message ||
        'An error occurred while scanning the cropped document.';
      setErrorMessage(detail);
      setCurrentView('home');
    } finally {
      setIsProcessing(false);
      setProcessingStage('');
    }
  };

  /**
   * Step 2: User clicks "OK" on the 4-corner review screen (Upload Image flow).
   * Immediately transitions to displaying ONLY that cropped document,
   * then runs PaddleOCR & field extraction, printing JSON in terminal.
   */
  const handleConfirmCorners = async (confirmedCorners, croppedData) => {
    setDetectedCorners(confirmedCorners);
    if (croppedData?.dataUrl) {
      setCroppedPreviewUrl(croppedData.dataUrl);
    }

    // Immediately show ONLY that cropped document!
    setCurrentView('scanning_cropped');
    setIsProcessing(true);
    setUploadProgress(25);
    setProcessingStage('Document cropped. Running PaddleOCR & structured extraction...');

    try {
      const timer1 = setTimeout(() => {
        setUploadProgress(55);
        setProcessingStage('Running PaddleOCR text recognition on cropped document...');
      }, 1200);

      const timer2 = setTimeout(() => {
        setUploadProgress(85);
        setProcessingStage('Extracting document details (Name, Fees, College, Date)...');
      }, 2800);

      const result = await scanDocument(
        imageFile,
        documentType,
        (progress) => setUploadProgress(Math.max(progress, 30)),
        confirmedCorners
      );

      clearTimeout(timer1);
      clearTimeout(timer2);

      if (result?.corrected_image_base64) {
        setCroppedPreviewUrl(result.corrected_image_base64);
      }

      setScanResult(result);
      setCurrentView('results');
      refreshStoredData();
    } catch (err) {
      console.error('Scan processing error:', err);
      const detail =
        err.response?.data?.detail ||
        err.response?.data?.message ||
        err.message ||
        'An error occurred while scanning the cropped document.';
      setErrorMessage(detail);
      setCurrentView('review_corners');
    } finally {
      setIsProcessing(false);
      setProcessingStage('');
    }
  };

  const handleReset = () => {
    setImageFile(null);
    setDetectedCorners(null);
    setImageDimensions(null);
    setCroppedPreviewUrl(null);
    setScanResult(null);
    setErrorMessage(null);
    setInputMode(null);
    setCurrentView('home');
    refreshStoredData();
  };

  const handleSelectStoredDocument = (storedDoc) => {
    const resultObj = {
      document_type: storedDoc.document_type,
      processing_status: storedDoc.processing_status,
      message: `Loaded stored document from ${storedDoc.created_at_formatted || 'history'}`,
      document_id: storedDoc.id,
      corrected_image_base64: storedDoc.corrected_image_base64 || storedDoc.thumbnail_b64,
      dynamic_fields: storedDoc.dynamic_fields || [],
      structured_data: storedDoc.structured_data || {},
      raw_text: storedDoc.raw_text || '',
      warnings: storedDoc.warnings || [],
    };
    setImageFile(null);
    setScanResult(resultObj);
    setDocumentType(storedDoc.document_type);
    setCurrentView('results');
  };

  const handleOpenRecentDoc = async (docId) => {
    try {
      const res = await getStoredDocument(docId);
      if (res?.document) {
        handleSelectStoredDocument(res.document);
      }
    } catch (err) {
      console.error('Error opening recent document:', err);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-brand-bg text-brand-text">
      <Navbar
        documentType={documentType}
        setDocumentType={(type) => {
          setDocumentType(type);
          if (currentView === 'results') {
            handleReset();
          }
        }}
        currentView={currentView === 'scanning_cropped' || currentView === 'review_corners' || currentView === 'detecting_corners' ? 'home' : currentView}
        setCurrentView={(view) => {
          if (view === 'home') {
            handleReset();
          } else {
            setCurrentView(view);
          }
        }}
        storedCount={storedCount}
      />

      <main className="flex-1 max-w-5xl w-full mx-auto px-3 sm:px-6 py-4 sm:py-8">
        {/* Error Alert Banner */}
        {errorMessage && (
          <div className="mb-6 p-4 bg-red-50 border border-brand-error/40 rounded-2xl flex items-start justify-between gap-3 text-brand-error shadow-sm">
            <div className="flex items-start gap-3">
              <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
              <div>
                <h4 className="font-semibold text-sm">Document Processing Failed</h4>
                <p className="text-xs text-brand-error/90 mt-0.5">{errorMessage}</p>
              </div>
            </div>
            <button
              onClick={() => setErrorMessage(null)}
              className="text-xs font-semibold underline hover:no-underline"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* VIEW 1: STORED DOCUMENTS & HISTORY */}
        {currentView === 'stored' && (
          <StoredDocumentsView
            onSelectDocument={handleSelectStoredDocument}
            onNavigateToScan={() => setCurrentView('home')}
          />
        )}

        {/* VIEW 2: CORNER DETECTION IN PROGRESS */}
        {currentView === 'detecting_corners' && (
          <div className="bg-white rounded-3xl p-12 max-w-md mx-auto text-center border border-brand-border shadow-sm space-y-4 my-10">
            <div className="w-16 h-16 mx-auto bg-amber-50 rounded-2xl flex items-center justify-center border border-brand-border">
              <Sparkles className="w-8 h-8 text-brand-golden animate-pulse" />
            </div>
            <h3 className="text-lg font-bold text-brand-text">Detecting Document Corners</h3>
            <p className="text-xs text-brand-muted leading-relaxed">
              DocAligner is locating the four document corners and perspective orientation...
            </p>
            <div className="w-full bg-brand-bg rounded-full h-2 border border-brand-border overflow-hidden">
              <div className="bg-brand-yellow h-full w-3/4 animate-pulse rounded-full" />
            </div>
          </div>
        )}

        {/* VIEW 3: 4 CORNER REVIEW & EXPLICIT "OK" BUTTON */}
        {currentView === 'review_corners' && (
          <CornerReviewView
            imageFile={imageFile}
            initialCorners={detectedCorners}
            imageDimensions={imageDimensions}
            onConfirmCorners={handleConfirmCorners}
            onRetake={handleReset}
            documentType={documentType}
          />
        )}

        {/* VIEW 4: DISPLAY ONLY THE CROPPED DOCUMENT (WHILE SCANNING) */}
        {currentView === 'scanning_cropped' && (
          <CroppedScanProgressView
            croppedImageUrl={croppedPreviewUrl}
            documentType={documentType}
            processingStage={processingStage}
            uploadProgress={uploadProgress}
          />
        )}

        {/* VIEW 5: RESULTS VIEW (CROPPED DOCUMENT + DETAILS, JSON IN TERMINAL) */}
        {currentView === 'results' && scanResult && (
          <ResultsView
            scanResult={scanResult}
            originalImageFile={imageFile}
            documentType={documentType}
            onReset={handleReset}
            onViewStored={() => setCurrentView('stored')}
          />
        )}

        {/* VIEW 6: HOMEPAGE & SCAN INPUT SELECTION */}
        {currentView === 'home' && (
          <div className="space-y-6 sm:space-y-8">
            {/* Hero Section */}
            <div className="text-center max-w-xl mx-auto pt-1 sm:pt-4 space-y-2">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white border border-brand-border text-[11px] font-semibold text-brand-golden shadow-xs">
                <Sparkles className="w-3.5 h-3.5 text-brand-yellow fill-brand-yellow" />
                <span>Next-Gen Document Vision & OCR</span>
              </div>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-brand-text tracking-tight">
                Smart Document Scanner
              </h2>
              <p className="text-xs sm:text-sm text-brand-muted leading-relaxed max-w-md mx-auto">
                Automatic four-corner detection, perspective crop, PaddleOCR and structured details extraction.
              </p>
            </div>

            {/* Document Type Selector (Mobile-First Segmented Control) */}
            <div className="max-w-xl mx-auto space-y-2.5">
              <div className="text-center">
                <span className="text-[11px] font-bold text-brand-muted uppercase tracking-wider">
                  Step 1: Choose Document Type
                </span>
              </div>

              <div className="bg-white p-1.5 rounded-2xl border border-brand-border shadow-xs grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setDocumentType('bill')}
                  className={`py-3.5 px-3 rounded-xl font-bold text-xs sm:text-sm flex items-center justify-center gap-2 transition-all ${
                    documentType === 'bill'
                      ? 'bg-brand-yellow text-brand-text shadow-sm border border-brand-golden ring-2 ring-brand-yellow/30'
                      : 'text-brand-muted hover:text-brand-text bg-brand-bg/50'
                  }`}
                >
                  <FileSpreadsheet className="w-4 h-4 sm:w-5 sm:h-5 text-brand-golden flex-shrink-0" />
                  <span className="truncate">Bill / Invoice</span>
                  {documentType === 'bill' && (
                    <CheckCircle className="w-3.5 h-3.5 text-brand-golden flex-shrink-0 hidden xs:inline" />
                  )}
                </button>

                <button
                  type="button"
                  onClick={() => setDocumentType('bank_passbook')}
                  className={`py-3.5 px-3 rounded-xl font-bold text-xs sm:text-sm flex items-center justify-center gap-2 transition-all ${
                    documentType === 'bank_passbook'
                      ? 'bg-brand-yellow text-brand-text shadow-sm border border-brand-golden ring-2 ring-brand-yellow/30'
                      : 'text-brand-muted hover:text-brand-text bg-brand-bg/50'
                  }`}
                >
                  <Building2 className="w-4 h-4 sm:w-5 sm:h-5 text-brand-golden flex-shrink-0" />
                  <span className="truncate">Bank Passbook</span>
                  {documentType === 'bank_passbook' && (
                    <CheckCircle className="w-3.5 h-3.5 text-brand-golden flex-shrink-0 hidden xs:inline" />
                  )}
                </button>
              </div>

              {/* Single-line concise description chip */}
              <div className="text-center">
                <span className="inline-block text-[11px] text-brand-muted bg-amber-50/70 border border-brand-border/80 px-3 py-1 rounded-full">
                  {documentType === 'bill'
                    ? '📄 Extracts College Name, Student Name, Fees, Roll No, Date & Receipt No'
                    : '🏦 Extracts Bank Name, Account Holder, Account Number, IFSC & Branch'}
                </span>
              </div>
            </div>

            {/* Input Method Selector / Active Component */}
            <div className="max-w-xl mx-auto space-y-3">
              <div className="text-center">
                <span className="text-[11px] font-bold text-brand-muted uppercase tracking-wider">
                  Step 2: Choose Input Method
                </span>
              </div>

              {!inputMode ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 sm:gap-4">
                  {/* Option A: Upload Card */}
                  <div
                    onClick={() => setInputMode('upload')}
                    className="group bg-white p-4 sm:p-5 rounded-2xl border border-brand-border shadow-xs hover:shadow-md hover:border-brand-golden cursor-pointer transition-all flex items-center sm:flex-col sm:text-center gap-3.5"
                  >
                    <div className="w-12 h-12 sm:w-14 sm:h-14 rounded-2xl bg-brand-bg group-hover:bg-brand-yellow transition-colors flex items-center justify-center flex-shrink-0 border border-brand-border">
                      <Upload className="w-5 h-5 sm:w-6 sm:h-6 text-brand-golden group-hover:text-brand-text transition-colors" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <h4 className="font-bold text-brand-text text-sm sm:text-base">Upload Image</h4>
                      <p className="text-[11px] sm:text-xs text-brand-muted mt-0.5 sm:mt-1">
                        Select document photo (JPG, PNG)
                      </p>
                    </div>
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-brand-golden flex-shrink-0 sm:mt-1">
                      <span className="hidden sm:inline">Select</span>
                      <ArrowRight className="w-4 h-4" />
                    </span>
                  </div>

                  {/* Option B: Camera Card */}
                  <div
                    onClick={() => setInputMode('camera')}
                    className="group bg-white p-4 sm:p-5 rounded-2xl border border-brand-border shadow-xs hover:shadow-md hover:border-brand-golden cursor-pointer transition-all flex items-center sm:flex-col sm:text-center gap-3.5"
                  >
                    <div className="w-12 h-12 sm:w-14 sm:h-14 rounded-2xl bg-brand-bg group-hover:bg-brand-yellow transition-colors flex items-center justify-center flex-shrink-0 border border-brand-border">
                      <Camera className="w-5 h-5 sm:w-6 sm:h-6 text-brand-golden group-hover:text-brand-text transition-colors" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <h4 className="font-bold text-brand-text text-sm sm:text-base">Scan with Camera</h4>
                      <p className="text-[11px] sm:text-xs text-brand-muted mt-0.5 sm:mt-1">
                        Take photo & auto-detect 4 corners
                      </p>
                    </div>
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-brand-golden flex-shrink-0 sm:mt-1">
                      <span className="hidden sm:inline">Open</span>
                      <ArrowRight className="w-4 h-4" />
                    </span>
                  </div>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="flex items-center justify-between px-2">
                    <button
                      onClick={() => setInputMode(null)}
                      className="text-xs font-semibold text-brand-muted hover:text-brand-text flex items-center gap-1 transition-colors"
                    >
                      <span>← Switch Input Method</span>
                    </button>
                    <span className="text-xs font-bold text-brand-golden capitalize">
                      Mode: {inputMode === 'upload' ? 'Upload Image' : 'Device Camera'}
                    </span>
                  </div>

                  {inputMode === 'upload' && (
                    <ImageUpload
                      onImageReady={handleImageReady}
                      isProcessing={isProcessing}
                    />
                  )}

                  {inputMode === 'camera' && (
                    <CameraScanner
                      onImageReady={handleImageReady}
                      onAutoCroppedCapture={handleAutoCroppedCapture}
                      onCancel={() => setInputMode(null)}
                      isProcessing={isProcessing}
                    />
                  )}
                </div>
              )}
            </div>
            {/* RECENT UPLOADED BILLS & DOCUMENTS SECTION */}
            {recentDocs.length > 0 && (
              <div className="max-w-4xl mx-auto pt-6 border-t border-brand-border">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="text-base font-bold text-brand-text flex items-center gap-2">
                      <FolderArchive className="w-4 h-4 text-brand-golden" />
                      <span>Recently Stored Documents</span>
                    </h3>
                    <p className="text-xs text-brand-muted">
                      Your uploaded bills and extracted details are automatically saved here.
                    </p>
                  </div>

                  <button
                    onClick={() => setCurrentView('stored')}
                    className="text-xs font-bold text-brand-golden hover:text-amber-950 flex items-center gap-1 transition-colors"
                  >
                    <span>View All ({storedCount})</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  {recentDocs.map((doc) => {
                    const isBill = doc.document_type === 'bill';
                    const title =
                      doc.summary?.vendor_name ||
                      doc.summary?.bank_name ||
                      doc.filename;
                    const subtitle =
                      doc.summary?.customer_name ||
                      (isBill ? 'Bill / Receipt' : 'Passbook');

                    return (
                      <div
                        key={doc.id}
                        onClick={() => handleOpenRecentDoc(doc.id)}
                        className="p-4 bg-white rounded-2xl border border-brand-border hover:border-brand-golden hover:shadow-md cursor-pointer transition-all flex flex-col justify-between group"
                      >
                        <div>
                          <div className="flex items-center justify-between text-[11px] mb-2">
                            <span className="font-semibold text-brand-golden">
                              {isBill ? 'Bill' : 'Passbook'}
                            </span>
                            <span className="text-brand-muted flex items-center gap-1">
                              <Clock className="w-3 h-3" />
                              <span>{doc.created_at_formatted?.split(',')[0] || 'Recently'}</span>
                            </span>
                          </div>

                          <div className="flex items-start gap-3 mb-3">
                            {doc.thumbnail_b64 ? (
                              <img
                                src={doc.thumbnail_b64}
                                alt="Doc"
                                className="w-12 h-14 object-cover rounded-lg border border-brand-border flex-shrink-0"
                              />
                            ) : (
                              <div className="w-12 h-14 rounded-lg bg-brand-bg border border-brand-border flex items-center justify-center flex-shrink-0">
                                <FileSpreadsheet className="w-6 h-6 text-brand-golden" />
                              </div>
                            )}

                            <div className="flex-1 min-w-0">
                              <h5 className="text-xs font-bold text-brand-text truncate group-hover:text-amber-900 transition-colors">
                                {title}
                              </h5>
                              <p className="text-[11px] text-brand-muted truncate mt-0.5">
                                {subtitle}
                              </p>
                              {doc.fields_count > 0 && (
                                <span className="inline-block mt-1 text-[10px] font-semibold text-brand-golden bg-amber-50 px-1.5 py-0.5 rounded border border-brand-border">
                                  {doc.fields_count} fields
                                </span>
                              )}
                            </div>
                          </div>
                        </div>

                        <div className="pt-2 border-t border-brand-border/60 flex items-center justify-between text-[11px]">
                          <span className="text-brand-muted font-mono truncate max-w-[120px]">
                            {doc.id}
                          </span>
                          <span className="text-brand-golden font-semibold group-hover:translate-x-0.5 transition-transform flex items-center gap-0.5">
                            <span>Open</span>
                            <ArrowRight className="w-3 h-3" />
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="mt-auto py-6 border-t border-brand-border bg-white text-center text-xs text-brand-muted">
        <p>© 2026 Smart Document Scanner • Modern Computer Vision & Financial OCR Pipeline</p>
      </footer>
    </div>
  );
}
