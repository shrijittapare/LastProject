import React, { useState } from 'react';
import { FileText, Clock, CheckCircle2, AlertCircle, XCircle, Search } from 'lucide-react';

const ChequeList = ({ cheques, onSelectCheque, selectedId }) => {
  const [searchTerm, setSearchTerm] = useState('');

  const getStatusBadge = (status) => {
    switch (status) {
      case 'completed':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-emerald-50 text-emerald-700 border border-emerald-200/60">
            <CheckCircle2 className="w-3 h-3 text-emerald-600" />
            Completed
          </span>
        );
      case 'failed':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-rose-50 text-rose-700 border border-rose-200/60">
            <XCircle className="w-3 h-3 text-rose-600" />
            Failed
          </span>
        );
      case 'processing':
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-amber-50 text-amber-700 border border-amber-200/60">
            <Clock className="w-3 h-3 text-amber-600 animate-spin" />
            Processing
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-slate-100 text-slate-600 border border-slate-200/60">
            <Clock className="w-3 h-3 text-slate-400" />
            Pending
          </span>
        );
    }
  };

  const formatDate = (dateString) => {
    if (!dateString) return '';
    const date = new Date(dateString);
    return date.toLocaleDateString('en-GB', {
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const filteredCheques = (cheques || []).filter((c) => {
    const term = searchTerm.toLowerCase();
    return (
      (c.filename && c.filename.toLowerCase().includes(term)) ||
      (c.payee && c.payee.toLowerCase().includes(term)) ||
      (c.status && c.status.toLowerCase().includes(term))
    );
  });

  return (
    <div className="space-y-2.5">
      {/* Search Input */}
      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-slate-400" />
        <input
          type="text"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          placeholder="Filter queue by name..."
          className="w-full pl-8 pr-3 py-1.5 bg-slate-50 hover:bg-slate-100/70 focus:bg-white text-xs border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-brand-500 focus:border-brand-500 transition-colors text-slate-700 placeholder-slate-400"
        />
      </div>

      {filteredCheques.length === 0 ? (
        <div className="text-center py-8 px-4 rounded-xl border border-dashed border-slate-200 bg-slate-50/50">
          <FileText className="w-7 h-7 mx-auto mb-2 text-slate-300" />
          <p className="text-xs font-medium text-slate-500">
            {cheques && cheques.length > 0 ? 'No matching cheques' : 'No cheques in queue'}
          </p>
        </div>
      ) : (
        <div className="space-y-1.5 max-h-[360px] overflow-y-auto pr-0.5">
          {filteredCheques.map((cheque) => {
            const isSelected = selectedId === cheque.id;
            return (
              <div
                key={cheque.id}
                onClick={() => onSelectCheque(cheque.id)}
                className={`group relative p-2.5 rounded-xl border transition-all cursor-pointer text-left ${
                  isSelected
                    ? 'bg-brand-50/60 border-brand-500/40 shadow-xs'
                    : 'bg-white hover:bg-slate-50/80 border-slate-200/80 hover:border-slate-300'
                }`}
              >
                {/* Left accent indicator for selected item */}
                {isSelected && (
                  <div className="absolute left-0 top-2 bottom-2 w-1 bg-brand-600 rounded-r-full" />
                )}

                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0 flex-1 pl-1">
                    <p
                      className={`text-xs font-semibold truncate ${
                        isSelected ? 'text-brand-900' : 'text-slate-800 group-hover:text-slate-900'
                      }`}
                      title={cheque.filename}
                    >
                      {cheque.filename}
                    </p>
                    <p className="text-[11px] text-slate-400 mt-0.5 flex items-center gap-1 font-mono">
                      <span>#{cheque.id}</span>
                      <span>•</span>
                      <span>{formatDate(cheque.upload_date)}</span>
                    </p>
                  </div>
                  <div className="flex-shrink-0">
                    {getStatusBadge(cheque.status)}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default ChequeList;

