import React, { useState, useEffect } from 'react';
import {
  LayoutDashboard,
  UploadCloud,
  FileCheck2,
  History,
  RefreshCw,
  ShieldCheck,
  Play,
  Users,
  LogOut,
  Lock,
} from 'lucide-react';
import Dashboard from './components/Dashboard';
import ChequeUploader from './components/ChequeUploader';
import ChequeViewer from './components/ChequeViewer';
import ChequeList from './components/ChequeList';
import AuditLogViewer from './components/AuditLogViewer';
import CustomerManagement from './components/CustomerManagement';
import LoginPage from './components/LoginPage';
import { useAuth } from './context/AuthContext';
import { chequeAPI, auditAPI } from './services/api';

// Role → badge colours
const ROLE_BADGE = {
  teller:     'bg-blue-100 text-blue-700 border-blue-200',
  supervisor: 'bg-violet-100 text-violet-700 border-violet-200',
  auditor:    'bg-amber-100 text-amber-700 border-amber-200',
  admin:      'bg-rose-100 text-rose-700 border-rose-200',
};

function App() {
  const { isAuthenticated, name, role, username, logout, hasRole } = useAuth();

  const [activeTab, setActiveTab] = useState('dashboard');
  const [cheques, setCheques] = useState([]);
  const [selectedCheque, setSelectedCheque] = useState(null);
  const [chequeDetails, setChequeDetails] = useState(null);
  const [auditLogs, setAuditLogs] = useState([]);
  const [analyzing, setAnalyzing] = useState(false);
  const [loading, setLoading] = useState(false);
  const [dashboardStats, setDashboardStats] = useState(null);
  const [loadingStats, setLoadingStats] = useState(false);

  // ─── Auth gate ──────────────────────────────────────────────────────────────
  if (!isAuthenticated) {
    return <LoginPage />;
  }

  // ─── Data loaders ───────────────────────────────────────────────────────────
  // eslint-disable-next-line react-hooks/rules-of-hooks
  useEffect(() => {
    loadDashboardStats();
    loadCheques();
    // Only auditors/admins may load audit logs
    if (hasRole('auditor', 'admin')) loadAuditLogs();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadDashboardStats = async () => {
    setLoadingStats(true);
    try {
      const data = await chequeAPI.getDashboardStats();
      setDashboardStats(data);
    } catch (error) {
      console.error('Failed to load dashboard stats:', error);
    } finally {
      setLoadingStats(false);
    }
  };

  const loadCheques = async () => {
    setLoading(true);
    try {
      const data = await chequeAPI.getCheques();
      setCheques(data);
    } catch (error) {
      console.error('Failed to load cheques:', error);
    } finally {
      setLoading(false);
    }
  };

  const loadAuditLogs = async () => {
    try {
      const data = await auditAPI.getAuditLogs();
      setAuditLogs(data);
    } catch (error) {
      console.error('Failed to load audit logs:', error);
    }
  };

  const handleUploadSuccess = async (cheque) => {
    setChequeDetails(null);
    setSelectedCheque(cheque);
    setActiveTab('view');
    loadCheques();
    loadDashboardStats();
    if (cheque?.id) {
      await handleSelectCheque(cheque.id);
    }
  };

  const handleSelectCheque = async (id) => {
    if (id === null) {
      setActiveTab('upload');
      setSelectedCheque(null);
      setChequeDetails(null);
      return;
    }
    setActiveTab('view');
    setLoading(true);
    setChequeDetails(null);
    try {
      let details = await chequeAPI.getChequeDetails(id);
      if (details?.cheque && details.cheque.status === 'pending') {
        setAnalyzing(true);
        try {
          await chequeAPI.analyzeCheque(id);
          details = await chequeAPI.getChequeDetails(id);
          loadCheques();
          loadDashboardStats();
          if (hasRole('auditor', 'admin')) loadAuditLogs();
        } catch (analysisErr) {
          console.error('Analysis execution failed:', analysisErr);
        } finally {
          setAnalyzing(false);
        }
      }
      setChequeDetails(details);
      setSelectedCheque(details?.cheque || null);
    } catch (error) {
      console.error('Failed to load cheque details:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleAnalyze = async () => {
    if (!selectedCheque) return;
    setAnalyzing(true);
    try {
      await chequeAPI.analyzeCheque(selectedCheque.id);
      const details = await chequeAPI.getChequeDetails(selectedCheque.id);
      setChequeDetails(details);
      loadCheques();
      loadDashboardStats();
      if (hasRole('auditor', 'admin')) loadAuditLogs();
    } catch (error) {
      console.error('Analysis failed:', error);
    } finally {
      setAnalyzing(false);
    }
  };

  // ─── Navigation (role-filtered) ─────────────────────────────────────────────
  const allNavItems = [
    { id: 'dashboard', label: 'Overview', icon: LayoutDashboard, roles: null },          // all
    { id: 'upload',    label: 'Scan & Ingest', icon: UploadCloud, roles: null },          // all
    { id: 'view',      label: 'Spatial Inspector', icon: FileCheck2, roles: null },       // all
    { id: 'customers', label: 'Customers', icon: Users, roles: null },                    // all
    { id: 'audit',     label: 'Audit Trail', icon: History, roles: ['auditor', 'admin'] }, // restricted
  ];

  const navItems = allNavItems.filter(
    (item) => !item.roles || hasRole(...item.roles)
  );

  const roleBadgeCls = ROLE_BADGE[role] || 'bg-slate-100 text-slate-700 border-slate-200';

  return (
    <div className="min-h-screen bg-slate-50/70 text-slate-900 flex flex-col font-sans">
      {/* Header */}
      <header className="sticky top-0 z-30 bg-white/90 backdrop-blur-md border-b border-slate-200/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          {/* Brand */}
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-slate-900 flex items-center justify-center text-white shadow-xs">
              <ShieldCheck className="w-5 h-5 text-indigo-400" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold text-slate-900 tracking-tight">ChequeShield</span>
                <span className="px-1.5 py-0.5 rounded text-[10px] font-mono font-semibold bg-slate-100 text-slate-600 border border-slate-200/60">
                  CTS-2010
                </span>
              </div>
              <p className="text-[11px] text-slate-400 hidden sm:block">AI Forensic Verification & Clearing System</p>
            </div>
          </div>

          {/* Nav tabs */}
          <div className="flex items-center gap-1 bg-slate-100/80 p-1 rounded-xl border border-slate-200/60">
            {navItems.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    isActive
                      ? 'bg-white text-slate-900 shadow-xs'
                      : 'text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <Icon className={`w-3.5 h-3.5 ${isActive ? 'text-indigo-500' : 'text-slate-400'}`} />
                  <span className="hidden md:inline">{tab.label}</span>
                </button>
              );
            })}
          </div>

          {/* User pill + logout */}
          <div className="flex items-center gap-2">
            <div className="hidden lg:flex items-center gap-2">
              <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider border ${roleBadgeCls}`}>
                {role}
              </span>
              <span className="text-xs font-medium text-slate-600 font-mono">{username || name}</span>
            </div>
            <button
              onClick={logout}
              title="Sign out"
              className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-slate-500 hover:text-rose-600 hover:bg-rose-50 border border-transparent hover:border-rose-200 transition-all"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </div>
      </header>

      {/* Main body */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 flex-1 w-full">
        <div className="flex flex-col lg:flex-row gap-6 items-start">
          {/* Sidebar */}
          <aside className="w-full lg:w-72 flex-shrink-0">
            <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs overflow-hidden">
              <div className="p-3.5 border-b border-slate-100 flex items-center justify-between">
                <div>
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800">Clearing Queue</h3>
                  <p className="text-[11px] text-slate-400 font-mono">
                    {cheques.length} {cheques.length === 1 ? 'cheque' : 'cheques'} registered
                  </p>
                </div>
                <button
                  onClick={loadCheques}
                  className="p-1.5 text-slate-400 hover:text-slate-700 hover:bg-slate-100 rounded-lg transition-colors"
                  title="Refresh Queue"
                  disabled={loading}
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
                </button>
              </div>
              <div className="p-3">
                <ChequeList
                  cheques={cheques}
                  onSelectCheque={handleSelectCheque}
                  selectedId={selectedCheque?.id}
                />
              </div>
            </div>
          </aside>

          {/* Main content */}
          <main className="flex-1 w-full min-w-0">
            {activeTab === 'dashboard' && (
              <Dashboard
                stats={dashboardStats}
                loading={loadingStats}
                onRefresh={loadDashboardStats}
                onSelectCheque={handleSelectCheque}
              />
            )}

            {activeTab === 'upload' && (
              <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs p-6">
                <div className="mb-5 pb-4 border-b border-slate-100">
                  <h2 className="text-base font-bold text-slate-900">Ingest & Scan Cheque</h2>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Upload CTS-2010 cheque scans for automatic field extraction, CAR/LAR verification, and tampering detection.
                  </p>
                </div>
                <ChequeUploader onUploadSuccess={handleUploadSuccess} />
              </div>
            )}

            {activeTab === 'view' && (
              <div className="space-y-4">
                {selectedCheque ? (
                  <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs p-4 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <h2 className="text-sm font-bold text-slate-900">{selectedCheque.filename}</h2>
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${
                          selectedCheque.status === 'completed'
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60'
                            : selectedCheque.status === 'failed'
                            ? 'bg-rose-50 text-rose-700 border border-rose-200/60'
                            : 'bg-amber-50 text-amber-700 border border-amber-200/60'
                        }`}>
                          {selectedCheque.status}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-400 font-mono mt-0.5">
                        Uploaded {new Date(selectedCheque.upload_date).toLocaleString()}
                      </p>
                    </div>
                    <button
                      onClick={handleAnalyze}
                      disabled={analyzing}
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold text-white bg-slate-900 hover:bg-slate-800 rounded-lg shadow-xs disabled:opacity-50 transition-colors"
                    >
                      {analyzing ? (
                        <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <Play className="w-3.5 h-3.5 text-emerald-400" />
                      )}
                      <span>{analyzing ? 'Analyzing Pipeline…' : 'Run Forensic Pipeline'}</span>
                    </button>
                  </div>
                ) : (
                  <div className="bg-white rounded-2xl border border-dashed border-slate-200 p-12 text-center">
                    <FileCheck2 className="w-10 h-10 mx-auto mb-2 text-slate-300" />
                    <h3 className="text-sm font-semibold text-slate-700">No Cheque Selected</h3>
                    <p className="text-xs text-slate-400 mt-1 max-w-sm mx-auto">
                      Choose an existing cheque from the sidebar queue or upload a new scan.
                    </p>
                    <button
                      onClick={() => setActiveTab('upload')}
                      className="mt-4 px-4 py-2 bg-slate-900 hover:bg-slate-800 text-white font-semibold text-xs rounded-lg transition-colors"
                    >
                      Go to Upload
                    </button>
                  </div>
                )}

                {selectedCheque && (
                  <ChequeViewer
                    key={selectedCheque.id}
                    cheque={selectedCheque}
                    ocrResult={chequeDetails?.ocr_result}
                    fraudAnalysis={chequeDetails?.fraud_analysis}
                    onUpdate={() => {
                      handleSelectCheque(selectedCheque.id);
                      loadCheques();
                      loadDashboardStats();
                      if (hasRole('auditor', 'admin')) loadAuditLogs();
                    }}
                  />
                )}
              </div>
            )}

            {activeTab === 'customers' && <CustomerManagement />}

            {activeTab === 'audit' && (
              hasRole('auditor', 'admin') ? (
                <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs p-6">
                  <div className="flex items-center justify-between pb-4 border-b border-slate-100 mb-5">
                    <div>
                      <h2 className="text-base font-bold text-slate-900">Audit Trail & System Events</h2>
                      <p className="text-xs text-slate-400 mt-0.5">
                        Immutable SHA-256 hash chain of pipeline executions, OCR parsing, and auditor decisions.
                      </p>
                    </div>
                    <button
                      onClick={loadAuditLogs}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-slate-700 bg-slate-50 hover:bg-slate-100 border border-slate-200 rounded-lg transition-colors"
                    >
                      <RefreshCw className="w-3.5 h-3.5 text-slate-400" />
                      Refresh
                    </button>
                  </div>
                  <AuditLogViewer logs={auditLogs} />
                </div>
              ) : (
                <div className="bg-white rounded-2xl border border-dashed border-slate-200 p-16 text-center">
                  <Lock className="w-10 h-10 mx-auto mb-3 text-slate-300" />
                  <h3 className="text-sm font-semibold text-slate-700">Access Restricted</h3>
                  <p className="text-xs text-slate-400 mt-1">
                    Audit Trail is only accessible to <strong>auditor</strong> and <strong>admin</strong> roles.
                  </p>
                </div>
              )
            )}
          </main>
        </div>
      </div>
    </div>
  );
}

export default App;
