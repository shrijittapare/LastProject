import React, { useState } from 'react';
import { History, Clock, User, CheckCircle2, AlertTriangle, ShieldCheck, ShieldX, Loader2 } from 'lucide-react';
import { auditAPI } from '../services/api';

const AuditLogViewer = ({ logs }) => {
  const [chainStatus, setChainStatus] = useState(null); // null | { valid, message, checked_links }
  const [verifying, setVerifying] = useState(false);

  const formatDate = (dateString) => {
    if (!dateString) return '';
    const date = new Date(dateString);
    return date.toLocaleDateString('en-GB', {
      day: '2-digit', month: 'short', year: 'numeric',
      hour: '2-digit', minute: '2-digit', second: '2-digit',
    });
  };

  const getActionBadge = (action) => {
    switch (action) {
      case 'upload_cheque':      return 'bg-blue-50 text-blue-700 border-blue-200/60';
      case 'analyze_cheque':     return 'bg-amber-50 text-amber-700 border-amber-200/60';
      case 'analysis_complete':  return 'bg-emerald-50 text-emerald-700 border-emerald-200/60';
      case 'analysis_failed':    return 'bg-rose-50 text-rose-700 border-rose-200/60';
      case 'manual_review':      return 'bg-purple-50 text-purple-700 border-purple-200/60';
      case 'review_decision':    return 'bg-violet-50 text-violet-700 border-violet-200/60';
      case 'specimen_enroll':    return 'bg-teal-50 text-teal-700 border-teal-200/60';
      default:                   return 'bg-slate-50 text-slate-700 border-slate-200/60';
    }
  };

  const handleVerifyChain = async () => {
    setVerifying(true);
    setChainStatus(null);
    try {
      const result = await auditAPI.verifyChain();
      setChainStatus(result);
    } catch (err) {
      setChainStatus({ valid: false, message: 'Verification request failed. Backend unreachable.', checked_links: 0 });
    } finally {
      setVerifying(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Chain Integrity Verification Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 rounded-xl border border-slate-200/80 bg-slate-50/60">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-slate-500" />
          <div>
            <p className="text-xs font-semibold text-slate-700">SHA-256 Hash Chain Integrity</p>
            <p className="text-[10px] text-slate-400 font-mono">
              {logs?.length ?? 0} events in append-only audit ledger
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {chainStatus && (
            <div className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-semibold ${
              chainStatus.valid
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-rose-50 text-rose-700 border-rose-200'
            }`}>
              {chainStatus.valid
                ? <CheckCircle2 className="w-3.5 h-3.5" />
                : <ShieldX className="w-3.5 h-3.5" />
              }
              {chainStatus.valid ? 'Chain intact' : 'Tamper detected'}
              {chainStatus.checked_links !== undefined && (
                <span className="ml-1 opacity-60 font-mono text-[10px]">
                  ({chainStatus.checked_links} links)
                </span>
              )}
            </div>
          )}

          <button
            onClick={handleVerifyChain}
            disabled={verifying}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-slate-700 bg-white hover:bg-slate-50 border border-slate-200 rounded-lg transition-colors disabled:opacity-50"
          >
            {verifying
              ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
              : <ShieldCheck className="w-3.5 h-3.5 text-slate-400" />
            }
            {verifying ? 'Verifying…' : 'Verify Chain'}
          </button>
        </div>
      </div>

      {/* Chain verification detail */}
      {chainStatus && chainStatus.message && (
        <div className={`px-4 py-2.5 rounded-lg text-xs font-mono border ${
          chainStatus.valid
            ? 'bg-emerald-50 border-emerald-200 text-emerald-700'
            : 'bg-rose-50 border-rose-200 text-rose-700'
        }`}>
          {chainStatus.message}
        </div>
      )}

      {/* Log list */}
      {!logs || logs.length === 0 ? (
        <div className="text-center py-16 px-4 rounded-xl border border-dashed border-slate-200 bg-slate-50/40">
          <History className="w-9 h-9 mx-auto mb-2 text-slate-300" />
          <p className="text-sm font-semibold text-slate-700">No audit logs recorded</p>
          <p className="text-xs text-slate-400 mt-0.5">Events and auditor decisions will appear here</p>
        </div>
      ) : (
        <div className="relative border border-slate-200/80 rounded-xl overflow-hidden bg-white shadow-xs divide-y divide-slate-100">
          {logs.map((log) => (
            <div key={log.id} className="p-4 hover:bg-slate-50/60 transition-colors">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <div className="mt-1 w-2 h-2 rounded-full bg-indigo-500 flex-shrink-0" />
                  <div>
                    <div className="flex items-center gap-2 mb-1">
                      <span className={`px-2 py-0.5 rounded-md text-[11px] font-medium border uppercase tracking-wider ${getActionBadge(log.action)}`}>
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
                    {/* Show hash snippet if available */}
                    {log.entry_hash && (
                      <p className="text-[10px] font-mono text-slate-400 mt-0.5 truncate max-w-xs" title={log.entry_hash}>
                        #{log.entry_hash.slice(0, 16)}…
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
      )}
    </div>
  );
};

export default AuditLogViewer;
