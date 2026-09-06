import React from 'react';
import { 
  TrendingUp, 
  AlertTriangle, 
  Clock, 
  DollarSign, 
  ArrowUpRight, 
  RefreshCw, 
  ShieldAlert, 
  CheckCircle2, 
  XCircle,
  FileText,
  Activity,
  Layers,
  ChevronRight
} from 'lucide-react';

const Dashboard = ({ stats, loading, onRefresh, onSelectCheque }) => {
  // Format currency helper
  const formatCurrency = (value) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 0
    }).format(value);
  };

  if (loading && !stats) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="bg-white rounded-xl p-5 h-24 border border-slate-200/80 shadow-xs"></div>
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 bg-white rounded-xl p-6 h-80 border border-slate-200/80 shadow-xs"></div>
          <div className="bg-white rounded-xl p-6 h-80 border border-slate-200/80 shadow-xs"></div>
        </div>
      </div>
    );
  }

  const {
    total_cheques = 0,
    status_counts = { pending: 0, processing: 0, completed: 0, failed: 0 },
    risk_counts = { low: 0, medium: 0, high: 0 },
    decision_counts = { approve: 0, reject: 0, flag: 0 },
    total_amount_processed = 0,
    total_amount_flagged = 0,
    recent_alerts = []
  } = stats || {};

  const processedPercentage = total_cheques > 0 
    ? Math.round((status_counts.completed / total_cheques) * 100) 
    : 0;

  const totalRiskCount = risk_counts.low + risk_counts.medium + risk_counts.high;
  const getRiskPercentage = (count) => {
    return totalRiskCount > 0 ? Math.round((count / totalRiskCount) * 100) : 0;
  };

  return (
    <div className="space-y-6">
      {/* Top Banner / Summary */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white border border-slate-200/80 rounded-2xl p-5 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200/60">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
              Live Pipeline Active
            </span>
            <span className="text-xs text-slate-400">• CTS-2010 Spatial Engine</span>
          </div>
          <h2 className="text-lg font-bold text-slate-900 mt-1">
            Auditor Clearing & Operations Overview
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Real-time fraud scoring, OCR spatial validation, and digital forensic integrity checks.
          </p>
        </div>

        <button
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold text-slate-700 bg-slate-50 hover:bg-slate-100/80 border border-slate-200 rounded-xl transition-colors disabled:opacity-50 self-start sm:self-center"
        >
          <RefreshCw className={`w-3.5 h-3.5 text-slate-500 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh Metrics</span>
        </button>
      </div>

      {/* Metric Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Total Cheques */}
        <div className="bg-white rounded-xl p-4 border border-slate-200/80 shadow-xs hover:border-slate-300 transition-all">
          <div className="flex items-center justify-between text-slate-500 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Total Scanned</span>
            <FileText className="w-4 h-4 text-slate-400" />
          </div>
          <div className="flex items-baseline justify-between">
            <h3 className="text-2xl font-bold text-slate-900 tracking-tight">{total_cheques}</h3>
            <span className="text-[11px] font-medium text-emerald-600 bg-emerald-50 px-1.5 py-0.5 rounded">
              {processedPercentage}% cleared
            </span>
          </div>
          <p className="text-[11px] text-slate-400 mt-2 font-mono">
            {status_counts.completed} completed • {status_counts.pending} queued
          </p>
        </div>

        {/* High Risk Alerts */}
        <div className="bg-white rounded-xl p-4 border border-slate-200/80 shadow-xs hover:border-slate-300 transition-all">
          <div className="flex items-center justify-between text-slate-500 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Critical Alerts</span>
            <AlertTriangle className="w-4 h-4 text-rose-500" />
          </div>
          <div className="flex items-baseline justify-between">
            <h3 className="text-2xl font-bold text-rose-600 tracking-tight">{risk_counts.high}</h3>
            <span className="text-[11px] font-medium text-rose-600 bg-rose-50 px-1.5 py-0.5 rounded">
              Requires review
            </span>
          </div>
          <p className="text-[11px] text-slate-400 mt-2">
            Tampering / mismatch triggers
          </p>
        </div>

        {/* Pending Action */}
        <div className="bg-white rounded-xl p-4 border border-slate-200/80 shadow-xs hover:border-slate-300 transition-all">
          <div className="flex items-center justify-between text-slate-500 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Pending Action</span>
            <Clock className="w-4 h-4 text-amber-500" />
          </div>
          <div className="flex items-baseline justify-between">
            <h3 className="text-2xl font-bold text-slate-900 tracking-tight">
              {status_counts.pending + status_counts.processing + decision_counts.flag}
            </h3>
            <span className="text-[11px] font-medium text-amber-600 bg-amber-50 px-1.5 py-0.5 rounded">
              {decision_counts.flag} flagged
            </span>
          </div>
          <p className="text-[11px] text-slate-400 mt-2">
            Awaiting manual sign-off
          </p>
        </div>

        {/* Financial Volume */}
        <div className="bg-white rounded-xl p-4 border border-slate-200/80 shadow-xs hover:border-slate-300 transition-all">
          <div className="flex items-center justify-between text-slate-500 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Cleared Volume</span>
            <DollarSign className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="flex items-baseline justify-between">
            <h3 className="text-xl font-bold text-emerald-700 tracking-tight truncate max-w-[140px]" title={formatCurrency(total_amount_processed)}>
              {formatCurrency(total_amount_processed)}
            </h3>
          </div>
          <p className="text-[11px] text-slate-400 mt-2 truncate" title={formatCurrency(total_amount_flagged)}>
            Flagged: <span className="text-rose-600 font-semibold">{formatCurrency(total_amount_flagged)}</span>
          </p>
        </div>
      </div>

      {/* Main Details Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: Critical Alerts & Recent Cheques */}
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200/80 shadow-xs p-5 flex flex-col">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100 mb-3">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-slate-700" />
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-800">
                Recent Clearances & Forensic Flagged
              </h4>
            </div>
            <span className="text-[11px] font-medium text-slate-500">
              Sorted by risk
            </span>
          </div>

          <div className="flex-1 overflow-y-auto space-y-2 max-h-[380px] pr-0.5">
            {recent_alerts.length === 0 ? (
              <div className="flex flex-col items-center justify-center text-center py-16 text-slate-400">
                <CheckCircle2 className="w-8 h-8 text-emerald-500 mb-2" />
                <p className="text-xs font-semibold text-slate-700">Audit queue is clear</p>
                <p className="text-[11px] text-slate-400">Upload or analyze cheques to generate forensic reports</p>
              </div>
            ) : (
              recent_alerts.map((alert) => (
                <div 
                  key={alert.id}
                  className="flex items-center justify-between p-3 rounded-xl border border-slate-100 bg-slate-50/50 hover:bg-white hover:border-slate-200 transition-all gap-3 group"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 text-xs font-bold ${
                      alert.risk_level === 'high' ? 'bg-rose-100 text-rose-700' :
                      alert.risk_level === 'medium' ? 'bg-amber-100 text-amber-700' : 'bg-emerald-100 text-emerald-700'
                    }`}>
                      {alert.fraud_score}
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-slate-800 truncate" title={alert.filename}>
                        {alert.filename}
                      </p>
                      <div className="flex items-center gap-1.5 text-[11px] text-slate-400 font-mono">
                        <span>{new Date(alert.upload_date).toLocaleDateString('en-GB')}</span>
                        <span>•</span>
                        <span className="text-slate-600 font-sans font-semibold">
                          {alert.amount_figures ? formatCurrency(alert.amount_figures) : 'Unread'}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${
                      alert.decision === 'approve' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60' :
                      alert.decision === 'reject' ? 'bg-rose-50 text-rose-700 border border-rose-200/60' :
                      'bg-amber-50 text-amber-700 border border-amber-200/60'
                    }`}>
                      {alert.decision}
                    </span>

                    <button
                      onClick={() => onSelectCheque(alert.id)}
                      className="p-1 text-slate-400 hover:text-brand-600 hover:bg-slate-100 rounded-lg transition-colors"
                      title="Inspect cheque"
                    >
                      <ChevronRight className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right: Risk Distribution & Quick Launch */}
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs p-5 flex flex-col justify-between space-y-6">
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-800 pb-3 border-b border-slate-100 mb-4">
              Risk Distribution
            </h4>
            
            <div className="space-y-3.5">
              {/* High Risk */}
              <div className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-semibold text-rose-600 flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-rose-500"></span> High Risk
                  </span>
                  <span className="text-slate-500 font-mono text-[11px]">
                    {risk_counts.high} ({getRiskPercentage(risk_counts.high)}%)
                  </span>
                </div>
                <div className="w-full bg-slate-100 h-1.5 rounded-full overflow-hidden">
                  <div 
                    className="bg-rose-500 h-1.5 rounded-full transition-all duration-300" 
                    style={{ width: `${getRiskPercentage(risk_counts.high)}%` }}
                  />
                </div>
              </div>

              {/* Medium Risk */}
              <div className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-semibold text-amber-600 flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-amber-500"></span> Medium Risk
                  </span>
                  <span className="text-slate-500 font-mono text-[11px]">
                    {risk_counts.medium} ({getRiskPercentage(risk_counts.medium)}%)
                  </span>
                </div>
                <div className="w-full bg-slate-100 h-1.5 rounded-full overflow-hidden">
                  <div 
                    className="bg-amber-500 h-1.5 rounded-full transition-all duration-300" 
                    style={{ width: `${getRiskPercentage(risk_counts.medium)}%` }}
                  />
                </div>
              </div>

              {/* Low Risk */}
              <div className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-semibold text-emerald-600 flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span> Low / Authentic
                  </span>
                  <span className="text-slate-500 font-mono text-[11px]">
                    {risk_counts.low} ({getRiskPercentage(risk_counts.low)}%)
                  </span>
                </div>
                <div className="w-full bg-slate-100 h-1.5 rounded-full overflow-hidden">
                  <div 
                    className="bg-emerald-500 h-1.5 rounded-full transition-all duration-300" 
                    style={{ width: `${getRiskPercentage(risk_counts.low)}%` }}
                  />
                </div>
              </div>
            </div>
          </div>

          {/* Quick Upload CTA */}
          <div className="bg-slate-50/70 rounded-xl p-4 border border-slate-200/70 text-center space-y-2.5">
            <h5 className="text-xs font-bold text-slate-800">Scan New Cheque Document</h5>
            <p className="text-[11px] text-slate-500 leading-relaxed">
              Upload scanned image to run OCR, CAR/LAR validation, and signature verification.
            </p>
            <button
              onClick={() => onSelectCheque(null)}
              className="w-full py-2 bg-slate-900 hover:bg-slate-800 text-white font-semibold text-xs rounded-lg transition-colors shadow-xs"
            >
              Upload Document
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;

