import React from 'react';
import { History, Clock, User, FileText, CheckCircle2, AlertTriangle, ShieldCheck } from 'lucide-react';

const AuditLogViewer = ({ logs }) => {
  const formatDate = (dateString) => {
    if (!dateString) return '';
    const date = new Date(dateString);
    return date.toLocaleDateString('en-GB', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    });
  };

  const getActionBadge = (action) => {
    switch (action) {
      case 'upload_cheque':
        return 'bg-blue-50 text-blue-700 border-blue-200/60';
      case 'analyze_cheque':
        return 'bg-amber-50 text-amber-700 border-amber-200/60';
      case 'analysis_complete':
        return 'bg-emerald-50 text-emerald-700 border-emerald-200/60';
      case 'analysis_failed':
        return 'bg-rose-50 text-rose-700 border-rose-200/60';
      case 'manual_review':
        return 'bg-purple-50 text-purple-700 border-purple-200/60';
      default:
        return 'bg-slate-50 text-slate-700 border-slate-200/60';
    }
  };

  if (!logs || logs.length === 0) {
    return (
      <div className="text-center py-16 px-4 rounded-xl border border-dashed border-slate-200 bg-slate-50/40">
        <History className="w-9 h-9 mx-auto mb-2 text-slate-300" />
        <p className="text-sm font-semibold text-slate-700">No audit logs recorded</p>
        <p className="text-xs text-slate-400 mt-0.5">Events and auditor decisions will appear here</p>
      </div>
    );
  }

  return (
    <div className="relative border border-slate-200/80 rounded-xl overflow-hidden bg-white shadow-xs divide-y divide-slate-100">
      {logs.map((log) => (
        <div key={log.id} className="p-4 hover:bg-slate-50/60 transition-colors">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-start gap-3">
              <div className="mt-1 w-2 h-2 rounded-full bg-brand-500 flex-shrink-0" />
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span
                    className={`px-2 py-0.5 rounded-md text-[11px] font-medium border uppercase tracking-wider ${getActionBadge(
                      log.action
                    )}`}
                  >
                    {log.action.replace(/_/g, ' ')}
                  </span>
                  {log.cheque_id && (
                    <span className="text-[11px] font-mono text-slate-400">
                      Cheque #{log.cheque_id}
                    </span>
                  )}
                </div>
                {log.details && (
                  <p className="text-xs text-slate-700 font-medium leading-relaxed">
                    {log.details}
                  </p>
                )}
              </div>
            </div>

            <div className="flex flex-col items-end text-[11px] text-slate-400 font-mono flex-shrink-0">
              <div className="flex items-center gap-1">
                <Clock className="w-3 h-3 text-slate-400" />
                <span>{formatDate(log.timestamp)}</span>
              </div>
              <div className="flex items-center gap-1 mt-0.5 text-slate-500">
                <User className="w-3 h-3 text-slate-400" />
                <span>{log.user_id || 'system_service'}</span>
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
};

export default AuditLogViewer;

