import React, { useState, useEffect } from 'react';
import {
  AlertTriangle,
  CheckCircle,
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
  Info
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
  const bankColor = overlayMetadata?.bank_color || '#3b82f6';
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
        return 'bg-red-500';
      case 'medium':
        return 'bg-yellow-500';
      case 'low':
        return 'bg-green-500';
      default:
        return 'bg-gray-500';
    }
  };

  const getDecisionIcon = (decision) => {
    switch (decision) {
      case 'approve':
        return <CheckCircle className="h-6 w-6 text-green-500" />;
      case 'reject':
        return <XCircle className="h-6 w-6 text-red-500" />;
      case 'flag':
        return <AlertTriangle className="h-6 w-6 text-yellow-500" />;
      default:
        return null;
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
  const signatureData = forensicDetails?.signature_analysis || {};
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
        reason: reviewReason || `Manual assessment: marked as ${reviewDecision}`,
        reviewer_id: 'ops_reviewer',
        corrected_fields: correctedFields
      });
      setReviewSuccess(`Decision (${reviewDecision.toUpperCase()}) and field updates recorded.`);
      setIsEditing(false);
      if (onUpdate) onUpdate();
    } catch (err) {
      setReviewError(err.response?.data?.detail || 'Failed to submit review decision');
    } finally {
      setSubmittingReview(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Cheque Image & Interactive SVG Spatial Anchoring Overlay */}
      <div className="bg-white rounded-xl shadow-md overflow-hidden border border-gray-100">
        <div className="p-4 border-b flex flex-wrap items-center justify-between gap-3 bg-slate-50/70">
          <div className="flex items-center gap-2.5">
            <Building className="h-5 w-5 text-indigo-600" />
            <div>
              <h3 className="text-base font-bold text-gray-800 flex items-center gap-2">
                Spatial Template Inspection
                <span
                  className="px-2.5 py-0.5 rounded-full text-xs font-semibold text-white tracking-wide"
                  style={{ backgroundColor: bankColor }}
                >
                  {bankLabel}
                </span>
              </h3>
              <p className="text-xs text-gray-500">
                CTS-2010 Anchored Layout • Cheque ID #{cheque?.id}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowZones(!showZones)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                showZones
                  ? 'bg-indigo-50 border-indigo-200 text-indigo-700'
                  : 'bg-white border-gray-300 text-gray-600 hover:bg-gray-50'
              }`}
            >
              {showZones ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
              {showZones ? 'Hide Template ROI Zones' : 'Show Template ROI Zones'}
            </button>
            <button
              onClick={() => setIsEditing(!isEditing)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                isEditing
                  ? 'bg-amber-50 border-amber-300 text-amber-800'
                  : 'bg-white border-gray-300 text-gray-700 hover:bg-gray-50'
              }`}
            >
              <Edit3 className="h-3.5 w-3.5" />
              {isEditing ? 'Close Reviewer Panel' : 'Auditor Review / Edit'}
            </button>
          </div>
        </div>

        <div className="p-4">
          {cheque ? (
            <div className="relative border border-slate-200 rounded-lg overflow-hidden bg-slate-950 flex justify-center">
              <img
                src={getImageUrl(cheque.file_path)}
                alt="Cheque Inspection"
                className="w-full max-h-[480px] object-contain block"
              />

              {/* Interactive SVG Template & Field Overlay Layer */}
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
                    const strokeColor = fieldData.color || '#3b82f6';

                    return (
                      <g
                        key={fieldName}
                        onMouseEnter={() => setHoveredField(fieldName)}
                        onMouseLeave={() => setHoveredField(null)}
                        className="cursor-pointer"
                      >
                        {/* Zone Bounding Box */}
                        <rect
                          x={`${x1}%`}
                          y={`${y1}%`}
                          width={`${width}%`}
                          height={`${height}%`}
                          fill={isHovered ? strokeColor : strokeColor}
                          fillOpacity={isHovered ? 0.28 : 0.12}
                          stroke={strokeColor}
                          strokeWidth={isHovered ? 1.2 : 0.6}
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
                            fillOpacity="0.92"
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
                            {fieldData.confidence !== null && fieldData.confidence !== undefined
                              ? ` (${Math.round(fieldData.confidence * 100)}%)`
                              : ''}
                          </text>
                        </g>
                      </g>
                    );
                  })}
                </svg>
              )}

              {/* Hover Details Floating Banner */}
              {hoveredField && templateZones[hoveredField] && (
                <div className="absolute bottom-3 left-3 bg-slate-900/90 text-white px-3 py-1.5 rounded-md text-xs backdrop-blur-sm border border-slate-700 shadow-lg pointer-events-none">
                  <span className="font-bold text-indigo-300 capitalize">
                    {templateZones[hoveredField].label || hoveredField}:
                  </span>{' '}
                  <span className="text-gray-200">
                    {extractedFields[hoveredField] ||
                      extractedFields?.field_details?.[hoveredField]?.value ||
                      'Not extracted / Blank'}
                  </span>
                </div>
              )}

              {/* Suspicious Badges */}
              {suspiciousRegions.length > 0 && (
                <div className="absolute top-3 right-3 space-y-1.5 max-w-xs pointer-events-none">
                  {suspiciousRegions.slice(0, 3).map((region, index) => (
                    <div
                      key={index}
                      className={`px-3 py-1 rounded-full text-xs font-semibold text-white shadow-md flex items-center gap-1.5 ${
                        region.severity === 'high'
                          ? 'bg-red-600/95'
                          : region.severity === 'medium'
                          ? 'bg-yellow-600/95'
                          : 'bg-blue-600/95'
                      }`}
                    >
                      <AlertTriangle className="h-3.5 w-3.5" />
                      <span>{region.type.replace(/_/g, ' ').toUpperCase()}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="text-center py-12 text-gray-500">
              No cheque image available
            </div>
          )}
        </div>
      </div>

      {/* Auditor Action / Reviewer Panel */}
      {isEditing && (
        <div className="bg-amber-50/60 border border-amber-200 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between pb-3 mb-4 border-b border-amber-200">
            <div className="flex items-center gap-2">
              <Edit3 className="h-5 w-5 text-amber-700" />
              <h4 className="font-bold text-gray-800 text-sm">Auditor Review & Manual Field Correction</h4>
            </div>
            <span className="text-xs text-amber-800 font-medium">Changes will be committed to Audit Log</span>
          </div>

          {reviewSuccess && (
            <div className="mb-4 p-3 bg-green-100 border border-green-300 text-green-800 text-xs rounded-lg flex items-center gap-2">
              <Check className="h-4 w-4 text-green-700" />
              <span>{reviewSuccess}</span>
            </div>
          )}

          {reviewError && (
            <div className="mb-4 p-3 bg-red-100 border border-red-300 text-red-800 text-xs rounded-lg flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-red-700" />
              <span>{reviewError}</span>
            </div>
          )}

          <form onSubmit={handleReviewSubmit} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-1">Payee Name</label>
                <input
                  type="text"
                  value={correctedFields.payee}
                  onChange={(e) => setCorrectedFields({ ...correctedFields, payee: e.target.value })}
                  placeholder="e.g. Prateek Agrawal"
                  className="w-full text-xs px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-400 bg-white"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-1">Amount (Figures ₹)</label>
                <input
                  type="text"
                  value={correctedFields.amount_figures}
                  onChange={(e) => setCorrectedFields({ ...correctedFields, amount_figures: e.target.value })}
                  placeholder="e.g. 5025000"
                  className="w-full text-xs px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-400 bg-white"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-1">Date (DD/MM/YYYY)</label>
                <input
                  type="text"
                  value={correctedFields.cheque_date}
                  onChange={(e) => setCorrectedFields({ ...correctedFields, cheque_date: e.target.value })}
                  placeholder="e.g. 05/04/2019"
                  className="w-full text-xs px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-400 bg-white"
                />
              </div>

              <div className="md:col-span-2">
                <label className="block text-xs font-semibold text-gray-700 mb-1">Amount in Words</label>
                <input
                  type="text"
                  value={correctedFields.amount_words}
                  onChange={(e) => setCorrectedFields({ ...correctedFields, amount_words: e.target.value })}
                  placeholder="e.g. Fifty Lakh Twenty Five Thousand Only"
                  className="w-full text-xs px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-400 bg-white"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-1">Account Number</label>
                <input
                  type="text"
                  value={correctedFields.account_number}
                  onChange={(e) => setCorrectedFields({ ...correctedFields, account_number: e.target.value })}
                  placeholder="e.g. 35583310826"
                  className="w-full text-xs px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-400 bg-white"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2">
              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-1">Reviewer Final Decision</label>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setReviewDecision('approve')}
                    className={`flex-1 py-2 text-xs font-bold rounded-lg border flex items-center justify-center gap-1.5 transition-all ${
                      reviewDecision === 'approve'
                        ? 'bg-green-600 text-white border-green-600 shadow-sm'
                        : 'bg-white text-gray-700 border-gray-300 hover:bg-gray-50'
                    }`}
                  >
                    <CheckCircle className="h-4 w-4" />
                    Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => setReviewDecision('flag')}
                    className={`flex-1 py-2 text-xs font-bold rounded-lg border flex items-center justify-center gap-1.5 transition-all ${
                      reviewDecision === 'flag'
                        ? 'bg-yellow-500 text-white border-yellow-500 shadow-sm'
                        : 'bg-white text-gray-700 border-gray-300 hover:bg-gray-50'
                    }`}
                  >
                    <AlertTriangle className="h-4 w-4" />
                    Flag
                  </button>
                  <button
                    type="button"
                    onClick={() => setReviewDecision('reject')}
                    className={`flex-1 py-2 text-xs font-bold rounded-lg border flex items-center justify-center gap-1.5 transition-all ${
                      reviewDecision === 'reject'
                        ? 'bg-red-600 text-white border-red-600 shadow-sm'
                        : 'bg-white text-gray-700 border-gray-300 hover:bg-gray-50'
                    }`}
                  >
                    <XCircle className="h-4 w-4" />
                    Reject
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-1">Audit Remarks / Justification</label>
                <input
                  type="text"
                  value={reviewReason}
                  onChange={(e) => setReviewReason(e.target.value)}
                  placeholder="e.g. Verified amount against customer deposit slip"
                  className="w-full text-xs px-3 py-2 border rounded-lg focus:ring-2 focus:ring-amber-400 bg-white"
                  required
                />
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setIsEditing(false)}
                className="px-4 py-2 text-xs font-medium text-gray-600 bg-white border border-gray-300 rounded-lg hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submittingReview}
                className="flex items-center gap-1.5 px-5 py-2 text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg shadow-sm disabled:opacity-50"
              >
                {submittingReview ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                {submittingReview ? 'Submitting...' : 'Save Decision & Log Audit'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Fraud Analysis Overview */}
      {fraudAnalysis && (
        <div className="bg-white rounded-xl shadow-md overflow-hidden border border-gray-100">
          <div className="p-4 border-b bg-gray-50 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-blue-600" />
              <h3 className="text-base font-bold text-gray-800">Unified Fraud Assessment</h3>
            </div>
            <span
              className={`px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider text-white ${getRiskColor(
                fraudAnalysis.risk_level
              )}`}
            >
              {fraudAnalysis.risk_level} Risk
            </span>
          </div>
          <div className="p-6">
            <div className="flex items-center justify-between mb-6">
              <div>
                <p className="text-xs text-gray-500 mb-1">Unified Fraud Risk Score</p>
                <div className="flex items-center gap-3">
                  <span className="text-4xl font-extrabold text-gray-900">
                    {fraudAnalysis.fraud_score.toFixed(1)}
                  </span>
                  <span className="text-gray-400 text-lg">/ 100</span>
                </div>
              </div>
              <div className="flex items-center gap-3 bg-gray-50 px-4 py-2.5 rounded-xl border border-gray-200">
                {getDecisionIcon(fraudAnalysis.decision)}
                <div className="text-right">
                  <p className="text-xs text-gray-500">Pipeline Recommendation</p>
                  <p className="text-base font-bold capitalize text-gray-800">
                    {fraudAnalysis.decision}
                  </p>
                </div>
              </div>
            </div>

            {/* Risk Level Bar */}
            <div className="mb-6">
              <div className="flex justify-between text-xs text-gray-500 mb-1.5 font-medium">
                <span>0 (Safe)</span>
                <span>30 (Low Threshold)</span>
                <span>60 (High Threshold)</span>
                <span>100 (Critical Fraud)</span>
              </div>
              <div className="h-3 bg-gray-100 rounded-full overflow-hidden border border-gray-200">
                <div
                  className={`h-full ${getRiskColor(fraudAnalysis.risk_level)} transition-all duration-500`}
                  style={{ width: `${Math.min(100, Math.max(5, fraudAnalysis.fraud_score))}%` }}
                />
              </div>
            </div>

            {/* Forensics Cards Grid (5 Modular Inspection Engines) */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3.5 mb-6">
              {/* Card 1: Amount Cross-Check (CAR/LAR) */}
              <div className="p-3.5 rounded-xl border bg-blue-50/50 border-blue-200">
                <div className="flex items-center gap-2 mb-1.5">
                  <FileCode className="h-4 w-4 text-blue-600" />
                  <span className="text-xs font-bold text-blue-900">CAR/LAR Engine</span>
                </div>
                <p className="text-xs text-gray-600 mb-1 truncate" title={amountData.amount_words_raw || ''}>
                  Words: <span className="font-semibold text-gray-800">{amountData.amount_words_raw || 'N/A'}</span>
                </p>
                <p className="text-xs text-gray-600 mb-2">
                  Figures:{' '}
                  <span className="font-semibold text-gray-800">
                    {amountData.amount_figures_raw ? `₹${amountData.amount_figures_raw}` : 'N/A'}
                  </span>
                </p>
                <span
                  className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold ${
                    amountData.is_matched ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                  }`}
                >
                  {amountData.is_matched ? '✓ Words Match Figures' : '⚠ Mismatch / Unverified'}
                </span>
              </div>

              {/* Card 2: Date Policy Validation (Layer 3) */}
              <div className="p-3.5 rounded-xl border bg-teal-50/50 border-teal-200">
                <div className="flex items-center gap-2 mb-1.5">
                  <Calendar className="h-4 w-4 text-teal-700" />
                  <span className="text-xs font-bold text-teal-900">Date Policy</span>
                </div>
                <p className="text-xs text-gray-600 mb-1">
                  Issue Date:{' '}
                  <span className="font-semibold text-gray-800">
                    {dateData.parsed_date || cheque?.cheque_date || 'N/A'}
                  </span>
                </p>
                <p className="text-xs text-gray-600 mb-2">
                  Elapsed:{' '}
                  <span className="font-semibold text-gray-800">
                    {dateData.days_from_today !== null && dateData.days_from_today !== undefined
                      ? `${dateData.days_from_today} days`
                      : 'Unknown'}
                  </span>
                </p>
                <span
                  className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold ${
                    dateData.is_stale
                      ? 'bg-red-100 text-red-800'
                      : dateData.is_future_dated
                      ? 'bg-yellow-100 text-yellow-800'
                      : dateData.parsed_date
                      ? 'bg-green-100 text-green-800'
                      : 'bg-gray-100 text-gray-700'
                  }`}
                >
                  {dateData.is_stale
                    ? '🚨 Stale (>6 Months)'
                    : dateData.is_future_dated
                    ? '⚠ Post-Dated (>7d)'
                    : dateData.parsed_date
                    ? '✓ Within 3-6m Limit'
                    : 'Date Missing'}
                </span>
              </div>

              {/* Card 3: Signature Verification */}
              <div className="p-3.5 rounded-xl border bg-purple-50/50 border-purple-200">
                <div className="flex items-center gap-2 mb-1.5">
                  <Fingerprint className="h-4 w-4 text-purple-600" />
                  <span className="text-xs font-bold text-purple-900">Signature ROI</span>
                </div>
                <p className="text-xs text-gray-600 mb-1">
                  Biometrics:{' '}
                  <span className="font-semibold text-gray-800">
                    {signatureData.similarity_score !== undefined
                      ? `${(signatureData.similarity_score * 100).toFixed(1)}%`
                      : 'Checked'}
                  </span>
                </p>
                <p className="text-xs text-gray-600 mb-2">
                  Status:{' '}
                  <span className="font-semibold capitalize text-gray-800">
                    {signatureData.decision || 'Present'}
                  </span>
                </p>
                <span
                  className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold ${
                    signatureData.decision === 'match'
                      ? 'bg-green-100 text-green-800'
                      : signatureData.decision === 'suspicious'
                      ? 'bg-yellow-100 text-yellow-800'
                      : 'bg-blue-100 text-blue-800'
                  }`}
                >
                  {signatureData.decision === 'match'
                    ? '✓ Signature Verified'
                    : signatureData.decision === 'suspicious'
                    ? '⚠ Discrepancy'
                    : '✓ Signature Detected'}
                </span>
              </div>

              {/* Card 4: MICR / CTS-2010 Band */}
              <div className="p-3.5 rounded-xl border bg-amber-50/50 border-amber-200">
                <div className="flex items-center gap-2 mb-1.5">
                  <Layers className="h-4 w-4 text-amber-700" />
                  <span className="text-xs font-bold text-amber-900">CTS-2010 MICR</span>
                </div>
                <p className="text-xs text-gray-600 mb-1">
                  Cheque No: <span className="font-semibold text-gray-800">{micrData.cheque_number || 'N/A'}</span>
                </p>
                <p className="text-xs text-gray-600 mb-2">
                  MICR: <span className="font-semibold text-gray-800">{micrData.micr_code || 'N/A'}</span>
                </p>
                <span
                  className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold ${
                    micrData.is_valid ? 'bg-green-100 text-green-800' : 'bg-yellow-100 text-yellow-800'
                  }`}
                >
                  {micrData.is_valid ? '✓ CTS-2010 Compliant' : '⚠ Non-standard MICR'}
                </span>
              </div>

              {/* Card 5: Digital Image Forensics (ELA & Ink) */}
              <div className="p-3.5 rounded-xl border bg-emerald-50/50 border-emerald-200">
                <div className="flex items-center gap-2 mb-1.5">
                  <Copy className="h-4 w-4 text-emerald-700" />
                  <span className="text-xs font-bold text-emerald-900">Image Forensics</span>
                </div>
                <p className="text-xs text-gray-600 mb-1">
                  ELA Index: <span className="font-semibold text-gray-800">{forensicDetails.ela_tampering_score || 0}/100</span>
                </p>
                <p className="text-xs text-gray-600 mb-2">
                  pHash Duplicate:{' '}
                  <span className="font-semibold text-gray-800">
                    {forensicDetails.is_duplicate ? 'DUPLICATE' : 'Clear'}
                  </span>
                </p>
                <span
                  className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold ${
                    !forensicDetails.is_duplicate && (forensicDetails.ela_tampering_score || 0) < 50
                      ? 'bg-green-100 text-green-800'
                      : 'bg-red-100 text-red-800'
                  }`}
                >
                  {!forensicDetails.is_duplicate ? '✓ Authentic' : '🚨 DUPLICATE FOUND'}
                </span>
              </div>
            </div>

            {/* Suspicious Regions List */}
            {suspiciousRegions.length > 0 && (
              <div>
                <h4 className="text-xs font-bold text-gray-800 uppercase tracking-wider mb-3">
                  Detected Suspicious Indicators ({suspiciousRegions.length})
                </h4>
                <div className="space-y-2">
                  {suspiciousRegions.map((region, index) => (
                    <div
                      key={index}
                      className={`p-3 rounded-xl border-l-4 ${
                        region.severity === 'high'
                          ? 'border-red-500 bg-red-50/70'
                          : region.severity === 'medium'
                          ? 'border-yellow-500 bg-yellow-50/70'
                          : 'border-blue-500 bg-blue-50/70'
                      }`}
                    >
                      <div className="flex items-start gap-2">
                        <AlertTriangle
                          className={`h-4 w-4 mt-0.5 ${
                            region.severity === 'high'
                              ? 'text-red-600'
                              : region.severity === 'medium'
                              ? 'text-yellow-600'
                              : 'text-blue-600'
                          }`}
                        />
                        <div>
                          <p className="font-bold text-xs text-gray-900 uppercase tracking-wide">
                            {region.type.replace(/_/g, ' ')}
                          </p>
                          <p className="text-xs text-gray-700 mt-0.5">{region.description}</p>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* OCR Results Panel */}
      {ocrResult && (
        <div className="bg-white rounded-xl shadow-md overflow-hidden border border-gray-100">
          <div className="p-4 border-b flex items-center justify-between">
            <h3 className="text-base font-bold text-gray-800">OCR & Field Extraction</h3>
            <span className="text-xs text-gray-500">Dual-Pass PaddleOCR + Spatial Anchor</span>
          </div>
          <div className="p-6">
            <div className="mb-4">
              <div className="flex justify-between text-xs text-gray-600 mb-1.5 font-medium">
                <span>OCR Character Confidence</span>
                <span className="font-bold">{(ocrResult.confidence * 100).toFixed(1)}%</span>
              </div>
              <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
                <div
                  className={`h-full ${
                    ocrResult.confidence > 0.8
                      ? 'bg-green-500'
                      : ocrResult.confidence > 0.6
                      ? 'bg-yellow-500'
                      : 'bg-red-500'
                  }`}
                  style={{ width: `${ocrResult.confidence * 100}%` }}
                />
              </div>
            </div>

            {/* Extracted Fields */}
            {ocrResult.extracted_fields && (
              <div>
                <p className="text-xs font-bold text-gray-700 uppercase tracking-wider mb-3">
                  Structured Fields Extracted
                </p>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <div className="bg-purple-50 p-3 rounded-lg border border-purple-200">
                    <p className="text-xs text-purple-600 font-medium">Payee</p>
                    <p className="text-sm font-bold text-gray-800">
                      {ocrResult.extracted_fields.payee || 'Not detected'}
                    </p>
                  </div>
                  <div className="bg-orange-50 p-3 rounded-lg border border-orange-200">
                    <p className="text-xs text-orange-600 font-medium">Account Number</p>
                    <p className="text-sm font-bold text-gray-800">
                      {ocrResult.extracted_fields.account_number || 'Not detected'}
                    </p>
                  </div>
                  <div className="bg-blue-50 p-3 rounded-lg border border-blue-200">
                    <p className="text-xs text-blue-600 font-medium">Date</p>
                    <p className="text-sm font-bold text-gray-800">
                      {ocrResult.extracted_fields.date || 'Not detected'}
                    </p>
                  </div>
                  <div className="bg-green-50 p-3 rounded-lg border border-green-200">
                    <p className="text-xs text-green-600 font-medium">Amount (Figures)</p>
                    <p className="text-sm font-bold text-gray-800">
                      {ocrResult.extracted_fields.amount_figures ||
                        ocrResult.extracted_fields.amount ||
                        'Not detected'}
                    </p>
                  </div>
                </div>
                {ocrResult.extracted_fields.amount_words && (
                  <div className="mt-3 bg-gray-50 p-3 rounded-lg border border-gray-200">
                    <p className="text-xs text-gray-500 font-medium">Amount in Words</p>
                    <p className="text-sm font-semibold text-gray-800 italic">
                      "{ocrResult.extracted_fields.amount_words}"
                    </p>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default ChequeViewer;
