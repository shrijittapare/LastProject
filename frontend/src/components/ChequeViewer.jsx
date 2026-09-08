import React, { useState, useEffect } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  XCircle,
  ShieldCheck,
  Fingerprint,
  FileCode,
  Layers,
  Copy,
  Calendar,
  Eye,
  EyeOff,
  Edit3,
  Send,
  Building,
  Check,
  RefreshCw,
  Info,
  Maximize2
} from 'lucide-react';
import { chequeAPI } from '../services/api';

const ChequeViewer = ({ cheque, ocrResult, fraudAnalysis, onUpdate }) => {
  const [showZones, setShowZones] = useState(true);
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

  const extractedFields = ocrResult?.extracted_fields || {};
  const overlayMetadata = extractedFields?.overlay_metadata || {};
  const templateKey = extractedFields?.template_key || 'generic';
  const bankLabel = overlayMetadata?.bank_label || extractedFields?.bank_name || 'Standard Indian Cheque';
  const bankColor = overlayMetadata?.bank_color || '#4f46e5';
  const templateZones = overlayMetadata?.fields || {};

  // Sync form fields when cheque / ocrResult updates
  useEffect(() => {
    setCorrectedFields({
      payee: cheque?.payee || extractedFields?.payee || '',
      amount_figures: cheque?.amount_figures || extractedFields?.amount_figures || extractedFields?.amount || '',
      amount_words: cheque?.amount_words || extractedFields?.amount_words || '',
      cheque_date: cheque?.cheque_date || extractedFields?.date || '',
      account_number: cheque?.account_number || extractedFields?.account_number || '',
    });
    setReviewSuccess(null);
    setReviewError(null);
  }, [cheque, ocrResult]);

  const getImageUrl = (path) => {
    if (!path) return '';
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

  const suspiciousRegions = fraudAnalysis?.suspicious_regions
    ? (typeof fraudAnalysis.suspicious_regions === 'string'
        ? JSON.parse(fraudAnalysis.suspicious_regions)
        : fraudAnalysis.suspicious_regions)
    : [];

  const forensicDetails = fraudAnalysis?.forensic_details || {};
  const amountData = forensicDetails?.amount_validation || {};
  const micrData = forensicDetails?.micr_validation || {};
  const signatureData = forensicDetails?.signature_analysis || fraudAnalysis?.signature_data || {};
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

  return (
    <div className="space-y-5">
      {/* Cheque Image & Interactive SVG Spatial Anchoring Overlay */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3 bg-slate-50/50">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600">
              <Building className="w-4 h-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Spatial Template Inspection
                </h3>
                <span
                  className="px-2 py-0.5 rounded-full text-[10px] font-semibold text-white tracking-wide"
                  style={{ backgroundColor: bankColor }}
                >
                  {bankLabel}
                </span>
              </div>
              <p className="text-[11px] text-slate-400 font-mono mt-0.5">
                CTS-2010 Anchored Grid • Cheque #{cheque?.id}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowZones(!showZones)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                showZones
                  ? 'bg-indigo-50 border-indigo-200 text-indigo-700'
                  : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
              }`}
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

        <div className="p-4 bg-slate-900/95 flex justify-center items-center min-h-[320px]">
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

                    const isHovered = hoveredField === fieldName;
                    const strokeColor = fieldData.color || '#4f46e5';

                    return (
                      <g
                        key={fieldName}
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
                          fillOpacity={isHovered ? 0.32 : 0.12}
                          stroke={strokeColor}
                          strokeWidth={isHovered ? 1.0 : 0.5}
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
                            fillOpacity="0.95"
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
              {hoveredField && templateZones[hoveredField] && (
                <div className="absolute bottom-3 left-3 bg-slate-950/90 text-white px-3 py-1.5 rounded-lg text-xs backdrop-blur-md border border-slate-700 shadow-xl pointer-events-none flex items-center gap-2">
                  <span className="font-semibold text-indigo-300">
                    {templateZones[hoveredField].label || hoveredField}:
                  </span>
                  <span className="text-slate-200 font-mono text-[11px]">
                    {extractedFields[hoveredField] ||
                      extractedFields?.field_details?.[hoveredField]?.value ||
                      'Unextracted / Empty'}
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

      {/* Auditor Review / Edit Panel */}
      {isEditing && (
        <div className="bg-amber-50/40 border border-amber-200/80 rounded-2xl p-5 shadow-xs">
          <div className="flex items-center justify-between pb-3 mb-4 border-b border-amber-200/60">
            <div className="flex items-center gap-2">
              <Edit3 className="w-4 h-4 text-amber-700" />
              <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider">
                Auditor Manual Verification & Overwrite
              </h4>
            </div>
            <span className="text-[11px] text-amber-700 font-mono">
              Audit log event will be dispatched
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

      {/* Fraud Analysis Overview */}
      {fraudAnalysis && (
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <ShieldCheck className="w-4 h-4 text-brand-600" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                Unified Forensic Score & Validation
              </h3>
            </div>
            <span
              className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider ${getRiskColor(
                fraudAnalysis.risk_level
              )}`}
            >
              {fraudAnalysis.risk_level} Risk
            </span>
          </div>

          <div className="p-5">
            {/* Top Score & Recommendation */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-5 pb-5 border-b border-slate-100">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-1">
                  Unified Risk Score
                </p>
                <div className="flex items-baseline gap-2">
                  <span className="text-3xl font-extrabold text-slate-900 tracking-tight">
                    {fraudAnalysis.fraud_score.toFixed(1)}
                  </span>
                  <span className="text-xs font-mono text-slate-400">/ 100</span>
                </div>
              </div>

              <div className="flex items-center gap-3 bg-slate-50 border border-slate-200/60 px-4 py-2.5 rounded-xl self-start sm:self-auto">
                <div className="text-left sm:text-right">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    Recommendation
                  </p>
                  <p className="text-xs font-bold capitalize text-slate-800">
                    {fraudAnalysis.decision}
                  </p>
                </div>
              </div>
            </div>

            {/* Score Bar */}
            <div className="mb-6">
              <div className="flex justify-between text-[10px] font-mono text-slate-400 mb-1">
                <span>0 (Authentic)</span>
                <span>30 (Review)</span>
                <span>60 (Suspicious)</span>
                <span>100 (Severe Fraud)</span>
              </div>
              <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className={`h-full ${getRiskColor(fraudAnalysis.risk_level)} transition-all duration-300`}
                  style={{ width: `${Math.min(100, Math.max(5, fraudAnalysis.fraud_score))}%` }}
                />
              </div>
            </div>

            {/* Forensics Cards Grid (5 Modular Engines) */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 mb-6">
              {/* Card 1: CAR/LAR */}
              <div className="p-3 rounded-xl border border-slate-200/70 bg-slate-50/50 flex flex-col justify-between">
                <div>
                  <div className="flex items-center gap-1.5 mb-1.5 text-slate-700">
                    <FileCode className="w-3.5 h-3.5 text-brand-600" />
                    <span className="text-[11px] font-bold uppercase tracking-wider">CAR/LAR Cross</span>
                  </div>
                  <p className="text-[11px] text-slate-500 mb-1 truncate" title={amountData.amount_words_raw || ''}>
                    Words: <span className="font-semibold text-slate-800">{amountData.amount_words_raw || 'N/A'}</span>
                  </p>
                  <p className="text-[11px] text-slate-500 mb-2 font-mono">
                    Figures: <span className="font-semibold text-slate-800">{amountData.amount_figures_raw ? `₹${amountData.amount_figures_raw}` : 'N/A'}</span>
                  </p>
                </div>
                <span
                  className={`inline-block px-2 py-0.5 rounded text-[10px] font-medium text-center ${
                    amountData.is_matched ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60' : 'bg-rose-50 text-rose-700 border border-rose-200/60'
                  }`}
                >
                  {amountData.is_matched ? '✓ Matching' : '⚠ Discrepancy'}
                </span>
              </div>

              {/* Card 2: Date Policy */}
              <div className="p-3 rounded-xl border border-slate-200/70 bg-slate-50/50 flex flex-col justify-between">
                <div>
                  <div className="flex items-center gap-1.5 mb-1.5 text-slate-700">
                    <Calendar className="w-3.5 h-3.5 text-teal-600" />
                    <span className="text-[11px] font-bold uppercase tracking-wider">Date Policy</span>
                  </div>
                  <p className="text-[11px] text-slate-500 mb-1 font-mono">
                    {dateData.parsed_date || cheque?.cheque_date || 'Date unread'}
                  </p>
                  <p className="text-[11px] text-slate-500 mb-2">
                    {dateData.days_from_today !== null && dateData.days_from_today !== undefined
                      ? `${dateData.days_from_today} days elapsed`
                      : 'Interval unknown'}
                  </p>
                </div>
                <span
                  className={`inline-block px-2 py-0.5 rounded text-[10px] font-medium text-center ${
                    dateData.is_stale
                      ? 'bg-rose-50 text-rose-700 border border-rose-200/60'
                      : dateData.is_future_dated
                      ? 'bg-amber-50 text-amber-700 border border-amber-200/60'
                      : dateData.parsed_date
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60'
                      : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  {dateData.is_stale ? 'Stale (>6m)' : dateData.is_future_dated ? 'Post-Dated' : dateData.parsed_date ? '✓ Within Limit' : 'Missing'}
                </span>
              </div>

              {/* Card 3: Signature ROI */}
              <div className="p-3 rounded-xl border border-slate-200/70 bg-slate-50/50 flex flex-col justify-between">
                <div>
                  <div className="flex items-center gap-1.5 mb-1.5 text-slate-700">
                    <Fingerprint className="w-3.5 h-3.5 text-purple-600" />
                    <span className="text-[11px] font-bold uppercase tracking-wider">Signature</span>
                  </div>
                  <p className="text-[11px] text-slate-500 mb-1 font-mono">
                    Match:{' '}
                    {signatureData.similarity_score !== undefined
                      ? `${(signatureData.similarity_score * 100).toFixed(0)}%`
                      : 'Checked'}
                  </p>
                  <p className="text-[11px] text-slate-500 mb-2 capitalize">
                    {signatureData.decision || 'Present'}
                  </p>
                </div>
                <span
                  className={`inline-block px-2 py-0.5 rounded text-[10px] font-medium text-center ${
                    signatureData.decision === 'match'
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60'
                      : signatureData.decision === 'suspicious'
                      ? 'bg-amber-50 text-amber-700 border border-amber-200/60'
                      : 'bg-blue-50 text-blue-700 border border-blue-200/60'
                  }`}
                >
                  {signatureData.decision === 'match' ? '✓ Verified' : signatureData.decision === 'suspicious' ? '⚠ Suspicious' : '✓ Present'}
                </span>
              </div>

              {/* Card 4: MICR Band */}
              <div className="p-3 rounded-xl border border-slate-200/70 bg-slate-50/50 flex flex-col justify-between">
                <div>
                  <div className="flex items-center gap-1.5 mb-1.5 text-slate-700">
                    <Layers className="w-3.5 h-3.5 text-amber-600" />
                    <span className="text-[11px] font-bold uppercase tracking-wider">MICR Band</span>
                  </div>
                  <p className="text-[11px] text-slate-500 mb-1 font-mono">
                    No: {micrData.cheque_number || 'N/A'}
                  </p>
                  <p className="text-[11px] text-slate-500 mb-2 font-mono truncate" title={micrData.micr_code || ''}>
                    {micrData.micr_code || 'N/A'}
                  </p>
                </div>
                <span
                  className={`inline-block px-2 py-0.5 rounded text-[10px] font-medium text-center ${
                    micrData.is_valid ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60' : 'bg-amber-50 text-amber-700 border border-amber-200/60'
                  }`}
                >
                  {micrData.is_valid ? '✓ Compliant' : '⚠ Non-standard'}
                </span>
              </div>

              {/* Card 5: Digital Forensics */}
              <div className="p-3 rounded-xl border border-slate-200/70 bg-slate-50/50 flex flex-col justify-between">
                <div>
                  <div className="flex items-center gap-1.5 mb-1.5 text-slate-700">
                    <Copy className="w-3.5 h-3.5 text-teal-600" />
                    <span className="text-[11px] font-bold uppercase tracking-wider">Forensics</span>
                  </div>
                  <p className="text-[11px] text-slate-500 mb-1 font-mono">
                    ELA Index: {forensicDetails.ela_tampering_score || 0}/100
                  </p>
                  <p className="text-[11px] text-slate-500 mb-2 font-mono">
                    {forensicDetails.is_duplicate ? 'DUPLICATE' : 'Clear Hash'}
                  </p>
                </div>
                <span
                  className={`inline-block px-2 py-0.5 rounded text-[10px] font-medium text-center ${
                    !forensicDetails.is_duplicate && (forensicDetails.ela_tampering_score || 0) < 50
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60'
                      : 'bg-rose-50 text-rose-700 border border-rose-200/60'
                  }`}
                >
                  {!forensicDetails.is_duplicate ? '✓ Authentic' : '🚨 Duplicate'}
                </span>
              </div>
            </div>

            {/* Suspicious Regions List */}
            {suspiciousRegions.length > 0 && (
              <div>
                <h4 className="text-[11px] font-bold text-slate-700 uppercase tracking-wider mb-2.5">
                  Forensic Tampering Triggers ({suspiciousRegions.length})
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

      {/* Signature Biometric Verification & Specimen Comparison Panel */}
      {fraudAnalysis && (
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-xl bg-purple-50 border border-purple-100 flex items-center justify-center text-purple-600">
                <Fingerprint className="w-4 h-4" />
              </div>
              <div>
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                  Biometric Signature Verification & Specimen Analysis
                </h3>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Multi-metric topological, morphological & guideline-suppressed stroke matching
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
                      src={`data:image/png;base64,${signatureData.extracted_sig_crop_b64}`}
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
                      src={`data:image/png;base64,${signatureData.reference_sig_crop_b64}`}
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
                      src={`data:image/png;base64,${signatureData.diff_heatmap_b64}`}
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

            {/* Metrics Breakdown Grid */}
            <div className="bg-slate-50/80 rounded-xl p-4 border border-slate-200/70">
              <div className="flex items-center justify-between mb-3">
                <h4 className="text-[11px] font-bold uppercase tracking-wider text-slate-700">
                  Multi-Metric Verification Scores
                </h4>
                <div className="text-xs font-mono text-slate-600">
                  Overall Biometric Match:{' '}
                  <span className="font-bold text-slate-900 text-sm">
                    {signatureData.similarity_score !== undefined
                      ? `${(signatureData.similarity_score * 100).toFixed(1)}%`
                      : 'N/A'}
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
                {/* HOG Cosine */}
                <div className="bg-white p-2.5 rounded-lg border border-slate-200 shadow-2xs">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">HOG Stroke Angle</p>
                  <p className="text-sm font-bold text-slate-800 mt-0.5">
                    {signatureData.hog_score !== undefined ? `${(signatureData.hog_score * 100).toFixed(1)}%` : '—'}
                  </p>
                  <div className="w-full bg-slate-100 rounded-full h-1 mt-1.5">
                    <div
                      className="bg-indigo-600 h-1 rounded-full"
                      style={{ width: `${Math.min(100, Math.max(0, (signatureData.hog_score || 0) * 100))}%` }}
                    />
                  </div>
                </div>

                {/* Skeleton Topology */}
                <div className="bg-white p-2.5 rounded-lg border border-slate-200 shadow-2xs">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Skeleton Topology</p>
                  <p className="text-sm font-bold text-slate-800 mt-0.5">
                    {signatureData.skeleton_score !== undefined ? `${(signatureData.skeleton_score * 100).toFixed(1)}%` : '—'}
                  </p>
                  <div className="w-full bg-slate-100 rounded-full h-1 mt-1.5">
                    <div
                      className="bg-purple-600 h-1 rounded-full"
                      style={{ width: `${Math.min(100, Math.max(0, (signatureData.skeleton_score || 0) * 100))}%` }}
                    />
                  </div>
                </div>

                {/* SSIM Structural */}
                <div className="bg-white p-2.5 rounded-lg border border-slate-200 shadow-2xs">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">SSIM Structure</p>
                  <p className="text-sm font-bold text-slate-800 mt-0.5">
                    {signatureData.ssim_score !== undefined ? `${(signatureData.ssim_score * 100).toFixed(1)}%` : '—'}
                  </p>
                  <div className="w-full bg-slate-100 rounded-full h-1 mt-1.5">
                    <div
                      className="bg-blue-600 h-1 rounded-full"
                      style={{ width: `${Math.min(100, Math.max(0, (signatureData.ssim_score || 0) * 100))}%` }}
                    />
                  </div>
                </div>

                {/* Stroke Width */}
                <div className="bg-white p-2.5 rounded-lg border border-slate-200 shadow-2xs">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Pen Stroke Width</p>
                  <p className="text-sm font-bold text-slate-800 mt-0.5">
                    {signatureData.stroke_width_score !== undefined ? `${(signatureData.stroke_width_score * 100).toFixed(1)}%` : '—'}
                  </p>
                  <div className="w-full bg-slate-100 rounded-full h-1 mt-1.5">
                    <div
                      className="bg-teal-600 h-1 rounded-full"
                      style={{ width: `${Math.min(100, Math.max(0, (signatureData.stroke_width_score || 0) * 100))}%` }}
                    />
                  </div>
                </div>

                {/* ORB Keypoints */}
                <div className="bg-white p-2.5 rounded-lg border border-slate-200 shadow-2xs">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">ORB Features</p>
                  <p className="text-sm font-bold text-slate-800 mt-0.5">
                    {signatureData.orb_feature_score !== undefined ? `${(signatureData.orb_feature_score * 100).toFixed(1)}%` : '—'}
                  </p>
                  <p className="text-[9px] text-slate-400 font-mono">
                    {signatureData.matched_keypoints || 0} pts
                  </p>
                </div>

                {/* Siamese CNN (or Hu Moments fallback) */}
                <div className="bg-white p-2.5 rounded-lg border border-slate-200 shadow-2xs">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">
                    {signatureData.siamese_score !== undefined && signatureData.siamese_score !== null ? 'Siamese Deep CNN' : 'Hu Moments Shape'}
                  </p>
                  <p className="text-sm font-bold text-slate-800 mt-0.5">
                    {signatureData.siamese_score !== undefined && signatureData.siamese_score !== null
                      ? `${(signatureData.siamese_score * 100).toFixed(1)}%`
                      : signatureData.hu_moments_score !== undefined
                      ? `${(signatureData.hu_moments_score * 100).toFixed(1)}%`
                      : '—'}
                  </p>
                  <div className="w-full bg-slate-100 rounded-full h-1 mt-1.5">
                    <div
                      className="bg-emerald-600 h-1 rounded-full"
                      style={{
                        width: `${Math.min(
                          100,
                          Math.max(
                            0,
                            ((signatureData.siamese_score ?? signatureData.hu_moments_score) || 0) * 100
                          )
                        )}%`
                      }}
                    />
                  </div>
                </div>
              </div>

              {/* Message Note */}
              {signatureData.message && (
                <div className="mt-3 text-xs flex items-center gap-2 text-slate-600">
                  <Info className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
                  <span>{signatureData.message}</span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* OCR Results Panel */}
      {ocrResult && (
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900">
              Extracted Field Data & Character Confidence
            </h3>
            <span className="text-[11px] font-mono text-slate-400">
              Confidence: {(ocrResult.confidence * 100).toFixed(1)}%
            </span>
          </div>
          
          <div className="p-5">
            {ocrResult.extracted_fields && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <div className="bg-slate-50/70 p-3 rounded-xl border border-slate-200/60">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Payee</p>
                  <p className="text-xs font-bold text-slate-800 mt-1 truncate">
                    {ocrResult.extracted_fields.payee || 'Not detected'}
                  </p>
                </div>
                <div className="bg-slate-50/70 p-3 rounded-xl border border-slate-200/60">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Account Number</p>
                  <p className="text-xs font-bold text-slate-800 mt-1 font-mono truncate">
                    {ocrResult.extracted_fields.account_number || 'Not detected'}
                  </p>
                </div>
                <div className="bg-slate-50/70 p-3 rounded-xl border border-slate-200/60">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Date</p>
                  <p className="text-xs font-bold text-slate-800 mt-1 font-mono">
                    {ocrResult.extracted_fields.date || 'Not detected'}
                  </p>
                </div>
                <div className="bg-slate-50/70 p-3 rounded-xl border border-slate-200/60">
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Amount Figures</p>
                  <p className="text-xs font-bold text-slate-800 mt-1 font-mono">
                    {ocrResult.extracted_fields.amount_figures || ocrResult.extracted_fields.amount ? `₹${ocrResult.extracted_fields.amount_figures || ocrResult.extracted_fields.amount}` : 'Not detected'}
                  </p>
                </div>
              </div>
            )}
            {ocrResult.extracted_fields?.amount_words && (
              <div className="mt-3 bg-slate-50/70 p-3 rounded-xl border border-slate-200/60">
                <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Amount in Words</p>
                <p className="text-xs font-medium text-slate-700 mt-1">
                  "{ocrResult.extracted_fields.amount_words}"
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default ChequeViewer;

