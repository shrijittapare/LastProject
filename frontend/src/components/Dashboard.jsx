import React from 'react';
import { 
  TrendingUp, 
  AlertTriangle, 
  Clock, 
  DollarSign, 
  ArrowUpRight, 
  RefreshCw, 
  ShieldAlert, 
  CheckCircle, 
  XCircle,
  FileText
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
        {/* Metric Cards Skeleton */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="bg-white rounded-xl p-6 h-28 border border-gray-100 shadow-sm"></div>
          ))}
        </div>
        {/* Details Skeleton */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 bg-white rounded-xl p-6 h-96 border border-gray-100 shadow-sm"></div>
          <div className="bg-white rounded-xl p-6 h-96 border border-gray-100 shadow-sm"></div>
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
    recent_alerts = [],
    daily_stats = []
  } = stats || {};

  // Calculations
  const processedPercentage = total_cheques > 0 
    ? Math.round((status_counts.completed / total_cheques) * 100) 
    : 0;

  const totalRiskCount = risk_counts.low + risk_counts.medium + risk_counts.high;
  const getRiskPercentage = (count) => {
    return totalRiskCount > 0 ? Math.round((count / totalRiskCount) * 100) : 0;
  };

  return (
    <div className="space-y-6">
      {/* Header and Welcome */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-gradient-to-r from-blue-500 to-indigo-600 text-white rounded-2xl p-6 shadow-md">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Auditor Operations Dashboard</h2>
          <p className="text-blue-100 text-sm mt-1">
            Real-time fraud scoring, OCR analysis metrics, and clearance audit summary.
          </p>
        </div>
        <button
          onClick={onRefresh}
          disabled={loading}
          className="flex items-center justify-center gap-2 bg-white/20 hover:bg-white/30 text-white border border-white/20 px-4 py-2 rounded-xl backdrop-blur-md transition-colors disabled:opacity-50 self-start sm:self-center"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh Stats
        </button>
      </div>

      {/* Metric Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {/* Total Processed */}
        <div className="bg-white rounded-2xl p-6 border border-gray-200 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 flex items-center justify-between">
          <div className="space-y-2">
            <p className="text-sm font-semibold text-gray-500 uppercase tracking-wider">Total Cheques</p>
            <h3 className="text-3xl font-extrabold text-gray-800">{total_cheques}</h3>
            <p className="text-xs text-gray-500 flex items-center gap-1">
              <span className="text-success font-semibold">{processedPercentage}%</span> completed
            </p>
          </div>
          <div className="h-12 w-12 rounded-xl bg-blue-50 flex items-center justify-center text-primary">
            <FileText className="h-6 w-6" />
          </div>
        </div>

        {/* High Risk Alerts */}
        <div className="bg-white rounded-2xl p-6 border border-gray-200 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 flex items-center justify-between">
          <div className="space-y-2">
            <p className="text-sm font-semibold text-gray-500 uppercase tracking-wider">High Risk Alerts</p>
            <h3 className="text-3xl font-extrabold text-danger">{risk_counts.high}</h3>
            <p className="text-xs text-gray-500">
              Needs immediate audit verification
            </p>
          </div>
          <div className="h-12 w-12 rounded-xl bg-red-50 flex items-center justify-center text-danger">
            <AlertTriangle className="h-6 w-6" />
          </div>
        </div>

        {/* Pending Review */}
        <div className="bg-white rounded-2xl p-6 border border-gray-200 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 flex items-center justify-between">
          <div className="space-y-2">
            <p className="text-sm font-semibold text-gray-500 uppercase tracking-wider">Pending Action</p>
            <h3 className="text-3xl font-extrabold text-warning">
              {status_counts.pending + status_counts.processing + decision_counts.flag}
            </h3>
            <p className="text-xs text-gray-500">
              Cheques waiting in queues
            </p>
          </div>
          <div className="h-12 w-12 rounded-xl bg-amber-50 flex items-center justify-center text-warning">
            <Clock className="h-6 w-6" />
          </div>
        </div>

        {/* Financial Volume */}
        <div className="bg-white rounded-2xl p-6 border border-gray-200 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 flex items-center justify-between">
          <div className="space-y-2">
            <p className="text-sm font-semibold text-gray-500 uppercase tracking-wider">Total Value Processed</p>
            <h3 className="text-2xl font-extrabold text-success truncate max-w-[170px]" title={formatCurrency(total_amount_processed)}>
              {formatCurrency(total_amount_processed)}
            </h3>
            <p className="text-xs text-danger font-semibold flex items-center gap-1" title={formatCurrency(total_amount_flagged)}>
              Flagged: {formatCurrency(total_amount_flagged)}
            </p>
          </div>
          <div className="h-12 w-12 rounded-xl bg-emerald-50 flex items-center justify-center text-success">
            <DollarSign className="h-6 w-6" />
          </div>
        </div>
      </div>

      {/* Main Details Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Content - Recent Alerts List */}
        <div className="lg:col-span-2 bg-white rounded-2xl p-6 border border-gray-200 shadow-sm flex flex-col">
          <div className="flex items-center justify-between mb-4 pb-2 border-b">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-5 w-5 text-danger" />
              <h4 className="font-bold text-gray-800">Critical Alerts & Recent Cheques</h4>
            </div>
            <span className="text-xs font-semibold bg-red-100 text-red-800 px-2.5 py-0.5 rounded-full">
              Highest Risk First
            </span>
          </div>

          <div className="flex-1 overflow-y-auto space-y-4 pr-1 max-h-[400px]">
            {recent_alerts.length === 0 ? (
              <div className="flex flex-col items-center justify-center text-center py-20 text-gray-400">
                <CheckCircle className="h-12 w-12 text-success mb-3" />
                <p className="text-lg font-medium">System is clear</p>
                <p className="text-sm">No cheques have been analyzed or flagged yet</p>
              </div>
            ) : (
              recent_alerts.map((alert) => (
                <div 
                  key={alert.id}
                  className="flex flex-col sm:flex-row items-start sm:items-center justify-between p-4 rounded-xl border border-gray-100 bg-gray-50 hover:bg-white hover:border-blue-200 hover:shadow-sm transition-all duration-200 gap-3 group"
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <div className={`h-10 w-10 rounded-xl flex items-center justify-center flex-shrink-0 ${
                      alert.risk_level === 'high' ? 'bg-red-100 text-red-600' :
                      alert.risk_level === 'medium' ? 'bg-amber-100 text-amber-600' : 'bg-green-100 text-green-600'
                    }`}>
                      <FileText className="h-5 w-5" />
                    </div>
                    <div className="min-w-0">
                      <p className="font-semibold text-gray-800 truncate" title={alert.filename}>
                        {alert.filename}
                      </p>
                      <div className="flex flex-wrap gap-2 items-center mt-1 text-xs text-gray-500">
                        <span>{new Date(alert.upload_date).toLocaleDateString()}</span>
                        <span>•</span>
                        <span className="font-bold text-gray-700">
                          {alert.amount_figures ? formatCurrency(alert.amount_figures) : 'Amount Unread'}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-3 w-full sm:w-auto justify-between sm:justify-end">
                    <div className="flex items-center gap-2">
                      <span className={`px-2.5 py-1 rounded-full text-xs font-bold ${
                        alert.risk_level === 'high' ? 'bg-red-100 text-red-800' :
                        alert.risk_level === 'medium' ? 'bg-amber-100 text-amber-800' : 'bg-green-100 text-green-800'
                      }`}>
                        Score: {alert.fraud_score} ({alert.risk_level})
                      </span>
                      <span className={`px-2 py-0.5 rounded text-xs font-semibold uppercase ${
                        alert.decision === 'approve' ? 'bg-green-100 text-green-800 border border-green-200' :
                        alert.decision === 'reject' ? 'bg-red-100 text-red-800 border border-red-200' :
                        'bg-yellow-100 text-yellow-800 border border-yellow-200'
                      }`}>
                        {alert.decision}
                      </span>
                    </div>
                    
                    <button
                      onClick={() => onSelectCheque(alert.id)}
                      className="flex items-center gap-1 text-xs font-bold text-primary hover:text-blue-700 bg-white border border-gray-200 px-3 py-1.5 rounded-lg hover:border-primary shadow-sm hover:shadow transition-all duration-200 group-hover:bg-blue-50"
                    >
                      Audit
                      <ArrowUpRight className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right Content - Risk Distribution & System Status */}
        <div className="bg-white rounded-2xl p-6 border border-gray-200 shadow-sm flex flex-col justify-between space-y-6">
          {/* Risk Level Distribution */}
          <div>
            <h4 className="font-bold text-gray-800 mb-4 pb-2 border-b">Risk Level Distribution</h4>
            <div className="space-y-4">
              {/* High Risk Bar */}
              <div className="space-y-1">
                <div className="flex justify-between text-xs font-semibold">
                  <span className="text-danger flex items-center gap-1">
                    <span className="h-2 w-2 rounded-full bg-danger"></span> High Risk
                  </span>
                  <span className="text-gray-600">{risk_counts.high} cheques ({getRiskPercentage(risk_counts.high)}%)</span>
                </div>
                <div className="w-full bg-gray-100 h-2 rounded-full overflow-hidden">
                  <div 
                    className="bg-danger h-2 rounded-full transition-all duration-500" 
                    style={{ width: `${getRiskPercentage(risk_counts.high)}%` }}
                  ></div>
                </div>
              </div>

              {/* Medium Risk Bar */}
              <div className="space-y-1">
                <div className="flex justify-between text-xs font-semibold">
                  <span className="text-warning flex items-center gap-1">
                    <span className="h-2 w-2 rounded-full bg-warning"></span> Medium Risk
                  </span>
                  <span className="text-gray-600">{risk_counts.medium} cheques ({getRiskPercentage(risk_counts.medium)}%)</span>
                </div>
                <div className="w-full bg-gray-100 h-2 rounded-full overflow-hidden">
                  <div 
                    className="bg-warning h-2 rounded-full transition-all duration-500" 
                    style={{ width: `${getRiskPercentage(risk_counts.medium)}%` }}
                  ></div>
                </div>
              </div>

              {/* Low Risk Bar */}
              <div className="space-y-1">
                <div className="flex justify-between text-xs font-semibold">
                  <span className="text-success flex items-center gap-1">
                    <span className="h-2 w-2 rounded-full bg-success"></span> Low Risk
                  </span>
                  <span className="text-gray-600">{risk_counts.low} cheques ({getRiskPercentage(risk_counts.low)}%)</span>
                </div>
                <div className="w-full bg-gray-100 h-2 rounded-full overflow-hidden">
                  <div 
                    className="bg-success h-2 rounded-full transition-all duration-500" 
                    style={{ width: `${getRiskPercentage(risk_counts.low)}%` }}
                  ></div>
                </div>
              </div>
            </div>
          </div>

          {/* Quick Action Station */}
          <div className="bg-blue-50/50 rounded-xl p-4 border border-blue-100 text-center space-y-3">
            <h5 className="font-bold text-gray-800 text-sm">Need to analyze more cheques?</h5>
            <p className="text-xs text-gray-500">
              Drag-and-drop or select cheque images to execute OCR and ELA analysis pipelines.
            </p>
            <button
              onClick={() => onSelectCheque(null)} // Switch to upload tab
              className="w-full py-2 bg-primary hover:bg-blue-600 text-white font-bold text-sm rounded-lg transition-colors shadow-sm"
            >
              Upload Cheque File
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
