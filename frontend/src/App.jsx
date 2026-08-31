import React, { useState, useEffect } from 'react';
import { 
  LayoutDashboard, 
  Upload, 
  FileText, 
  History, 
  RefreshCw,
  Shield,
  Play
  // AlertCircle 
} from 'lucide-react';
import Dashboard from './components/Dashboard';
import ChequeUploader from './components/ChequeUploader';
import ChequeViewer from './components/ChequeViewer';
import ChequeList from './components/ChequeList';
import AuditLogViewer from './components/AuditLogViewer';
import { chequeAPI, auditAPI } from './services/api';

function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [cheques, setCheques] = useState([]);
  const [selectedCheque, setSelectedCheque] = useState(null);
  const [chequeDetails, setChequeDetails] = useState(null);
  const [auditLogs, setAuditLogs] = useState([]);
  const [analyzing, setAnalyzing] = useState(false);
  const [loading, setLoading] = useState(false);
  const [dashboardStats, setDashboardStats] = useState(null);
  const [loadingStats, setLoadingStats] = useState(false);

  useEffect(() => {
    loadDashboardStats();
    loadCheques();
    loadAuditLogs();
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

  const handleUploadSuccess = (cheque) => {
    loadCheques();
    loadDashboardStats();
    setSelectedCheque(cheque);
    setActiveTab('view');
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
    try {
      const details = await chequeAPI.getChequeDetails(id);
      setChequeDetails(details);
      setSelectedCheque(details.cheque);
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
      // Reload details
      const details = await chequeAPI.getChequeDetails(selectedCheque.id);
      setChequeDetails(details);
      loadCheques();
      loadDashboardStats();
      loadAuditLogs();
    } catch (error) {
      console.error('Analysis failed:', error);
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-100">
      {/* Header */}
      <header className="bg-white shadow-sm border-b">
        <div className="max-w-7xl mx-auto px-4 py-4">
          <div className="flex items-center gap-3">
            <Shield className="h-8 w-8 text-primary" />
            <div>
              <h1 className="text-xl font-bold text-gray-800">
                Cheque Fraud Detection
              </h1>
              <p className="text-sm text-gray-500">
                AI-powered cheque analysis system
              </p>
            </div>
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-4 py-6">
        <div className="flex gap-6">
          {/* Sidebar */}
          <aside className="w-80 flex-shrink-0">
            <div className="bg-white rounded-lg shadow-md overflow-hidden">
              {/* Navigation */}
              <nav className="border-b">
                <button
                  onClick={() => setActiveTab('dashboard')}
                  className={`w-full flex items-center gap-3 px-4 py-3 text-left transition-colors ${
                    activeTab === 'dashboard'
                      ? 'bg-blue-50 text-primary border-l-4 border-primary'
                      : 'text-gray-700 hover:bg-gray-50'
                  }`}
                >
                  <LayoutDashboard className="h-5 w-5" />
                  <span className="font-medium">Dashboard</span>
                </button>
                <button
                  onClick={() => setActiveTab('upload')}
                  className={`w-full flex items-center gap-3 px-4 py-3 text-left transition-colors ${
                    activeTab === 'upload'
                      ? 'bg-blue-50 text-primary border-l-4 border-primary'
                      : 'text-gray-700 hover:bg-gray-50'
                  }`}
                >
                  <Upload className="h-5 w-5" />
                  <span className="font-medium">Upload</span>
                </button>
                <button
                  onClick={() => setActiveTab('view')}
                  className={`w-full flex items-center gap-3 px-4 py-3 text-left transition-colors ${
                    activeTab === 'view'
                      ? 'bg-blue-50 text-primary border-l-4 border-primary'
                      : 'text-gray-700 hover:bg-gray-50'
                  }`}
                >
                  <FileText className="h-5 w-5" />
                  <span className="font-medium">View Cheques</span>
                </button>
                <button
                  onClick={() => setActiveTab('audit')}
                  className={`w-full flex items-center gap-3 px-4 py-3 text-left transition-colors ${
                    activeTab === 'audit'
                      ? 'bg-blue-50 text-primary border-l-4 border-primary'
                      : 'text-gray-700 hover:bg-gray-50'
                  }`}
                >
                  <History className="h-5 w-5" />
                  <span className="font-medium">Audit Logs</span>
                </button>
              </nav>

              {/* Cheque List */}
              <div className="p-4 border-b">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="font-semibold text-gray-800">Recent Cheques</h2>
                  <button
                    onClick={loadCheques}
                    className="p-1 hover:bg-gray-100 rounded"
                    disabled={loading}
                  >
                    <RefreshCw
                      className={`h-4 w-4 text-gray-500 ${
                        loading ? 'animate-spin' : ''
                      }`}
                    />
                  </button>
                </div>
                <ChequeList
                  cheques={cheques}
                  onSelectCheque={handleSelectCheque}
                  selectedId={selectedCheque?.id}
                />
              </div>
            </div>
          </aside>

          {/* Main Content */}
          <main className="flex-1">
            {activeTab === 'dashboard' && (
              <Dashboard 
                stats={dashboardStats} 
                loading={loadingStats} 
                onRefresh={loadDashboardStats} 
                onSelectCheque={handleSelectCheque}
              />
            )}

            {activeTab === 'upload' && (
              <div className="bg-white rounded-lg shadow-md p-6">
                <h2 className="text-xl font-semibold text-gray-800 mb-6">
                  Upload Cheque Image
                </h2>
                <ChequeUploader onUploadSuccess={handleUploadSuccess} />
              </div>
            )}

            {activeTab === 'view' && (
              <div className="space-y-4">
                {/* Action Bar */}
                {selectedCheque && (
                  <div className="bg-white rounded-lg shadow-md p-4 flex items-center justify-between">
                    <div>
                      <h2 className="text-lg font-semibold text-gray-800">
                        {selectedCheque.filename}
                      </h2>
                      <p className="text-sm text-gray-500">
                        Status: {selectedCheque.status}
                      </p>
                    </div>
                    {selectedCheque.status === 'pending' && (
                      <button
                        onClick={handleAnalyze}
                        disabled={analyzing}
                        className="flex items-center gap-2 px-4 py-2 bg-primary text-white rounded-lg hover:bg-blue-600 disabled:opacity-50 transition-colors"
                      >
                        <Play className="h-4 w-4" />
                        {analyzing ? 'Analyzing...' : 'Analyze Cheque'}
                      </button>
                    )}
                  </div>
                )}

                {/* Cheque Viewer */}
                {selectedCheque ? (
                  <ChequeViewer
                    cheque={selectedCheque}
                    ocrResult={chequeDetails?.ocr_result}
                    fraudAnalysis={chequeDetails?.fraud_analysis}
                    onUpdate={() => {
                      handleSelectCheque(selectedCheque.id);
                      loadCheques();
                      loadDashboardStats();
                      loadAuditLogs();
                    }}
                  />
                ) : (
                  <div className="bg-white rounded-lg shadow-md p-12 text-center text-gray-500">
                    <FileText className="h-16 w-16 mx-auto mb-4 text-gray-300" />
                    <p className="text-lg">Select a cheque to view details</p>
                  </div>
                )}
              </div>
            )}

            {activeTab === 'audit' && (
              <div className="bg-white rounded-lg shadow-md p-6">
                <div className="flex items-center justify-between mb-6">
                  <h2 className="text-xl font-semibold text-gray-800">
                    Audit Logs
                  </h2>
                  <button
                    onClick={loadAuditLogs}
                    className="flex items-center gap-2 px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                  >
                    <RefreshCw className="h-4 w-4" />
                    Refresh
                  </button>
                </div>
                <AuditLogViewer logs={auditLogs} />
              </div>
            )}
          </main>
        </div>
      </div>
    </div>
  );
}

export default App;
