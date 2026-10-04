import React, { useState } from 'react';
import { ShieldCheck, LogIn, Zap, Eye, EyeOff } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const DEMO_ROLES = [
  { role: 'teller', label: 'Teller', desc: 'Cheque intake & OCR', color: 'bg-blue-500', border: 'border-blue-200', text: 'text-blue-700', bg: 'bg-blue-50' },
  { role: 'supervisor', label: 'Supervisor', desc: 'Review decisions & approval', color: 'bg-violet-500', border: 'border-violet-200', text: 'text-violet-700', bg: 'bg-violet-50' },
  { role: 'auditor', label: 'Auditor', desc: 'Audit trail & compliance', color: 'bg-amber-500', border: 'border-amber-200', text: 'text-amber-700', bg: 'bg-amber-50' },
  { role: 'admin', label: 'Admin', desc: 'Full system access', color: 'bg-rose-500', border: 'border-rose-200', text: 'text-rose-700', bg: 'bg-rose-50' },
];

export default function LoginPage() {
  const { login, loginAsDemo } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const [demoLoading, setDemoLoading] = useState(null);
  const [error, setError] = useState('');

  const handleLogin = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await login(username.trim(), password);
    } catch (err) {
      const detail = err?.response?.data?.detail || 'Invalid credentials. Please try again.';
      setError(detail);
    } finally {
      setLoading(false);
    }
  };

  const handleDemo = async (role) => {
    setError('');
    setDemoLoading(role);
    try {
      await loginAsDemo(role);
    } catch (err) {
      setError('Failed to start demo session. Is the backend running?');
    } finally {
      setDemoLoading(null);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-slate-800 flex items-center justify-center p-4">
      {/* Background grid */}
      <div className="absolute inset-0 opacity-10"
        style={{ backgroundImage: 'linear-gradient(rgba(148,163,184,0.15) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.15) 1px, transparent 1px)', backgroundSize: '40px 40px' }} />

      <div className="relative z-10 w-full max-w-md">
        {/* Logo */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-indigo-600 shadow-xl shadow-indigo-900/40 mb-4">
            <ShieldCheck className="w-8 h-8 text-white" />
          </div>
          <h1 className="text-2xl font-bold text-white tracking-tight">ChequeShield</h1>
          <p className="text-sm text-slate-400 mt-1">CTS-2010 AI Forensic Verification System</p>
          <div className="mt-2 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-800 border border-slate-700">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
            <span className="text-[11px] font-mono text-slate-400">RBAC Protected · JWT HS256</span>
          </div>
        </div>

        {/* Card */}
        <div className="bg-slate-900/80 backdrop-blur-xl border border-slate-700/60 rounded-2xl shadow-2xl overflow-hidden">
          <div className="p-6">
            <h2 className="text-base font-semibold text-white mb-4">Sign in to your account</h2>

            {error && (
              <div className="mb-4 px-3 py-2.5 rounded-lg bg-rose-950/60 border border-rose-700/50 text-rose-300 text-xs font-medium">
                {error}
              </div>
            )}

            <form onSubmit={handleLogin} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-400 mb-1.5">Username</label>
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="e.g. teller_alice"
                  required
                  className="w-full px-3 py-2.5 rounded-lg bg-slate-800 border border-slate-700 text-white text-sm placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 focus:border-indigo-500 transition-all"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-400 mb-1.5">Password</label>
                <div className="relative">
                  <input
                    type={showPw ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="password123"
                    required
                    className="w-full px-3 py-2.5 pr-10 rounded-lg bg-slate-800 border border-slate-700 text-white text-sm placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 focus:border-indigo-500 transition-all"
                  />
                  <button type="button" onClick={() => setShowPw(!showPw)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300 transition-colors">
                    {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-sm font-semibold rounded-lg transition-all shadow-lg shadow-indigo-900/30"
              >
                {loading ? (
                  <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                ) : (
                  <LogIn className="w-4 h-4" />
                )}
                {loading ? 'Authenticating…' : 'Sign In'}
              </button>
            </form>
          </div>

          {/* Demo Quick Access */}
          <div className="border-t border-slate-800 p-6">
            <div className="flex items-center gap-2 mb-3">
              <Zap className="w-3.5 h-3.5 text-amber-400" />
              <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Demo Quick Access</span>
            </div>
            <div className="grid grid-cols-2 gap-2">
              {DEMO_ROLES.map(({ role, label, desc, border, text, bg }) => (
                <button
                  key={role}
                  onClick={() => handleDemo(role)}
                  disabled={demoLoading !== null}
                  className={`text-left p-3 rounded-xl border ${border} ${bg} hover:opacity-90 disabled:opacity-50 transition-all`}
                >
                  {demoLoading === role ? (
                    <div className="flex items-center gap-1.5">
                      <div className={`w-3 h-3 border-2 border-current/30 border-t-current rounded-full animate-spin ${text}`} />
                      <span className={`text-xs font-semibold ${text}`}>Loading…</span>
                    </div>
                  ) : (
                    <>
                      <span className={`text-xs font-bold ${text}`}>{label}</span>
                      <p className="text-[10px] text-slate-500 mt-0.5 leading-snug">{desc}</p>
                    </>
                  )}
                </button>
              ))}
            </div>
            <p className="mt-3 text-[10px] text-slate-600 text-center">
              Demo tokens are JWT-signed and expire after 24h
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
