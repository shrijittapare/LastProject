import React from 'react';
import { FileText, Clock, CheckCircle, XCircle, AlertCircle } from 'lucide-react';

const ChequeList = ({ cheques, onSelectCheque, selectedId }) => {
  const getStatusIcon = (status) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="h-4 w-4 text-success" />;
      case 'failed':
        return <XCircle className="h-4 w-4 text-danger" />;
      case 'processing':
        return <Clock className="h-4 w-4 text-warning" />;
      default:
        return <AlertCircle className="h-4 w-4 text-gray-400" />;
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'completed':
        return 'bg-green-100 text-green-800';
      case 'failed':
        return 'bg-red-100 text-red-800';
      case 'processing':
        return 'bg-yellow-100 text-yellow-800';
      default:
        return 'bg-gray-100 text-gray-800';
    }
  };

  const formatDate = (dateString) => {
    const date = new Date(dateString);
    return date.toLocaleString();
  };

  if (!cheques || cheques.length === 0) {
    return (
      <div className="text-center py-12 text-gray-500">
        <FileText className="h-12 w-12 mx-auto mb-4 text-gray-300" />
        <p>No cheques uploaded yet</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {cheques.map((cheque) => (
        <div
          key={cheque.id}
          onClick={() => onSelectCheque(cheque.id)}
          className={`p-4 rounded-lg border cursor-pointer transition-all ${
            selectedId === cheque.id
              ? 'border-primary bg-blue-50 shadow-md'
              : 'border-gray-200 hover:border-primary hover:shadow-sm'
          }`}
        >
          <div className="flex items-start justify-between">
            <div className="flex items-start gap-3 flex-1">
              <FileText className="h-5 w-5 text-gray-400 mt-0.5" />
              <div className="flex-1 min-w-0">
                <p className="font-medium text-gray-800 truncate">
                  {cheque.filename}
                </p>
                <p className="text-xs text-gray-500 mt-1">
                  {formatDate(cheque.upload_date)}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span
                className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(
                  cheque.status
                )}`}
              >
                {cheque.status}
              </span>
              {getStatusIcon(cheque.status)}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
};

export default ChequeList;
