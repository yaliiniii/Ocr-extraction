import React, { useState, useEffect } from 'react';
import {
  FolderArchive,
  Search,
  Trash2,
  ExternalLink,
  Calendar,
  Building,
  User,
  CreditCard,
  Hash,
  Clock,
  ArrowRight,
  Filter,
  CheckCircle2,
  AlertTriangle,
  FileSpreadsheet,
  Building2,
  RotateCcw,
  Eye,
  X,
  Sparkles
} from 'lucide-react';
import { getStoredDocuments, getStoredDocument, deleteStoredDocument, clearAllStoredDocuments } from '../../services/api';

export default function StoredDocumentsView({
  onSelectDocument,
  onNavigateToScan,
}) {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [filterType, setFilterType] = useState('all'); // 'all', 'bill', 'bank_passbook'
  const [selectedPreviewImage, setSelectedPreviewImage] = useState(null);
  const [deletingId, setDeletingId] = useState(null);

  const fetchDocuments = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getStoredDocuments();
      setDocuments(data.documents || []);
    } catch (err) {
      console.error('Failed to load stored documents:', err);
      setError('Could not load stored documents from server.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDocuments();
  }, []);

  const handleDelete = async (docId, e) => {
    e.stopPropagation();
    if (!window.confirm('Are you sure you want to delete this document from history?')) {
      return;
    }
    setDeletingId(docId);
    try {
      await deleteStoredDocument(docId);
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
    } catch (err) {
      console.error('Failed to delete document:', err);
      alert('Could not delete document.');
    } finally {
      setDeletingId(null);
    }
  };

  const handleClearAll = async () => {
    if (!window.confirm('Are you sure you want to clear ALL stored documents? This action cannot be undone.')) {
      return;
    }
    try {
      await clearAllStoredDocuments();
      setDocuments([]);
    } catch (err) {
      console.error('Failed to clear documents:', err);
      alert('Could not clear documents.');
    }
  };

  const handleOpenDetails = async (docId) => {
    try {
      const res = await getStoredDocument(docId);
      if (res?.document) {
        onSelectDocument(res.document);
      }
    } catch (err) {
      console.error('Failed to open document details:', err);
      alert('Could not open document details.');
    }
  };

  // Filtered documents
  const filteredDocuments = documents.filter((doc) => {
    // Type filter
    if (filterType !== 'all' && doc.document_type !== filterType) {
      return false;
    }
    // Search query
    if (searchQuery.trim()) {
      const query = searchQuery.toLowerCase();
      const filenameMatch = doc.filename?.toLowerCase().includes(query);
      const typeMatch = doc.document_type?.toLowerCase().includes(query);
      const summaryValues = Object.values(doc.summary || {}).join(' ').toLowerCase();
      return filenameMatch || typeMatch || summaryValues.includes(query);
    }
    return true;
  });

  const billCount = documents.filter((d) => d.document_type === 'bill').length;
  const passbookCount = documents.filter((d) => d.document_type === 'bank_passbook').length;

  return (
    <div className="w-full max-w-6xl mx-auto px-4 sm:px-6 py-8">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-8 pb-6 border-b border-brand-border">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-brand-yellow/30 text-amber-900 border border-brand-border">
              Archive & History
            </span>
            <span className="text-xs text-brand-muted">
              {documents.length} document{documents.length !== 1 ? 's' : ''} stored
            </span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-brand-text">
            Stored Documents & Details
          </h1>
          <p className="text-sm text-brand-muted mt-1">
            Browse and access all previously uploaded bills, fee receipts, and bank passbooks.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {documents.length > 0 && (
            <button
              onClick={handleClearAll}
              className="px-3.5 py-2 rounded-xl border border-red-200 text-red-600 hover:bg-red-50 text-xs font-semibold flex items-center gap-1.5 transition-colors"
              title="Delete all stored documents"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Clear All</span>
            </button>
          )}

          <button
            onClick={onNavigateToScan}
            className="px-4 py-2.5 rounded-xl bg-brand-yellow hover:bg-brand-golden text-brand-text text-xs font-semibold shadow-sm hover:shadow transition-all flex items-center gap-2"
          >
            <RotateCcw className="w-4 h-4" />
            <span>Scan New Document</span>
          </button>
        </div>
      </div>

      {/* Search & Filter Toolbar */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4 mb-6">
        {/* Search Bar */}
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-brand-muted" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search by student, college, amount, roll no, date..."
            className="w-full pl-10 pr-4 py-2 text-xs rounded-xl border border-brand-border bg-white text-brand-text placeholder-brand-muted focus:outline-none focus:ring-2 focus:ring-brand-golden/50"
          />
          {searchQuery && (
            <button
              onClick={() => setSearchQuery('')}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-brand-muted hover:text-brand-text"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {/* Filter Tabs */}
        <div className="bg-white p-1 rounded-xl border border-brand-border flex items-center text-xs font-semibold shadow-sm">
          <button
            onClick={() => setFilterType('all')}
            className={`px-3 py-1.5 rounded-lg transition-all ${
              filterType === 'all'
                ? 'bg-brand-yellow text-brand-text shadow-sm'
                : 'text-brand-muted hover:text-brand-text'
            }`}
          >
            All ({documents.length})
          </button>
          <button
            onClick={() => setFilterType('bill')}
            className={`px-3 py-1.5 rounded-lg transition-all ${
              filterType === 'bill'
                ? 'bg-brand-yellow text-brand-text shadow-sm'
                : 'text-brand-muted hover:text-brand-text'
            }`}
          >
            Bills ({billCount})
          </button>
          <button
            onClick={() => setFilterType('bank_passbook')}
            className={`px-3 py-1.5 rounded-lg transition-all ${
              filterType === 'bank_passbook'
                ? 'bg-brand-yellow text-brand-text shadow-sm'
                : 'text-brand-muted hover:text-brand-text'
            }`}
          >
            Passbooks ({passbookCount})
          </button>
        </div>
      </div>

      {/* Loading State */}
      {loading && (
        <div className="py-20 text-center">
          <div className="w-10 h-10 border-4 border-brand-yellow border-t-transparent rounded-full animate-spin mx-auto mb-3" />
          <p className="text-sm font-medium text-brand-muted">Loading stored documents...</p>
        </div>
      )}

      {/* Error State */}
      {!loading && error && (
        <div className="p-6 bg-red-50 border border-red-200 rounded-2xl text-center">
          <p className="text-sm text-red-600 mb-3">{error}</p>
          <button
            onClick={fetchDocuments}
            className="px-4 py-2 bg-white border border-red-200 rounded-xl text-xs font-semibold text-red-700 hover:bg-red-50"
          >
            Try Again
          </button>
        </div>
      )}

      {/* Empty State */}
      {!loading && !error && filteredDocuments.length === 0 && (
        <div className="bg-white rounded-3xl border border-brand-border p-12 text-center max-w-xl mx-auto shadow-sm">
          <div className="w-16 h-16 rounded-2xl bg-brand-yellow/20 flex items-center justify-center mx-auto mb-4 text-brand-golden">
            <FolderArchive className="w-8 h-8" />
          </div>
          <h3 className="text-lg font-bold text-brand-text mb-2">
            {documents.length === 0 ? 'No Stored Documents Yet' : 'No Matching Documents Found'}
          </h3>
          <p className="text-xs text-brand-muted mb-6 max-w-md mx-auto">
            {documents.length === 0
              ? 'Whenever you scan or upload a bill or bank passbook, it is automatically stored here along with all detected details.'
              : 'Try clearing your search query or switching filters to see more results.'}
          </p>
          {documents.length === 0 ? (
            <button
              onClick={onNavigateToScan}
              className="px-6 py-2.5 rounded-xl bg-brand-yellow hover:bg-brand-golden text-brand-text text-sm font-semibold shadow-sm hover:shadow transition-all inline-flex items-center gap-2"
            >
              <Sparkles className="w-4 h-4" />
              <span>Scan Your First Document</span>
            </button>
          ) : (
            <button
              onClick={() => {
                setSearchQuery('');
                setFilterType('all');
              }}
              className="px-4 py-2 rounded-xl border border-brand-border text-brand-text text-xs font-medium hover:bg-brand-bg"
            >
              Reset Filters
            </button>
          )}
        </div>
      )}

      {/* Document Grid */}
      {!loading && !error && filteredDocuments.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredDocuments.map((doc) => {
            const isBill = doc.document_type === 'bill';
            const primaryTitle =
              doc.summary?.vendor_name ||
              doc.summary?.bank_name ||
              doc.filename ||
              'Scanned Document';
            const secondaryTitle =
              doc.summary?.customer_name ||
              (isBill ? 'Bill / Invoice' : 'Bank Passbook');
            const totalAmount = doc.summary?.total_amount;
            const docDate = doc.summary?.date;
            const docIdNumber = doc.summary?.roll_number || doc.summary?.bill_number || doc.summary?.account_number;

            return (
              <div
                key={doc.id}
                className="bg-white rounded-2xl border border-brand-border hover:border-brand-golden hover:shadow-md transition-all flex flex-col overflow-hidden group"
              >
                {/* Card Top: Type badge & Date */}
                <div className="p-4 pb-3 flex items-center justify-between border-b border-brand-border/40">
                  <span
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-semibold ${
                      isBill
                        ? 'bg-amber-100/70 text-amber-900 border border-brand-border'
                        : 'bg-blue-50 text-blue-900 border border-blue-200'
                    }`}
                  >
                    {isBill ? (
                      <FileSpreadsheet className="w-3 h-3 text-brand-golden" />
                    ) : (
                      <Building2 className="w-3 h-3 text-blue-600" />
                    )}
                    <span>{isBill ? 'Bill / Receipt' : 'Bank Passbook'}</span>
                  </span>

                  <div className="flex items-center gap-2">
                    <span className="text-[11px] text-brand-muted flex items-center gap-1">
                      <Clock className="w-3 h-3 text-brand-muted" />
                      <span>{doc.created_at_formatted || 'Recently'}</span>
                    </span>

                    <button
                      onClick={(e) => handleDelete(doc.id, e)}
                      disabled={deletingId === doc.id}
                      className="p-1 text-brand-muted hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                      title="Delete document"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {/* Card Body: Thumbnail & Details */}
                <div className="p-4 flex-1 flex flex-col">
                  {/* Thumbnail & Title Row */}
                  <div className="flex items-start gap-3 mb-3">
                    {/* Thumbnail */}
                    <div
                      onClick={() => doc.thumbnail_b64 && setSelectedPreviewImage(doc.thumbnail_b64)}
                      className="relative w-20 h-24 rounded-xl bg-brand-bg border border-brand-border overflow-hidden flex-shrink-0 cursor-pointer group/thumb"
                      title="Click to preview"
                    >
                      {doc.thumbnail_b64 ? (
                        <img
                          src={doc.thumbnail_b64}
                          alt="Thumbnail"
                          className="w-full h-full object-cover group-hover/thumb:scale-105 transition-transform"
                        />
                      ) : (
                        <div className="w-full h-full flex items-center justify-center text-brand-muted text-[10px]">
                          No image
                        </div>
                      )}
                      <div className="absolute inset-0 bg-black/30 opacity-0 group-hover/thumb:opacity-100 transition-opacity flex items-center justify-center text-white">
                        <Eye className="w-4 h-4" />
                      </div>
                    </div>

                    {/* Titles */}
                    <div className="flex-1 min-w-0">
                      <h4 className="text-sm font-bold text-brand-text truncate leading-tight mb-1" title={primaryTitle}>
                        {primaryTitle}
                      </h4>
                      <p className="text-xs text-brand-muted truncate mb-2" title={secondaryTitle}>
                        {secondaryTitle}
                      </p>

                      {/* Total Amount Badge if available */}
                      {totalAmount && (
                        <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg bg-amber-50 border border-brand-border text-xs font-bold text-brand-text">
                          <span className="text-[10px] text-brand-golden">AMOUNT:</span>
                          <span>{totalAmount}</span>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Summary Details Badges */}
                  <div className="bg-brand-bg/50 rounded-xl p-2.5 border border-brand-border/60 text-xs space-y-1 mb-4 flex-1">
                    {docDate && (
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="text-brand-muted flex items-center gap-1">
                          <Calendar className="w-3 h-3 text-brand-golden" />
                          <span>Date:</span>
                        </span>
                        <span className="font-semibold text-brand-text">{docDate}</span>
                      </div>
                    )}

                    {docIdNumber && (
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="text-brand-muted flex items-center gap-1">
                          <Hash className="w-3 h-3 text-brand-golden" />
                          <span>{isBill ? 'ID / Ref:' : 'A/C:'}</span>
                        </span>
                        <span className="font-mono font-medium text-brand-text truncate max-w-[140px]">
                          {docIdNumber}
                        </span>
                      </div>
                    )}

                    <div className="flex items-center justify-between text-[11px] pt-1 border-t border-brand-border/40">
                      <span className="text-brand-muted">Fields Extracted:</span>
                      <span className="font-bold text-brand-text">
                        {doc.fields_count || Object.keys(doc.summary || {}).length} details
                      </span>
                    </div>
                    {typeof doc.extraction_accuracy === 'number' && (
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="text-brand-muted">Extraction Accuracy:</span>
                        <span className="font-bold text-emerald-700">
                          {doc.extraction_accuracy.toFixed(1)}%
                        </span>
                      </div>
                    )}
                  </div>

                  {/* Open Details Action Button */}
                  <button
                    onClick={() => handleOpenDetails(doc.id)}
                    className="w-full py-2.5 px-4 rounded-xl bg-brand-yellow hover:bg-brand-golden text-brand-text font-semibold text-xs shadow-sm hover:shadow transition-all flex items-center justify-center gap-2 group-hover:scale-[1.01]"
                  >
                    <span>View Extracted Details</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Image Preview Modal */}
      {selectedPreviewImage && (
        <div
          onClick={() => setSelectedPreviewImage(null)}
          className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="relative bg-white rounded-2xl max-w-2xl w-full p-4 overflow-hidden border border-brand-border"
          >
            <div className="flex items-center justify-between mb-3 pb-2 border-b border-brand-border">
              <span className="text-xs font-semibold text-brand-text">Document Image Preview</span>
              <button
                onClick={() => setSelectedPreviewImage(null)}
                className="p-1 rounded-lg text-brand-muted hover:text-brand-text hover:bg-brand-bg"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="max-h-[75vh] flex items-center justify-center overflow-auto rounded-xl bg-brand-bg">
              <img
                src={selectedPreviewImage}
                alt="Document Preview"
                className="max-h-[70vh] w-auto object-contain mx-auto"
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
