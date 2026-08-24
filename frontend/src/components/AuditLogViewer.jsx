import React from 'react';
import { History, Clock, User, FileText } from 'lucide-react';

const AuditLogViewer = ({ logs }) => {
  const formatDate = (dateString) => {
    const date = new Date(dateString);
    return date.toLocaleString();
  };

  const getActionColor = (action) => {
    switch (action) {
      case 'upload_cheque':
        return 'bg-blue-100 text-blue-800';
      case 'analyze_cheque':
        return 'bg-yellow-100 text-yellow-800';
      case 'analysis_complete':
        return 'bg-green-100 text-green-800';
      case 'analysis_failed':
        return 'bg-red-100 text-red-800';
      default:
        return 'bg-gray-100 text-gray-800';
    }
  };

  if (!logs || logs.length === 0) {
    return (
      <div className="text-center py-12 text-gray-500">
        <History className="h-12 w-12 mx-auto mb-4 text-gray-300" />
        <p>No audit logs available</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {logs.map((log) => (
        <div key={log.id} className="p-4 bg-white rounded-lg border border-gray-200">
          <div className="flex items-start gap-3">
            <div className="mt-1">
              <History className="h-4 w-4 text-gray-400" />
            </div>
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-2">
                <span
                  className={`px-2 py-0.5 rounded text-xs font-medium ${getActionColor(
                    log.action
                  )}`}
                >
                  {log.action.replace(/_/g, ' ')}
                </span>
              </div>
              {log.details && (
                <p className="text-sm text-gray-700 mb-2">{log.details}</p>
              )}
              <div className="flex items-center gap-4 text-xs text-gray-500">
                <div className="flex items-center gap-1">
                  <Clock className="h-3 w-3" />
                  <span>{formatDate(log.timestamp)}</span>
                </div>
                <div className="flex items-center gap-1">
                  <User className="h-3 w-3" />
                  <span>{log.user_id}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
};

export default AuditLogViewer;
