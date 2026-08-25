import React, { useState } from 'react';
import { AlertTriangle, CheckCircle, XCircle, ShieldCheck, Fingerprint, FileCode, Layers, Copy } from 'lucide-react';

const ChequeViewer = ({ cheque, ocrResult, fraudAnalysis }) => {
  const [showBoundingBoxes, setShowBoundingBoxes] = useState(true);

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

  return (
    <div className="space-y-6">
      {/* Cheque Image & Overlay */}
      <div className="bg-white rounded-lg shadow-md overflow-hidden">
        <div className="p-4 border-b flex items-center justify-between">
          <h3 className="text-lg font-semibold text-gray-800">Cheque Inspection</h3>
          <div className="flex items-center gap-2">
            <span className="text-xs text-gray-500">
              Cheque ID: #{cheque?.id} | File: {cheque?.filename}
            </span>
          </div>
        </div>
        <div className="p-4">
          {cheque ? (
            <div className="relative border rounded-lg overflow-hidden bg-gray-50 flex justify-center">
              <img
                src={getImageUrl(cheque.file_path)}
                alt="Cheque Inspection"
                className="w-full max-h-[480px] object-contain rounded-lg"
              />

              {/* Suspicious Badges */}
              {suspiciousRegions.length > 0 && (
                <div className="absolute top-3 right-3 space-y-1.5 max-w-xs">
                  {suspiciousRegions.map((region, index) => (
                    <div
                      key={index}
                      className={`px-3 py-1 rounded-full text-xs font-semibold text-white shadow-sm flex items-center gap-1.5 ${
                        region.severity === 'high'
                          ? 'bg-red-600'
                          : region.severity === 'medium'
                          ? 'bg-yellow-600'
                          : 'bg-blue-600'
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

      {/* Fraud Analysis Overview */}
      {fraudAnalysis && (
        <div className="bg-white rounded-lg shadow-md overflow-hidden">
          <div className="p-4 border-b bg-gray-50 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-blue-600" />
              <h3 className="text-lg font-semibold text-gray-800">Fraud Assessment</h3>
            </div>
            <span className={`px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider text-white ${getRiskColor(fraudAnalysis.risk_level)}`}>
              {fraudAnalysis.risk_level} Risk
            </span>
          </div>
          <div className="p-6">
            <div className="flex items-center justify-between mb-6">
              <div>
                <p className="text-sm text-gray-600 mb-1">Unified Fraud Risk Score</p>
                <div className="flex items-center gap-3">
                  <span className="text-4xl font-extrabold text-gray-900">
                    {fraudAnalysis.fraud_score.toFixed(1)}
                  </span>
                  <span className="text-gray-400 text-lg">/ 100</span>
                </div>
              </div>
              <div className="flex items-center gap-3 bg-gray-50 px-4 py-2 rounded-lg border">
                {getDecisionIcon(fraudAnalysis.decision)}
                <div className="text-right">
                  <p className="text-xs text-gray-500">Automated Recommendation</p>
                  <p className="text-base font-bold capitalize text-gray-800">
                    {fraudAnalysis.decision}
                  </p>
                </div>
              </div>
            </div>

            {/* Risk Level Bar */}
            <div className="mb-6">
              <div className="flex justify-between text-xs text-gray-500 mb-1.5">
                <span>0 (Safe)</span>
                <span>30 (Low Threshold)</span>
                <span>60 (High Threshold)</span>
                <span>100 (Critical Fraud)</span>
              </div>
              <div className="h-3 bg-gray-200 rounded-full overflow-hidden">
                <div
                  className={`h-full ${getRiskColor(fraudAnalysis.risk_level)} transition-all duration-500`}
                  style={{ width: `${Math.min(100, Math.max(5, fraudAnalysis.fraud_score))}%` }}
                />
              </div>
            </div>

            {/* Forensics Cards Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
              {/* Card 1: Amount Cross-Check */}
              <div className="p-3.5 rounded-lg border bg-blue-50/50 border-blue-200">
                <div className="flex items-center gap-2 mb-1.5">
                  <FileCode className="h-4 w-4 text-blue-600" />
                  <span className="text-xs font-bold text-blue-900">Amount Consistency</span>
                </div>
                <p className="text-xs text-gray-600 mb-1">
                  Words: <span className="font-semibold text-gray-800">{amountData.amount_words_raw || 'N/A'}</span>
                </p>
                <p className="text-xs text-gray-600 mb-2">
                  Figures: <span className="font-semibold text-gray-800">{amountData.amount_figures_raw ? `₹${amountData.amount_figures_raw}` : 'N/A'}</span>
                </p>
                <span className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold ${
                  amountData.is_matched ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                }`}>
                  {amountData.is_matched ? '✓ Words Match Figures' : '⚠ Mismatch / Unverified'}
                </span>
              </div>

              {/* Card 2: Signature Verification */}
              <div className="p-3.5 rounded-lg border bg-purple-50/50 border-purple-200">
                <div className="flex items-center gap-2 mb-1.5">
                  <Fingerprint className="h-4 w-4 text-purple-600" />
                  <span className="text-xs font-bold text-purple-900">Signature Biometrics</span>
                </div>
                <p className="text-xs text-gray-600 mb-1">
                  Similarity: <span className="font-semibold text-gray-800">
                    {signatureData.similarity_score !== undefined ? `${(signatureData.similarity_score * 100).toFixed(1)}%` : 'N/A'}
                  </span>
                </p>
                <p className="text-xs text-gray-600 mb-2">
                  Verdict: <span className="font-semibold capitalize text-gray-800">{signatureData.decision || 'N/A'}</span>
                </p>
                <span className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold ${
                  signatureData.decision === 'match' ? 'bg-green-100 text-green-800' :
                  signatureData.decision === 'suspicious' ? 'bg-yellow-100 text-yellow-800' : 'bg-red-100 text-red-800'
                }`}>
                  {signatureData.decision === 'match' ? '✓ Signature Verified' : '⚠ Discrepancy Flagged'}
                </span>
              </div>

              {/* Card 3: MICR / CTS-2010 */}
              <div className="p-3.5 rounded-lg border bg-amber-50/50 border-amber-200">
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
                <span className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold ${
                  micrData.is_valid ? 'bg-green-100 text-green-800' : 'bg-yellow-100 text-yellow-800'
                }`}>
                  {micrData.is_valid ? '✓ CTS-2010 Compliant' : '⚠ Non-standard MICR'}
                </span>
              </div>

              {/* Card 4: Digital Image Forensics (ELA & Ink) */}
              <div className="p-3.5 rounded-lg border bg-emerald-50/50 border-emerald-200">
                <div className="flex items-center gap-2 mb-1.5">
                  <Copy className="h-4 w-4 text-emerald-700" />
                  <span className="text-xs font-bold text-emerald-900">Image Forensics</span>
                </div>
                <p className="text-xs text-gray-600 mb-1">
                  ELA Tampering: <span className="font-semibold text-gray-800">{forensicDetails.ela_tampering_score || 0}/100</span>
                </p>
                <p className="text-xs text-gray-600 mb-2">
                  Duplicate Check: <span className="font-semibold text-gray-800">{forensicDetails.is_duplicate ? 'DUPLICATE' : 'Unique (Clear)'}</span>
                </p>
                <span className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold ${
                  !forensicDetails.is_duplicate && (forensicDetails.ela_tampering_score || 0) < 50
                    ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                }`}>
                  {!forensicDetails.is_duplicate ? '✓ No Duplication' : '🚨 DUPLICATE FOUND'}
                </span>
              </div>
            </div>

            {/* Suspicious Regions List */}
            {suspiciousRegions.length > 0 && (
              <div>
                <h4 className="text-sm font-semibold text-gray-800 mb-3">
                  Detected Suspicious Indicators ({suspiciousRegions.length})
                </h4>
                <div className="space-y-2">
                  {suspiciousRegions.map((region, index) => (
                    <div
                      key={index}
                      className={`p-3 rounded-lg border-l-4 ${
                        region.severity === 'high'
                          ? 'border-red-500 bg-red-50'
                          : region.severity === 'medium'
                          ? 'border-yellow-500 bg-yellow-50'
                          : 'border-blue-500 bg-blue-50'
                      }`}
                    >
                      <div className="flex items-start gap-2">
                        <AlertTriangle className={`h-4 w-4 mt-0.5 ${
                          region.severity === 'high' ? 'text-red-600' : region.severity === 'medium' ? 'text-yellow-600' : 'text-blue-600'
                        }`} />
                        <div>
                          <p className="font-semibold text-xs text-gray-900 uppercase tracking-wide">
                            {region.type.replace(/_/g, ' ')}
                          </p>
                          <p className="text-sm text-gray-700 mt-0.5">
                            {region.description}
                          </p>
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
        <div className="bg-white rounded-lg shadow-md overflow-hidden">
          <div className="p-4 border-b">
            <h3 className="text-lg font-semibold text-gray-800">OCR & Field Extraction</h3>
          </div>
          <div className="p-6">
            <div className="mb-4">
              <div className="flex justify-between text-sm text-gray-600 mb-2">
                <span>OCR Character Confidence</span>
                <span className="font-semibold">
                  {(ocrResult.confidence * 100).toFixed(1)}%
                </span>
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
                <p className="text-sm font-semibold text-gray-700 mb-3">
                  Structured Fields Extracted
                </p>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <div className="bg-purple-50 p-3 rounded-lg border border-purple-200">
                    <p className="text-xs text-purple-600 font-medium">Payee</p>
                    <p className="text-sm font-bold text-gray-800">{ocrResult.extracted_fields.payee || 'Not detected'}</p>
                  </div>
                  <div className="bg-orange-50 p-3 rounded-lg border border-orange-200">
                    <p className="text-xs text-orange-600 font-medium">Account Number</p>
                    <p className="text-sm font-bold text-gray-800">{ocrResult.extracted_fields.account_number || 'Not detected'}</p>
                  </div>
                  <div className="bg-blue-50 p-3 rounded-lg border border-blue-200">
                    <p className="text-xs text-blue-600 font-medium">Date</p>
                    <p className="text-sm font-bold text-gray-800">{ocrResult.extracted_fields.date || 'Not detected'}</p>
                  </div>
                  <div className="bg-green-50 p-3 rounded-lg border border-green-200">
                    <p className="text-xs text-green-600 font-medium">Amount (Figures)</p>
                    <p className="text-sm font-bold text-gray-800">{ocrResult.extracted_fields.amount || 'Not detected'}</p>
                  </div>
                </div>
                {ocrResult.extracted_fields.amount_words && (
                  <div className="mt-3 bg-gray-50 p-3 rounded-lg border border-gray-200">
                    <p className="text-xs text-gray-500 font-medium">Amount in Words</p>
                    <p className="text-sm font-semibold text-gray-800 italic">"{ocrResult.extracted_fields.amount_words}"</p>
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
