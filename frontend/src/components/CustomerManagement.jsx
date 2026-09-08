import React, { useState, useEffect, useRef } from 'react';
import { 
  Users, 
  UserPlus, 
  Search, 
  CheckCircle2, 
  XCircle, 
  FileText, 
  Upload, 
  Trash2, 
  RefreshCw, 
  Image as ImageIcon,
  AlertCircle,
  CreditCard,
  Building2,
  Calendar,
  X
} from 'lucide-react';
import { customerAPI } from '../services/api';

const CustomerManagement = () => {
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [previewSignature, setPreviewSignature] = useState(null);

  // Form fields
  const [accountNumber, setAccountNumber] = useState('');
  const [name, setName] = useState('');
  const [chequebookIssued, setChequebookIssued] = useState(true);
  const [signatureFile, setSignatureFile] = useState(null);

  // Selected customer for full signature viewing
  const [viewingCustomer, setViewingCustomer] = useState(null);

  const fileInputRef = useRef(null);

  useEffect(() => {
    fetchCustomers();
  }, []);

  const fetchCustomers = async (query = '') => {
    setLoading(true);
    setErrorMsg('');
    try {
      const data = await customerAPI.getCustomers(query);
      setCustomers(data);
    } catch (err) {
      console.error('Failed to fetch customers:', err);
      setErrorMsg('Failed to load customers from server');
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = (e) => {
    e.preventDefault();
    fetchCustomers(searchQuery);
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      setSignatureFile(file);
      const reader = new FileReader();
      reader.onloadend = () => {
        setPreviewSignature(reader.result);
      };
      reader.readAsDataURL(file);
    }
  };

  const resetForm = () => {
    setAccountNumber('');
    setName('');
    setChequebookIssued(true);
    setSignatureFile(null);
    setPreviewSignature(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
    setErrorMsg('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!accountNumber.trim() || !name.trim()) {
      setErrorMsg('Please enter both Account Number and Full Name.');
      return;
    }

    setSubmitting(true);
    setErrorMsg('');

    try {
      const formData = new FormData();
      formData.append('account_number', accountNumber.trim());
      formData.append('name', name.trim());
      formData.append('chequebook_issued', chequebookIssued ? 'true' : 'false');
      if (signatureFile) {
        formData.append('signature', signatureFile);
      }

      await customerAPI.createCustomer(formData);
      setSuccessMsg(`Customer "${name}" registered successfully!`);
      setTimeout(() => setSuccessMsg(''), 4000);
      resetForm();
      setIsModalOpen(false);
      fetchCustomers();
    } catch (err) {
      console.error('Customer registration error:', err);
      const detail = err.response?.data?.detail || 'Failed to register customer';
      setErrorMsg(detail);
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleChequebook = async (customer) => {
    try {
      const updatedStatus = !customer.chequebook_issued;
      const formData = new FormData();
      formData.append('chequebook_issued', updatedStatus ? 'true' : 'false');
      await customerAPI.updateCustomer(customer.id, formData);
      setCustomers(prev =>
        prev.map(c => c.id === customer.id ? { ...c, chequebook_issued: updatedStatus } : c)
      );
    } catch (err) {
      console.error('Failed to toggle chequebook status:', err);
      alert('Could not update chequebook status');
    }
  };

  const handleDelete = async (id, custName) => {
    if (!window.confirm(`Are you sure you want to delete customer "${custName}"?`)) return;
    try {
      await customerAPI.deleteCustomer(id);
      setCustomers(prev => prev.filter(c => c.id !== id));
      setSuccessMsg(`Customer "${custName}" removed.`);
      setTimeout(() => setSuccessMsg(''), 3000);
    } catch (err) {
      console.error('Failed to delete customer:', err);
      alert('Could not delete customer');
    }
  };

  return (
    <div className="space-y-6">
      {/* Header Banner & Action Bar */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs p-5 sm:p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="w-11 h-11 rounded-xl bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600 shadow-2xs">
              <Users className="w-6 h-6" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900 tracking-tight">
                Customer & Specimen Registry
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Centralized account holder registry, chequebook issuance status, and official specimen signatures.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 self-start sm:self-auto">
            <button
              onClick={() => fetchCustomers(searchQuery)}
              disabled={loading}
              className="px-3 py-2 text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200/80 rounded-xl transition-colors flex items-center gap-1.5"
              title="Refresh Customers"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span className="hidden sm:inline">Refresh</span>
            </button>
            <button
              onClick={() => { resetForm(); setIsModalOpen(true); }}
              className="px-4 py-2 text-xs font-semibold text-white bg-indigo-600 hover:bg-indigo-700 rounded-xl shadow-xs transition-all flex items-center gap-1.5"
            >
              <UserPlus className="w-4 h-4" />
              <span>Register Customer</span>
            </button>
          </div>
        </div>

        {/* Search Bar & Feedback Notifications */}
        <div className="mt-5 pt-4 border-t border-slate-100 flex flex-col md:flex-row items-center justify-between gap-3">
          <form onSubmit={handleSearch} className="w-full md:w-96 relative">
            <input
              type="text"
              placeholder="Search by name or account number..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all"
            />
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5 pointer-events-none" />
          </form>

          {successMsg && (
            <div className="w-full md:w-auto flex items-center gap-2 px-3 py-1.5 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-xl text-xs font-medium animate-fadeIn">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              <span>{successMsg}</span>
            </div>
          )}
        </div>
      </div>

      {/* Customer Registry Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
        <div className="p-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-700">
              Registered Account Holders
            </span>
            <span className="px-2 py-0.5 rounded-full text-[11px] font-mono font-semibold bg-indigo-50 text-indigo-700 border border-indigo-100">
              {customers.length} total
            </span>
          </div>
        </div>

        {loading ? (
          <div className="py-16 text-center text-slate-400 text-xs flex flex-col items-center gap-2">
            <RefreshCw className="w-6 h-6 animate-spin text-indigo-500" />
            <span>Loading customer records...</span>
          </div>
        ) : customers.length === 0 ? (
          <div className="py-16 text-center text-slate-400 text-xs flex flex-col items-center gap-3">
            <div className="w-12 h-12 rounded-full bg-slate-100 flex items-center justify-center text-slate-400">
              <Users className="w-6 h-6" />
            </div>
            <div>
              <p className="font-semibold text-slate-700 text-sm">No customers found</p>
              <p className="text-slate-400 mt-0.5">
                {searchQuery ? 'No match for your search criteria.' : 'Click "Register Customer" to add your first account holder.'}
              </p>
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/60 text-slate-500 font-semibold tracking-wider uppercase text-[11px]">
                  <th className="py-3 px-4">Account Holder</th>
                  <th className="py-3 px-4">Account Number</th>
                  <th className="py-3 px-4">Chequebook Status</th>
                  <th className="py-3 px-4">Specimen Signature</th>
                  <th className="py-3 px-4">Registered Date</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-medium">
                {customers.map((customer) => (
                  <tr key={customer.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-2.5">
                        <div className="w-8 h-8 rounded-full bg-slate-100 text-slate-700 font-bold flex items-center justify-center text-xs border border-slate-200">
                          {customer.name.charAt(0).toUpperCase()}
                        </div>
                        <div>
                          <div className="font-bold text-slate-900">{customer.name}</div>
                          <div className="text-[11px] text-slate-400">Customer #{customer.id}</div>
                        </div>
                      </div>
                    </td>

                    <td className="py-3.5 px-4 font-mono font-semibold text-slate-700">
                      {customer.account_number}
                    </td>

                    <td className="py-3.5 px-4">
                      <button
                        onClick={() => handleToggleChequebook(customer)}
                        className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold transition-all ${
                          customer.chequebook_issued
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/80 hover:bg-emerald-100'
                            : 'bg-rose-50 text-rose-700 border border-rose-200/80 hover:bg-rose-100'
                        }`}
                        title="Click to toggle status"
                      >
                        {customer.chequebook_issued ? (
                          <>
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                            <span>Issued</span>
                          </>
                        ) : (
                          <>
                            <XCircle className="w-3.5 h-3.5 text-rose-500" />
                            <span>Not Issued</span>
                          </>
                        )}
                      </button>
                    </td>

                    <td className="py-3.5 px-4">
                      {customer.signature_path ? (
                        <div 
                          onClick={() => setViewingCustomer(customer)}
                          className="cursor-pointer group flex items-center gap-2 bg-slate-50 hover:bg-slate-100 p-1.5 rounded-lg border border-slate-200 w-fit transition-all"
                          title="Click to view specimen signature"
                        >
                          <img
                            src={`http://localhost:5000/${customer.signature_path}`}
                            alt="Signature"
                            className="w-14 h-7 object-contain bg-white rounded border border-slate-200"
                            onError={(e) => { e.target.style.display = 'none'; }}
                          />
                          <span className="text-[10px] text-indigo-600 font-semibold group-hover:underline">
                            View
                          </span>
                        </div>
                      ) : (
                        <span className="text-slate-400 italic text-[11px]">No specimen</span>
                      )}
                    </td>

                    <td className="py-3.5 px-4 text-slate-500 font-mono text-[11px]">
                      {customer.created_at ? new Date(customer.created_at).toLocaleDateString() : '—'}
                    </td>

                    <td className="py-3.5 px-4 text-right">
                      <button
                        onClick={() => handleDelete(customer.id, customer.name)}
                        className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors"
                        title="Delete Customer"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Registration Modal Dialog */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs animate-fadeIn">
          <div className="bg-white w-full max-w-lg rounded-2xl shadow-xl border border-slate-200 overflow-hidden animate-scaleIn">
            <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
                  <UserPlus className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">Register New Customer</h3>
                  <p className="text-[11px] text-slate-500">Record customer credentials and baseline specimen</p>
                </div>
              </div>
              <button
                onClick={() => setIsModalOpen(false)}
                className="p-1.5 text-slate-400 hover:text-slate-700 rounded-lg hover:bg-slate-100 transition-colors"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="p-6 space-y-4">
              {errorMsg && (
                <div className="flex items-center gap-2 p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl text-xs">
                  <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
                  <span>{errorMsg}</span>
                </div>
              )}

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  Full Customer Name *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Rahul Sharma"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full px-3.5 py-2 text-xs font-medium bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all text-slate-800"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  Bank Account Number *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. 1029384756 or 00123456789"
                  value={accountNumber}
                  onChange={(e) => setAccountNumber(e.target.value)}
                  className="w-full px-3.5 py-2 text-xs font-mono font-medium bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all text-slate-800"
                />
              </div>

              {/* Chequebook Issued Toggle */}
              <div className="flex items-center justify-between p-3.5 rounded-xl border border-slate-200 bg-slate-50/50">
                <div>
                  <div className="text-xs font-bold text-slate-800">Chequebook Issued?</div>
                  <div className="text-[11px] text-slate-500">
                    If set to No, any cheque presented under this account will be automatically flagged as high-risk fraud.
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setChequebookIssued(!chequebookIssued)}
                  className={`w-11 h-6 flex items-center rounded-full p-1 transition-colors ${
                    chequebookIssued ? 'bg-indigo-600' : 'bg-slate-300'
                  }`}
                >
                  <div
                    className={`bg-white w-4 h-4 rounded-full shadow-md transform transition-transform ${
                      chequebookIssued ? 'translate-x-5' : 'translate-x-0'
                    }`}
                  />
                </button>
              </div>

              {/* Specimen Signature File Upload */}
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  Specimen Signature Scan (PNG/JPG)
                </label>
                <div className="mt-1 flex justify-center px-4 pt-4 pb-4 border-2 border-slate-200 border-dashed rounded-xl hover:border-indigo-400 bg-slate-50/40 transition-colors">
                  <div className="space-y-2 text-center">
                    {previewSignature ? (
                      <div className="flex flex-col items-center gap-2">
                        <img
                          src={previewSignature}
                          alt="Signature Preview"
                          className="h-16 object-contain border border-slate-200 rounded-lg p-1 bg-white"
                        />
                        <button
                          type="button"
                          onClick={() => {
                            setSignatureFile(null);
                            setPreviewSignature(null);
                            if (fileInputRef.current) fileInputRef.current.value = '';
                          }}
                          className="text-[11px] text-rose-600 hover:underline font-semibold"
                        >
                          Remove Image
                        </button>
                      </div>
                    ) : (
                      <>
                        <Upload className="mx-auto h-7 w-7 text-slate-400" />
                        <div className="text-xs text-slate-600">
                          <label className="relative cursor-pointer text-indigo-600 hover:text-indigo-500 font-bold focus-within:outline-none">
                            <span>Upload signature scan</span>
                            <input
                              ref={fileInputRef}
                              type="file"
                              accept="image/*"
                              className="sr-only"
                              onChange={handleFileChange}
                            />
                          </label>
                          <span className="text-slate-400"> or drag and drop</span>
                        </div>
                        <p className="text-[10px] text-slate-400">
                          Clear signature on white background recommended
                        </p>
                      </>
                    )}
                  </div>
                </div>
              </div>

              <div className="pt-3 border-t border-slate-100 flex items-center justify-end gap-2.5">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-xl transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-5 py-2 text-xs font-semibold text-white bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 rounded-xl shadow-xs transition-all flex items-center gap-1.5"
                >
                  {submitting ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      <span>Saving...</span>
                    </>
                  ) : (
                    <span>Save Customer</span>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Signature Zoom Viewer Modal */}
      {viewingCustomer && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs animate-fadeIn">
          <div className="bg-white w-full max-w-md rounded-2xl shadow-xl border border-slate-200 p-5 space-y-4 animate-scaleIn">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-sm font-bold text-slate-900">{viewingCustomer.name}</h3>
                <p className="text-[11px] text-slate-400 font-mono">
                  Account: {viewingCustomer.account_number}
                </p>
              </div>
              <button
                onClick={() => setViewingCustomer(null)}
                className="p-1.5 text-slate-400 hover:text-slate-700 rounded-lg hover:bg-slate-100"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 flex items-center justify-center">
              <img
                src={`http://localhost:5000/${viewingCustomer.signature_path}`}
                alt={`Specimen Signature of ${viewingCustomer.name}`}
                className="max-h-48 object-contain rounded"
              />
            </div>

            <div className="flex justify-end">
              <button
                onClick={() => setViewingCustomer(null)}
                className="px-4 py-2 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-xl"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default CustomerManagement;
