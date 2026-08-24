import React from 'react';
import { AlertTriangle, CheckCircle, XCircle } from 'lucide-react';

const ChequeViewer = ({ cheque, ocrResult, fraudAnalysis }) => {
  const getImageUrl = (path) => {
    // Convert local path to API URL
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
        return <CheckCircle className="h-6 w-6 text-success" />;
      case 'reject':
        return <XCircle className="h-6 w-6 text-danger" />;
      case 'flag':
        return <AlertTriangle className="h-6 w-6 text-warning" />;
      default:
        return null;
    }
  };

  const suspiciousRegions = fraudAnalysis?.suspicious_regions
    ? JSON.parse(fraudAnalysis.suspicious_regions)
    : [];

  return (
    <div className="space-y-6">
      {/* Cheque Image */}
      <div className="bg-white rounded-lg shadow-md overflow-hidden">
        <div className="p-4 border-b">
          <h3 className="text-lg font-semibold text-gray-800">Cheque Image</h3>
        </div>
        <div className="p-4">
          {cheque ? (
            <div className="relative">
              <img
                src={getImageUrl(cheque.file_path)}
                alt="Cheque"
                className="w-full h-auto rounded-lg border"
              />
              
              {/* Suspicious Region Overlays */}
              {suspiciousRegions.length > 0 && (
                <div className="absolute top-4 right-4 space-y-2">
                  {suspiciousRegions.map((region, index) => (
                    <div
                      key={index}
                      className={`px-3 py-1 rounded-full text-xs font-medium text-white ${
                        region.severity === 'high'
                          ? 'bg-red-500'
                          : region.severity === 'medium'
                          ? 'bg-yellow-500'
                          : 'bg-blue-500'
                      }`}
                    >
                      {region.type}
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

      {/* Fraud Score Card */}
      {fraudAnalysis && (
        <div className="bg-white rounded-lg shadow-md overflow-hidden">
          <div className="p-4 border-b">
            <h3 className="text-lg font-semibold text-gray-800">Fraud Analysis</h3>
          </div>
          <div className="p-6">
            <div className="flex items-center justify-between mb-6">
              <div>
                <p className="text-sm text-gray-600 mb-1">Fraud Risk Score</p>
                <div className="flex items-center gap-3">
                  <span className="text-4xl font-bold text-gray-800">
                    {fraudAnalysis.fraud_score.toFixed(0)}
                  </span>
                  <span className="text-gray-400">/ 100</span>
                </div>
              </div>
              <div className="flex items-center gap-3">
                {getDecisionIcon(fraudAnalysis.decision)}
                <div className="text-right">
                  <p className="text-sm text-gray-600">Decision</p>
                  <p className="text-lg font-semibold capitalize">
                    {fraudAnalysis.decision}
                  </p>
                </div>
              </div>
            </div>

            {/* Risk Level Bar */}
            <div className="mb-6">
              <div className="flex justify-between text-sm text-gray-600 mb-2">
                <span>Risk Level</span>
                <span className="font-semibold capitalize">
                  {fraudAnalysis.risk_level}
                </span>
              </div>
              <div className="h-3 bg-gray-200 rounded-full overflow-hidden">
                <div
                  className={`h-full ${getRiskColor(fraudAnalysis.risk_level)} transition-all duration-500`}
                  style={{ width: `${fraudAnalysis.fraud_score}%` }}
                />
              </div>
            </div>

            {/* Suspicious Regions */}
            {suspiciousRegions.length > 0 && (
              <div>
                <h4 className="text-sm font-semibold text-gray-700 mb-3">
                  Suspicious Regions Detected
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
                          : 'border-blue-50 bg-blue-50'
                      }`}
                    >
                      <div className="flex items-start gap-2">
                        <AlertTriangle className="h-5 w-5 mt-0.5 text-gray-600" />
                        <div>
                          <p className="font-medium text-gray-800 capitalize">
                            {region.type}
                          </p>
                          <p className="text-sm text-gray-600">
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

      {/* OCR Results */}
      {ocrResult && (
        <div className="bg-white rounded-lg shadow-md overflow-hidden">
          <div className="p-4 border-b">
            <h3 className="text-lg font-semibold text-gray-800">OCR Results</h3>
          </div>
          <div className="p-6">
            <div className="mb-4">
              <div className="flex justify-between text-sm text-gray-600 mb-2">
                <span>Confidence Score</span>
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
              <div className="mb-6">
                <p className="text-sm font-semibold text-gray-700 mb-3">
                  Extracted Fields
                </p>
                <div className="grid grid-cols-4 gap-3">
                  <div className="bg-purple-50 p-3 rounded-lg border border-purple-200">
                    <p className="text-xs text-purple-600 font-medium">Payee</p>
                    <p className="text-sm text-gray-800">{ocrResult.extracted_fields.payee || 'null'}</p>
                  </div>
                  <div className="bg-orange-50 p-3 rounded-lg border border-orange-200">
                    <p className="text-xs text-orange-600 font-medium">Account Number</p>
                    <p className="text-sm text-gray-800">{ocrResult.extracted_fields.account_number || 'null'}</p>
                  </div>
                  <div className="bg-blue-50 p-3 rounded-lg border border-blue-200">
                    <p className="text-xs text-blue-600 font-medium">Date</p>
                    <p className="text-sm text-gray-800">{ocrResult.extracted_fields.date || 'null'}</p>
                  </div>
                  <div className="bg-green-50 p-3 rounded-lg border border-green-200">
                    <p className="text-xs text-green-600 font-medium">Amount</p>
                    <p className="text-sm text-gray-800">{ocrResult.extracted_fields.amount || 'null'}</p>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default ChequeViewer;
