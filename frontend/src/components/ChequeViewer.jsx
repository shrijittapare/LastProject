import React, { useState, useEffect } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  XCircle,
  ShieldCheck,
  Fingerprint,
  Layers,
  Calendar,
  Eye,
  EyeOff,
  Edit3,
  Send,
  Building,
  Check,
  RefreshCw,
  Info,
  Hash,
  User,
  CreditCard,
  FileCheck,
  ShieldAlert,
  Sparkles
} from 'lucide-react';
import { chequeAPI } from '../services/api';

const ChequeViewer = ({ cheque, ocrResult, fraudAnalysis, onUpdate }) => {
  const [showZones, setShowZones] = useState(true);
  const [selectedField, setSelectedField] = useState(null);
  const [hoveredField, setHoveredField] = useState(null);
  const [isEditing, setIsEditing] = useState(false);
  const [submittingReview, setSubmittingReview] = useState(false);
  const [reviewSuccess, setReviewSuccess] = useState(null);
  const [reviewError, setReviewError] = useState(null);

  // Review form state
  const [reviewDecision, setReviewDecision] = useState('approve');
  const [reviewReason, setReviewReason] = useState('');
  const [correctedFields, setCorrectedFields] = useState({
    payee: '',
    amount_figures: '',
    amount_words: '',
    cheque_date: '',
    account_number: '',
  });

  // STRICT CHEQUE ID GUARD: Ensure OCR result and fraud analysis match this specific cheque ID!
  // Prevents any stale overlay or forensic score from a previously inspected cheque from bleeding through.
  const isOcrMatching = Boolean(ocrResult && cheque && ocrResult.cheque_id === cheque.id);
  const isFraudMatching = Boolean(fraudAnalysis && cheque && fraudAnalysis.cheque_id === cheque.id);

  const effectiveOcrResult = isOcrMatching ? ocrResult : null;
  const effectiveFraudAnalysis = isFraudMatching ? fraudAnalysis : null;

  const extractedFields = effectiveOcrResult?.extracted_fields || {};
  const overlayMetadata = extractedFields?.overlay_metadata || {};
  const templateKey = extractedFields?.template_key || 'generic';
  const bankLabel = overlayMetadata?.bank_label || extractedFields?.bank_name || cheque?.bank_name || 'Standard CTS-2010 Cheque';
  const bankColor = overlayMetadata?.bank_color || '#4f46e5';
  const templateZones = overlayMetadata?.fields || {};

  // Sync form fields when cheque / ocrResult updates
  useEffect(() => {
    if (isOcrMatching) {
      setCorrectedFields({
        payee: cheque?.payee || extractedFields?.payee || '',
        amount_figures: cheque?.amount_figures || extractedFields?.amount_figures || extractedFields?.amount || '',
        amount_words: cheque?.amount_words || extractedFields?.amount_words || '',
        cheque_date: cheque?.cheque_date || extractedFields?.date || '',
        account_number: cheque?.account_number || extractedFields?.account_number || '',
      });
    } else {
      setCorrectedFields({
        payee: cheque?.payee || '',
        amount_figures: cheque?.amount_figures || '',
        amount_words: cheque?.amount_words || '',
        cheque_date: cheque?.cheque_date || '',
        account_number: cheque?.account_number || '',
      });
    }
    setReviewSuccess(null);
    setReviewError(null);
    setSelectedField(null);
    setHoveredField(null);
  }, [cheque?.id, isOcrMatching, ocrResult]);

  const getImageUrl = (path) => {
    if (!path) return '';
    if (cheque?.image_url) return cheque.image_url;
    const filename = path.split('\\').pop().split('/').pop();
    return `http://localhost:5000/uploads/${filename}`;
  };

  const getRiskColor = (riskLevel) => {
    switch (riskLevel) {
      case 'high':
        return 'bg-rose-500 text-white';
      case 'medium':
        return 'bg-amber-500 text-white';
      case 'low':
        return 'bg-emerald-500 text-white';
      default:
        return 'bg-slate-500 text-white';
    }
  };

  const formatBase64Image = (data) => {
    if (!data || typeof data !== 'string') return '';
    const trimmed = data.trim();
    if (!trimmed) return '';
    if (trimmed.startsWith('data:') || trimmed.startsWith('http://') || trimmed.startsWith('https://')) {
      return trimmed;
    }
    return `data:image/png;base64,${trimmed}`;
  };

  const suspiciousRegions = effectiveFraudAnalysis?.suspicious_regions
    ? (typeof effectiveFraudAnalysis.suspicious_regions === 'string'
        ? JSON.parse(effectiveFraudAnalysis.suspicious_regions)
        : effectiveFraudAnalysis.suspicious_regions)
    : [];

  const forensicDetails = effectiveFraudAnalysis?.forensic_details || {};
  const amountData = forensicDetails?.amount_validation || {};
  const micrData = forensicDetails?.micr_validation || {};
  const signatureData = forensicDetails?.signature_analysis || effectiveFraudAnalysis?.signature_data || {};
  const dateData = forensicDetails?.date_validation || extractedFields?.date_policy || {};

  const handleReviewSubmit = async (e) => {
    e.preventDefault();
    if (!cheque?.id) return;
    setSubmittingReview(true);
    setReviewError(null);
    setReviewSuccess(null);

    try {
      await chequeAPI.submitReviewDecision(cheque.id, {
        decision: reviewDecision,
        reason: reviewReason || `Manual auditor assessment: marked as ${reviewDecision}`,
        reviewer_id: 'ops_reviewer',
        corrected_fields: correctedFields
      });
      setReviewSuccess(`Decision (${reviewDecision.toUpperCase()}) recorded in audit log.`);
      setIsEditing(false);
      if (onUpdate) onUpdate();
    } catch (err) {
      setReviewError(err.response?.data?.detail || 'Failed to submit review decision');
    } finally {
      setSubmittingReview(false);
    }
  };

  const activeFocusField = hoveredField || selectedField;

  // Canonical field values (derived without duplication or stale leakage)
  const payeeValue = isOcrMatching ? (cheque?.payee || extractedFields?.payee || 'Not detected') : (cheque?.payee || 'Awaiting analysis...');
  const amountFiguresValue = isOcrMatching
    ? (cheque?.amount_figures || extractedFields?.amount_figures || extractedFields?.amount || amountData?.amount_figures_raw || 'Not detected')
    : (cheque?.amount_figures ? String(cheque.amount_figures) : 'Awaiting analysis...');
  const amountWordsValue = isOcrMatching
    ? (cheque?.amount_words || extractedFields?.amount_words || amountData?.amount_words_raw || 'Not detected')
    : (cheque?.amount_words || 'Awaiting analysis...');
  const dateValue = isOcrMatching
    ? (cheque?.cheque_date || dateData?.parsed_date || extractedFields?.date || 'Not detected')
    : (cheque?.cheque_date || 'Awaiting analysis...');
  const accountValue = isOcrMatching
    ? (cheque?.account_number || extractedFields?.account_number || 'Not detected')
    : (cheque?.account_number || 'Awaiting analysis...');
  const chequeNumValue = isOcrMatching
    ? (cheque?.cheque_number || micrData?.cheque_number || 'Not detected')
    : (cheque?.cheque_number || 'Awaiting analysis...');
  const micrCodeValue = isOcrMatching
    ? (cheque?.micr_code || micrData?.micr_code || 'Not detected')
    : (cheque?.micr_code || 'Awaiting analysis...');

  return (
    <div className="space-y-5">
      {/* Top Streamlined Workspace: Spatial Canvas + Unified Field Inspector */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
        {/* Canvas & Inspector Header */}
        <div className="px-5 py-3.5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3 bg-slate-50/70">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600 shadow-2xs">
              <Building className="w-4 h-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Spatial Template Inspector
                </h3>
                <span
                  className="px-2 py-0.5 rounded-full text-[10px] font-bold text-white tracking-wide shadow-2xs"
                  style={{ backgroundColor: bankColor }}
                >
                  {bankLabel}
                </span>
                <span className="text-[10px] font-mono text-slate-400 bg-white border border-slate-200 px-1.5 py-0.5 rounded">
                  {templateKey.toUpperCase()}
                </span>
              </div>
              <p className="text-[11px] text-slate-500 font-mono mt-0.5">
                CTS-2010 Calibrated Grid • Cheque #{cheque?.id}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {effectiveOcrResult?.confidence !== undefined && (
              <span className="hidden sm:inline-flex items-center gap-1 text-[11px] font-mono text-slate-600 bg-slate-100 border border-slate-200/80 px-2.5 py-1 rounded-lg">
                <Sparkles className="w-3 h-3 text-indigo-500" />
                <span>OCR Confidence: {(effectiveOcrResult.confidence * 100).toFixed(1)}%</span>
              </span>
            )}
            <button
              onClick={() => setShowZones(!showZones)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                showZones
                  ? 'bg-indigo-50 border-indigo-200 text-indigo-700'
                  : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
              }`}
              title="Toggle spatial anchor zone overlays"
            >
              {showZones ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
              <span>{showZones ? 'Hide Anchors' : 'Show Anchors'}</span>
            </button>
            <button
              onClick={() => setIsEditing(!isEditing)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                isEditing
                  ? 'bg-amber-50 border-amber-300 text-amber-800'
                  : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
              }`}
            >
              <Edit3 className="w-3.5 h-3.5" />
              <span>{isEditing ? 'Close Review' : 'Auditor Review'}</span>
            </button>
          </div>
        </div>

        {/* Auditor Review / Overwrite Drawer */}
        {isEditing && (
          <div className="p-5 bg-amber-50/40 border-b border-amber-200/70 transition-all">
            <div className="flex items-center justify-between pb-3 mb-4 border-b border-amber-200/60">
              <div className="flex items-center gap-2">
                <Edit3 className="w-4 h-4 text-amber-700" />
                <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider">
                  Auditor Verification & Override Panel
                </h4>
              </div>
              <span className="text-[11px] text-amber-700 font-mono">
                Manual review will log an immutable audit event
              </span>
            </div>

            {reviewSuccess && (
              <div className="mb-4 p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs rounded-xl flex items-center gap-2">
                <Check className="w-4 h-4 text-emerald-600" />
                <span>{reviewSuccess}</span>
              </div>
            )}

            {reviewError && (
              <div className="mb-4 p-3 bg-rose-50 border border-rose-200 text-rose-800 text-xs rounded-xl flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-rose-600" />
                <span>{reviewError}</span>
              </div>
            )}

            <form onSubmit={handleReviewSubmit} className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                <div>
                  <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1">
                    Payee Name
                  </label>
                  <input
                    type="text"
                    value={correctedFields.payee}
                    onChange={(e) => setCorrectedFields({ ...correctedFields, payee: e.target.value })}
                    placeholder="Payee name"
                    className="w-full text-xs px-3 py-2 border border-slate-200 rounded-lg focus:ring-1 focus:ring-amber-500 bg-white"
                  />
                </div>

                <div>
                  <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1">
                    Amount (₹ Figures)
                  </label>
                  <input
                    type="text"
                    value={correctedFields.amount_figures}
                    onChange={(e) => setCorrectedFields({ ...correctedFields, amount_figures: e.target.value })}
                    placeholder="e.g. 50000"
                    className="w-full text-xs px-3 py-2 border border-slate-200 rounded-lg focus:ring-1 focus:ring-amber-500 bg-white font-mono"
                  />
                </div>

                <div>
                  <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1">
                    Date (DD/MM/YYYY)
                  </label>
                  <input
                    type="text"
                    value={correctedFields.cheque_date}
                    onChange={(e) => setCorrectedFields({ ...correctedFields, cheque_date: e.target.value })}
                    placeholder="DD/MM/YYYY"
                    className="w-full text-xs px-3 py-2 border border-slate-200 rounded-lg focus:ring-1 focus:ring-amber-500 bg-white font-mono"
                  />
                </div>

                <div className="md:col-span-2">
                  <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1">
                    Amount in Words
                  </label>
                  <input
                    type="text"
                    value={correctedFields.amount_words}
                    onChange={(e) => setCorrectedFields({ ...correctedFields, amount_words: e.target.value })}
                    placeholder="Fifty Thousand Only"
                    className="w-full text-xs px-3 py-2 border border-slate-200 rounded-lg focus:ring-1 focus:ring-amber-500 bg-white"
                  />
                </div>

                <div>
                  <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1">
                    Account Number
                  </label>
                  <input
                    type="text"
                    value={correctedFields.account_number}
                    onChange={(e) => setCorrectedFields({ ...correctedFields, account_number: e.target.value })}
                    placeholder="Account Number"
                    className="w-full text-xs px-3 py-2 border border-slate-200 rounded-lg focus:ring-1 focus:ring-amber-500 bg-white font-mono"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2">
                <div>
                  <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1.5">
                    Auditor Decision Override
                  </label>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => setReviewDecision('approve')}
                      className={`flex-1 py-1.5 text-xs font-semibold rounded-lg border flex items-center justify-center gap-1.5 transition-all ${
                        reviewDecision === 'approve'
                          ? 'bg-emerald-600 text-white border-emerald-600 shadow-xs'
                          : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Approve
                    </button>
                    <button
                      type="button"
                      onClick={() => setReviewDecision('flag')}
                      className={`flex-1 py-1.5 text-xs font-semibold rounded-lg border flex items-center justify-center gap-1.5 transition-all ${
                        reviewDecision === 'flag'
                          ? 'bg-amber-500 text-white border-amber-500 shadow-xs'
                          : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      <AlertTriangle className="w-3.5 h-3.5" />
                      Flag
                    </button>
                    <button
                      type="button"
                      onClick={() => setReviewDecision('reject')}
                      className={`flex-1 py-1.5 text-xs font-semibold rounded-lg border flex items-center justify-center gap-1.5 transition-all ${
                        reviewDecision === 'reject'
                          ? 'bg-rose-600 text-white border-rose-600 shadow-xs'
                          : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      <XCircle className="w-3.5 h-3.5" />
                      Reject
                    </button>
                  </div>
                </div>

                <div>
                  <label className="block text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1.5">
                    Audit Remarks
                  </label>
                  <input
                    type="text"
                    value={reviewReason}
                    onChange={(e) => setReviewReason(e.target.value)}
                    placeholder="Justification note for clearing log"
                    className="w-full text-xs px-3 py-1.5 border border-slate-200 rounded-lg focus:ring-1 focus:ring-amber-500 bg-white"
                    required
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsEditing(false)}
                  className="px-4 py-2 text-xs font-medium text-slate-600 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingReview}
                  className="flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-slate-900 hover:bg-slate-800 rounded-lg shadow-xs disabled:opacity-50 transition-colors"
                >
                  {submittingReview ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                  <span>Save Decision</span>
                </button>
              </div>
            </form>
          </div>
        )}

        {/* Cheque Image Canvas */}
        <div className="p-4 bg-slate-900/95 flex flex-col items-center justify-center min-h-[340px] relative">
          {/* Quick Zone Filter Pills above Canvas */}
          {Object.keys(templateZones).length > 0 && (
            <div className="w-full max-w-4xl flex items-center justify-between gap-2 mb-3 px-1 overflow-x-auto text-xs scrollbar-none">
              <div className="flex items-center gap-1.5">
                <span className="text-[10px] uppercase font-bold text-slate-400 tracking-wider mr-1">
                  Anchors:
                </span>
                {Object.entries(templateZones).map(([key, data]) => {
                  const isActive = activeFocusField === key;
                  return (
                    <button
                      key={key}
                      onClick={() => setSelectedField(selectedField === key ? null : key)}
                      onMouseEnter={() => setHoveredField(key)}
                      onMouseLeave={() => setHoveredField(null)}
                      className={`px-2.5 py-1 rounded-md text-[11px] font-medium transition-all flex items-center gap-1.5 ${
                        isActive
                          ? 'bg-indigo-600 text-white shadow-md ring-2 ring-indigo-400/50'
                          : 'bg-slate-800/80 text-slate-300 hover:bg-slate-700 border border-slate-700/50'
                      }`}
                    >
                      <span
                        className="w-1.5 h-1.5 rounded-full"
                        style={{ backgroundColor: data.color || '#818cf8' }}
                      />
                      <span>{data.label || key}</span>
                    </button>
                  );
                })}
              </div>
              {activeFocusField && (
                <button
                  onClick={() => { setSelectedField(null); setHoveredField(null); }}
                  className="text-[10px] text-slate-400 hover:text-slate-200 underline whitespace-nowrap"
                >
                  Clear Selection
                </button>
              )}
            </div>
          )}

          {cheque ? (
            <div className="relative border border-slate-800 rounded-xl overflow-hidden shadow-2xl max-w-full flex justify-center bg-black">
              <img
                src={getImageUrl(cheque.file_path)}
                alt="Cheque Inspection"
                className="w-full max-h-[460px] object-contain block"
              />

              {/* Interactive SVG Template Overlay Layer */}
              {showZones && Object.keys(templateZones).length > 0 && (
                <svg
                  className="absolute inset-0 w-full h-full pointer-events-auto"
                  viewBox="0 0 100 100"
                  preserveAspectRatio="none"
                >
                  {Object.entries(templateZones).map(([fieldName, fieldData]) => {
                    const zone = fieldData.zone || {};
                    const y1 = (zone.y1 ?? 0) * 100;
                    const y2 = (zone.y2 ?? 0) * 100;
                    const x1 = (zone.x1 ?? 0) * 100;
                    const x2 = (zone.x2 ?? 0) * 100;
                    const width = Math.max(x2 - x1, 2);
                    const height = Math.max(y2 - y1, 2);

                    const isTargeted = activeFocusField === fieldName;
                    const strokeColor = fieldData.color || '#4f46e5';

                    return (
                      <g
                        key={fieldName}
                        onClick={() => setSelectedField(selectedField === fieldName ? null : fieldName)}
                        onMouseEnter={() => setHoveredField(fieldName)}
                        onMouseLeave={() => setHoveredField(null)}
                        className="cursor-pointer"
                      >
                        <rect
                          x={`${x1}%`}
                          y={`${y1}%`}
                          width={`${width}%`}
                          height={`${height}%`}
                          fill={strokeColor}
                          fillOpacity={isTargeted ? 0.38 : 0.12}
                          stroke={strokeColor}
                          strokeWidth={isTargeted ? 1.2 : 0.5}
                          strokeDasharray={fieldName === 'signature' ? '2 1' : 'none'}
                          rx="0.5"
                          className="transition-all duration-150"
                        />

                        {/* Zone Tag Label */}
                        <g transform={`translate(${x1 + 0.5}, ${Math.max(y1 + 3, 3)})`}>
                          <rect
                            x="0"
                            y="-2.5"
                            width={fieldName.length * 1.5 + 4}
                            height="3.2"
                            fill={strokeColor}
                            fillOpacity={isTargeted ? 1.0 : 0.9}
                            rx="0.5"
                          />
                          <text
                            x="1.2"
                            y="-0.3"
                            fill="#ffffff"
                            fontSize="2.1"
                            fontWeight="bold"
                            fontFamily="sans-serif"
                          >
                            {fieldData.label || fieldName}
                          </text>
                        </g>
                      </g>
                    );
                  })}
                </svg>
              )}

              {/* Hover Floating Details Pill */}
              {activeFocusField && templateZones[activeFocusField] && (
                <div className="absolute bottom-3 left-3 bg-slate-950/95 text-white px-3.5 py-2 rounded-xl text-xs backdrop-blur-md border border-slate-700 shadow-2xl pointer-events-none flex items-center gap-2.5">
                  <div
                    className="w-2 h-2 rounded-full"
                    style={{ backgroundColor: templateZones[activeFocusField].color || '#818cf8' }}
                  />
                  <span className="font-bold text-indigo-300">
                    {templateZones[activeFocusField].label || activeFocusField}:
                  </span>
                  <span className="text-slate-100 font-mono text-[11px]">
                    {activeFocusField === 'payee'
                      ? payeeValue
                      : activeFocusField === 'amount_figures'
                      ? `₹${amountFiguresValue}`
                      : activeFocusField === 'amount_words'
                      ? amountWordsValue
                      : activeFocusField === 'date'
                      ? dateValue
                      : activeFocusField === 'account_number'
                      ? accountValue
                      : activeFocusField === 'micr'
                      ? `Cheque #${chequeNumValue} | MICR: ${micrCodeValue}`
                      : activeFocusField === 'signature'
                      ? (signatureData.decision ? `Status: ${signatureData.decision.toUpperCase()}` : 'Biometric ROI')
                      : (extractedFields[activeFocusField] || 'Unextracted / Empty')}
                  </span>
                </div>
              )}

              {/* Suspicious Alerts Badges */}
              {suspiciousRegions.length > 0 && (
                <div className="absolute top-3 right-3 space-y-1.5 max-w-xs pointer-events-none">
                  {suspiciousRegions.slice(0, 3).map((region, index) => (
                    <div
                      key={index}
                      className="px-2.5 py-1 rounded-lg text-[11px] font-semibold text-white shadow-lg flex items-center gap-1.5 bg-rose-600/90 backdrop-blur-xs"
                    >
                      <AlertTriangle className="w-3.5 h-3.5" />
                      <span>{region.type.replace(/_/g, ' ').toUpperCase()}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="text-center py-12 text-slate-400 text-xs">
              No cheque image available
            </div>
          )}
        </div>
      </div>

      {/* Streamlined Spatial Field Inspector: Unified Canonical Fields & Cross-Validation */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
          <div className="flex items-center gap-2">
            <Layers className="w-4 h-4 text-brand-600" />
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
              Spatial Field Inspector & Validation
            </h3>
          </div>
          <span className="text-[11px] text-slate-400 font-mono">
            Interactive Field Anchors (Hover to inspect zone)
          </span>
        </div>

        <div className="p-5">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {/* Field 1: Payee */}
            <div
              onMouseEnter={() => setHoveredField('payee')}
              onMouseLeave={() => setHoveredField(null)}
              onClick={() => setSelectedField(selectedField === 'payee' ? null : 'payee')}
              className={`p-4 rounded-xl border transition-all cursor-pointer ${
                activeFocusField === 'payee'
                  ? 'border-indigo-500 bg-indigo-50/30 ring-2 ring-indigo-200 shadow-sm'
                  : 'border-slate-200/80 bg-slate-50/50 hover:bg-slate-50'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-1.5 text-slate-700">
                  <User className="w-3.5 h-3.5 text-indigo-600" />
                  <span className="text-[11px] font-bold uppercase tracking-wider">Payee Name</span>
                </div>
                <span className="text-[10px] font-semibold text-indigo-700 bg-indigo-50 border border-indigo-200/60 px-2 py-0.5 rounded">
                  Spatial Anchor
                </span>
              </div>
              <p className="text-sm font-bold text-slate-800 truncate" title={payeeValue}>
                {payeeValue}
              </p>
              <p className="text-[11px] text-slate-400 mt-1 font-mono">
                Zone: Top-Center Line
              </p>
            </div>

            {/* Field 2: Unified Amount (CAR / LAR with Cross-Validation) */}
            <div
              onMouseEnter={() => setHoveredField('amount_figures')}
              onMouseLeave={() => setHoveredField(null)}
              onClick={() => setSelectedField(selectedField === 'amount_figures' ? null : 'amount_figures')}
              className={`p-4 rounded-xl border transition-all cursor-pointer ${
                activeFocusField === 'amount_figures' || activeFocusField === 'amount_words'
                  ? 'border-emerald-500 bg-emerald-50/30 ring-2 ring-emerald-200 shadow-sm'
                  : 'border-slate-200/80 bg-slate-50/50 hover:bg-slate-50'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-1.5 text-slate-700">
                  <FileCheck className="w-3.5 h-3.5 text-emerald-600" />
                  <span className="text-[11px] font-bold uppercase tracking-wider">CAR / LAR Amount</span>
                </div>
                <span
                  className={`text-[10px] font-semibold px-2 py-0.5 rounded ${
                    amountData.is_matched
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60'
                      : 'bg-rose-50 text-rose-700 border border-rose-200/60'
                  }`}
                >
                  {amountData.is_matched ? '✓ Matching' : '⚠ Discrepancy'}
                </span>
              </div>
              <div className="space-y-1">
                <div className="flex items-baseline gap-2">
                  <span className="text-sm font-extrabold text-slate-900 font-mono">
                    {amountFiguresValue !== 'Not detected' ? `₹${amountFiguresValue}` : 'Not detected'}
                  </span>
                  <span className="text-[10px] text-slate-400 uppercase font-bold">(Courtesy)</span>
                </div>
                <p className="text-xs text-slate-600 line-clamp-1 italic" title={amountWordsValue}>
                  "{amountWordsValue}"
                </p>
              </div>
            </div>

            {/* Field 3: Date & CTS-2010 Policy */}
            <div
              onMouseEnter={() => setHoveredField('date')}
              onMouseLeave={() => setHoveredField(null)}
              onClick={() => setSelectedField(selectedField === 'date' ? null : 'date')}
              className={`p-4 rounded-xl border transition-all cursor-pointer ${
                activeFocusField === 'date'
                  ? 'border-teal-500 bg-teal-50/30 ring-2 ring-teal-200 shadow-sm'
                  : 'border-slate-200/80 bg-slate-50/50 hover:bg-slate-50'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-1.5 text-slate-700">
                  <Calendar className="w-3.5 h-3.5 text-teal-600" />
                  <span className="text-[11px] font-bold uppercase tracking-wider">Date & Validity</span>
                </div>
                <span
                  className={`text-[10px] font-semibold px-2 py-0.5 rounded ${
                    dateData.is_stale
                      ? 'bg-rose-50 text-rose-700 border border-rose-200/60'
                      : dateData.is_future_dated
                      ? 'bg-amber-50 text-amber-700 border border-amber-200/60'
                      : dateValue !== 'Not detected'
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60'
                      : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  {dateData.is_stale ? 'Stale (>6m)' : dateData.is_future_dated ? 'Post-Dated' : dateValue !== 'Not detected' ? '✓ Valid Window' : 'Missing'}
                </span>
              </div>
              <p className="text-sm font-bold text-slate-800 font-mono">
                {dateValue}
              </p>
              <p className="text-[11px] text-slate-400 mt-1">
                {dateData.days_from_today !== null && dateData.days_from_today !== undefined
                  ? `${dateData.days_from_today} days elapsed`
                  : 'Interval policy verified'}
              </p>
            </div>

            {/* Field 4: Account Number */}
            <div
              onMouseEnter={() => setHoveredField('account_number')}
              onMouseLeave={() => setHoveredField(null)}
              onClick={() => setSelectedField(selectedField === 'account_number' ? null : 'account_number')}
              className={`p-4 rounded-xl border transition-all cursor-pointer ${
                activeFocusField === 'account_number'
                  ? 'border-indigo-500 bg-indigo-50/30 ring-2 ring-indigo-200 shadow-sm'
                  : 'border-slate-200/80 bg-slate-50/50 hover:bg-slate-50'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-1.5 text-slate-700">
                  <CreditCard className="w-3.5 h-3.5 text-indigo-600" />
                  <span className="text-[11px] font-bold uppercase tracking-wider">Account Number</span>
                </div>
                <span className="text-[10px] font-semibold text-slate-600 bg-slate-100 px-2 py-0.5 rounded">
                  CBS Linked
                </span>
              </div>
              <p className="text-sm font-bold text-slate-800 font-mono tracking-wider">
                {accountValue}
              </p>
              <p className="text-[11px] text-slate-400 mt-1">
                Bank template account spatial band
              </p>
            </div>

            {/* Field 5: MICR & CTS-2010 Band */}
            <div
              onMouseEnter={() => setHoveredField('micr')}
              onMouseLeave={() => setHoveredField(null)}
              onClick={() => setSelectedField(selectedField === 'micr' ? null : 'micr')}
              className={`p-4 rounded-xl border transition-all cursor-pointer ${
                activeFocusField === 'micr'
                  ? 'border-amber-500 bg-amber-50/30 ring-2 ring-amber-200 shadow-sm'
                  : 'border-slate-200/80 bg-slate-50/50 hover:bg-slate-50'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-1.5 text-slate-700">
                  <Hash className="w-3.5 h-3.5 text-amber-600" />
                  <span className="text-[11px] font-bold uppercase tracking-wider">MICR Clearing Band</span>
                </div>
                <span
                  className={`text-[10px] font-semibold px-2 py-0.5 rounded ${
                    micrData.is_valid !== false
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60'
                      : 'bg-amber-50 text-amber-700 border border-amber-200/60'
                  }`}
                >
                  {micrData.is_valid !== false ? '✓ Compliant' : '⚠ Non-standard'}
                </span>
              </div>
              <div className="space-y-0.5">
                <p className="text-xs font-mono font-bold text-slate-800">
                  Cheque No: <span className="text-slate-900">{chequeNumValue}</span>
                </p>
                <p className="text-[11px] font-mono text-slate-500 truncate" title={micrCodeValue}>
                  MICR: {micrCodeValue}
                </p>
              </div>
            </div>

            {/* Field 6: Signature Spatial Anchor Summary */}
            <div
              onMouseEnter={() => setHoveredField('signature')}
              onMouseLeave={() => setHoveredField(null)}
              onClick={() => setSelectedField(selectedField === 'signature' ? null : 'signature')}
              className={`p-4 rounded-xl border transition-all cursor-pointer ${
                activeFocusField === 'signature'
                  ? 'border-purple-500 bg-purple-50/30 ring-2 ring-purple-200 shadow-sm'
                  : 'border-slate-200/80 bg-slate-50/50 hover:bg-slate-50'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-1.5 text-slate-700">
                  <Fingerprint className="w-3.5 h-3.5 text-purple-600" />
                  <span className="text-[11px] font-bold uppercase tracking-wider">Signature Anchor</span>
                </div>
                <span
                  className={`text-[10px] font-semibold px-2 py-0.5 rounded ${
                    signatureData.decision === 'match'
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60'
                      : signatureData.decision === 'suspicious'
                      ? 'bg-amber-50 text-amber-700 border border-amber-200/60'
                      : signatureData.decision === 'missing_signature'
                      ? 'bg-rose-50 text-rose-700 border border-rose-200/60'
                      : 'bg-purple-50 text-purple-700 border border-purple-200/60'
                  }`}
                >
                  {signatureData.similarity_score !== undefined
                    ? `${(signatureData.similarity_score * 100).toFixed(0)}% Match`
                    : 'Present'}
                </span>
              </div>
              <p className="text-xs font-semibold text-slate-700 capitalize">
                {signatureData.decision === 'match'
                  ? 'Specimen Match Verified'
                  : signatureData.decision === 'suspicious'
                  ? 'Discrepancy Flagged'
                  : signatureData.decision === 'missing_signature'
                  ? 'Signature Missing'
                  : 'Specimen Analyzed'}
              </p>
              <p className="text-[11px] text-purple-700 font-medium mt-1 flex items-center gap-1">
                <span>View Biometric Crops below ↓</span>
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Forensic Pipeline Pending State */}
      {!effectiveFraudAnalysis && (
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs p-6 text-center">
          <div className="w-12 h-12 rounded-2xl bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600 mx-auto mb-3 shadow-xs">
            <Sparkles className="w-6 h-6" />
          </div>
          <h3 className="text-sm font-bold text-slate-800">Forensic Pipeline Ready</h3>
          <p className="text-xs text-slate-500 max-w-md mx-auto mt-1 leading-relaxed">
            This cheque is registered in the queue. Click <span className="font-semibold text-slate-800">"Run Forensic Pipeline"</span> in the top bar to initiate Dual-Pass OCR, MICR parsing, signature verification, and fraud analysis.
          </p>
        </div>
      )}

      {/* Streamlined Forensic Risk & Integrity Center */}
      {effectiveFraudAnalysis && (
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
            <div className="flex items-center gap-2.5">
              <ShieldCheck className="w-4 h-4 text-brand-600" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                Forensic Risk & Integrity Assessment
              </h3>
            </div>
            <span
              className={`px-3 py-1 rounded-full text-[11px] font-bold uppercase tracking-wider shadow-2xs ${getRiskColor(
                effectiveFraudAnalysis.risk_level
              )}`}
            >
              {effectiveFraudAnalysis.risk_level} Risk Tier
            </span>
          </div>

          <div className="p-5">
            {/* Top Score & Decision Bar */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-5 pb-5 border-b border-slate-100">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">
                  Unified Forensic Risk Score
                </p>
                <div className="flex items-baseline gap-2">
                  <span className="text-3xl font-extrabold text-slate-900 tracking-tight font-mono">
                    {effectiveFraudAnalysis.fraud_score.toFixed(1)}
                  </span>
                  <span className="text-xs font-mono text-slate-400">/ 100</span>
                </div>
              </div>

              {/* Integrity Metric Chips */}
              <div className="flex flex-wrap items-center gap-3">
                <div className="bg-slate-50 border border-slate-200/80 px-3.5 py-2 rounded-xl">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    ELA Tampering Index
                  </p>
                  <p className="text-xs font-mono font-bold text-slate-800">
                    {forensicDetails.ela_tampering_score ?? 0} / 100
                  </p>
                </div>
                <div className="bg-slate-50 border border-slate-200/80 px-3.5 py-2 rounded-xl">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    Hash Deduplication
                  </p>
                  <p className="text-xs font-mono font-bold text-slate-800">
                    {forensicDetails.is_duplicate ? '🚨 Duplicate Scan' : '✓ Unique Hash'}
                  </p>
                </div>
                <div className="bg-slate-50 border border-slate-200/80 px-3.5 py-2 rounded-xl">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    Automated Decision
                  </p>
                  <p className="text-xs font-bold capitalize text-slate-800">
                    {effectiveFraudAnalysis.decision}
                  </p>
                </div>
              </div>
            </div>

            {/* Score Bar */}
            <div className="mb-5">
              <div className="flex justify-between text-[10px] font-mono text-slate-400 mb-1">
                <span>0 (Authentic)</span>
                <span>30 (Review)</span>
                <span>60 (Suspicious)</span>
                <span>100 (Severe Fraud)</span>
              </div>
              <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className={`h-full ${getRiskColor(effectiveFraudAnalysis.risk_level)} transition-all duration-300`}
                  style={{ width: `${Math.min(100, Math.max(5, effectiveFraudAnalysis.fraud_score))}%` }}
                />
              </div>
            </div>

            {/* Suspicious Tampering Triggers (if any) */}
            {suspiciousRegions.length > 0 && (
              <div className="mt-4 pt-4 border-t border-slate-100">
                <h4 className="text-[11px] font-bold text-slate-700 uppercase tracking-wider mb-2.5 flex items-center gap-1.5">
                  <ShieldAlert className="w-3.5 h-3.5 text-amber-600" />
                  <span>Forensic Tampering Triggers ({suspiciousRegions.length})</span>
                </h4>
                <div className="space-y-2">
                  {suspiciousRegions.map((region, index) => (
                    <div
                      key={index}
                      className="p-3 rounded-xl border border-slate-200/80 bg-slate-50/50 flex items-start gap-2.5 text-xs"
                    >
                      <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
                      <div>
                        <p className="font-bold text-slate-800 uppercase tracking-wide text-[11px]">
                          {region.type.replace(/_/g, ' ')}
                        </p>
                        <p className="text-slate-600 mt-0.5 leading-relaxed">{region.description}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Biometric Signature Specimen Analysis Panel */}
      {effectiveFraudAnalysis && (
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3 bg-slate-50/50">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-xl bg-purple-50 border border-purple-100 flex items-center justify-center text-purple-600">
                <Fingerprint className="w-4 h-4" />
              </div>
              <div>
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Biometric Signature Verification & Specimen Analysis
                </h3>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Topological, morphological & guideline-suppressed stroke matching
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              {signatureData.decision && (
                <span
                  className={`px-3 py-1 rounded-full text-[11px] font-bold uppercase tracking-wider flex items-center gap-1.5 shadow-2xs ${
                    signatureData.decision === 'match'
                      ? 'bg-emerald-50 text-emerald-800 border border-emerald-300'
                      : signatureData.decision === 'suspicious'
                      ? 'bg-amber-50 text-amber-800 border border-amber-300'
                      : 'bg-rose-50 text-rose-800 border border-rose-300'
                  }`}
                >
                  {signatureData.decision === 'match' ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                  ) : signatureData.decision === 'suspicious' ? (
                    <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                  ) : (
                    <XCircle className="w-3.5 h-3.5 text-rose-600" />
                  )}
                  {signatureData.decision === 'match'
                    ? 'Authentic Specimen Match'
                    : signatureData.decision === 'suspicious'
                    ? 'Discrepancy (Flagged)'
                    : signatureData.decision === 'missing_signature'
                    ? 'Signature Missing'
                    : 'Forgery Detected'}
                </span>
              )}
            </div>
          </div>

          <div className="p-5 space-y-5">
            {/* Visual Side-by-Side Specimen Crops & Heatmap */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {/* Crop 1: Submitted Cheque ROI */}
              <div className="border border-slate-200 rounded-xl overflow-hidden bg-slate-50 flex flex-col shadow-2xs">
                <div className="px-3 py-2 bg-slate-100/90 border-b border-slate-200 flex items-center justify-between">
                  <span className="text-[11px] font-bold text-slate-700 uppercase tracking-wide">
                    Cheque Signature (ROI)
                  </span>
                  <span className="text-[10px] text-slate-500 font-medium bg-white px-1.5 py-0.5 rounded border border-slate-200">
                    Auto-Cropped
                  </span>
                </div>
                <div className="p-3 flex items-center justify-center min-h-[140px] bg-white">
                  {signatureData.extracted_sig_crop_b64 ? (
                    <img
                      src={formatBase64Image(signatureData.extracted_sig_crop_b64)}
                      alt="Cheque Signature Crop"
                      className="max-h-28 max-w-full object-contain rounded border border-slate-100 shadow-2xs"
                    />
                  ) : (
                    <div className="text-center text-slate-400 text-xs py-4">
                      <Fingerprint className="w-8 h-8 mx-auto mb-1 text-slate-300" />
                      <span>Cheque ROI not extracted</span>
                    </div>
                  )}
                </div>
                <div className="px-3 py-1.5 bg-slate-50 border-t border-slate-100 text-[10px] text-slate-500">
                  Zone extracted from bank template & guideline-suppressed
                </div>
              </div>

              {/* Crop 2: Reference Specimen */}
              <div className="border border-slate-200 rounded-xl overflow-hidden bg-slate-50 flex flex-col shadow-2xs">
                <div className="px-3 py-2 bg-slate-100/90 border-b border-slate-200 flex items-center justify-between">
                  <span className="text-[11px] font-bold text-slate-700 uppercase tracking-wide">
                    Bank Record Specimen
                  </span>
                  <span className="text-[10px] text-purple-700 bg-purple-50 px-1.5 py-0.5 rounded font-medium border border-purple-200">
                    CBS Master
                  </span>
                </div>
                <div className="p-3 flex items-center justify-center min-h-[140px] bg-white">
                  {signatureData.reference_sig_crop_b64 ? (
                    <img
                      src={formatBase64Image(signatureData.reference_sig_crop_b64)}
                      alt="Reference Specimen Signature"
                      className="max-h-28 max-w-full object-contain rounded border border-slate-100 shadow-2xs"
                    />
                  ) : (
                    <div className="text-center text-slate-400 text-xs py-4">
                      <Info className="w-8 h-8 mx-auto mb-1 text-slate-300" />
                      <span>No customer specimen on file</span>
                    </div>
                  )}
                </div>
                <div className="px-3 py-1.5 bg-slate-50 border-t border-slate-100 text-[10px] text-slate-500">
                  Account holder authorized signature specimen
                </div>
              </div>

              {/* Crop 3: Difference Heatmap */}
              <div className="border border-slate-200 rounded-xl overflow-hidden bg-slate-50 flex flex-col shadow-2xs">
                <div className="px-3 py-2 bg-slate-100/90 border-b border-slate-200 flex items-center justify-between">
                  <span className="text-[11px] font-bold text-slate-700 uppercase tracking-wide">
                    Stroke Difference Heatmap
                  </span>
                  <span className="text-[10px] text-rose-700 bg-rose-50 px-1.5 py-0.5 rounded font-medium border border-rose-200">
                    Discrepancy Delta
                  </span>
                </div>
                <div className="p-3 flex items-center justify-center min-h-[140px] bg-white">
                  {signatureData.diff_heatmap_b64 ? (
                    <img
                      src={formatBase64Image(signatureData.diff_heatmap_b64)}
                      alt="Signature Stroke Difference Heatmap"
                      className="max-h-28 max-w-full object-contain rounded border border-slate-100 shadow-2xs"
                    />
                  ) : (
                    <div className="text-center text-slate-400 text-xs py-4">
                      <Layers className="w-8 h-8 mx-auto mb-1 text-slate-300" />
                      <span>Heatmap requires reference specimen</span>
                    </div>
                  )}
                </div>
                <div className="px-3 py-1.5 bg-slate-50 border-t border-slate-100 text-[10px] text-slate-500">
                  <span className="text-rose-600 font-semibold">Red/Amber</span> highlights stroke path & pressure deviations
                </div>
              </div>
            </div>

            {/* Overall Biometric Match Summary */}
            <div className="bg-slate-50/80 rounded-xl p-4 border border-slate-200/70 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-purple-100 border border-purple-200 flex items-center justify-center text-purple-700">
                  <ShieldCheck className="w-4 h-4" />
                </div>
                <div>
                  <span className="text-xs font-semibold text-slate-700">
                    Overall Biometric Match:
                  </span>
                  <span className="font-bold text-slate-900 text-sm font-mono ml-1.5">
                    {signatureData.similarity_score !== undefined
                      ? `${(signatureData.similarity_score * 100).toFixed(1)}%`
                      : 'N/A'}
                  </span>
                </div>
              </div>

              {signatureData.message && (
                <div className="text-xs flex items-center gap-1.5 text-slate-600 bg-white px-3 py-1.5 rounded-lg border border-slate-200/80 shadow-2xs">
                  <Info className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
                  <span>{signatureData.message}</span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ChequeViewer;
