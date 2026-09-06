import React, { useState } from 'react';
import { UploadCloud, FileText, AlertCircle, CheckCircle2, ArrowUpRight } from 'lucide-react';
import { chequeAPI } from '../services/api';
import ElectronFilePicker from './ElectronFilePicker';

const ChequeUploader = ({ onUploadSuccess }) => {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [dragActive, setDragActive] = useState(false);
  const [fileName, setFileName] = useState('');

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileUpload(e.dataTransfer.files[0]);
    }
  };

  const handleFileSelect = (e) => {
    if (e.target.files && e.target.files[0]) {
      handleFileUpload(e.target.files[0]);
    }
  };

  const handleFileUpload = async (file) => {
    setError(null);
    setFileName(file.name);
    
    // Validate file type
    if (!file.type.startsWith('image/')) {
      setError('Please upload a valid image file (JPG, PNG, TIFF)');
      return;
    }

    // Validate file size (10MB)
    if (file.size > 10 * 1024 * 1024) {
      setError('File size exceeds standard 10MB clearing threshold');
      return;
    }

    setUploading(true);
    try {
      const result = await chequeAPI.uploadCheque(file);
      onUploadSuccess(result);
    } catch (err) {
      setError('Failed to upload cheque. Please ensure backend service is running.');
      console.error('Upload error:', err);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="w-full space-y-4">
      {/* Electron Desktop File Picker (if running inside Electron) */}
      <ElectronFilePicker onFileSelected={handleFileUpload} />

      {/* Web-based Drag and Drop Zone */}
      <div
        className={`relative border-2 border-dashed rounded-2xl p-10 text-center transition-all duration-200 cursor-pointer ${
          dragActive
            ? 'border-brand-500 bg-brand-50/50 scale-[1.005]'
            : 'border-slate-200 bg-slate-50/50 hover:bg-slate-50 hover:border-slate-300'
        }`}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
      >
        <input
          type="file"
          id="cheque-upload"
          className="hidden"
          accept="image/*"
          onChange={handleFileSelect}
          disabled={uploading}
        />
        
        <label
          htmlFor="cheque-upload"
          className="cursor-pointer flex flex-col items-center justify-center pointer-events-auto"
        >
          <div className={`w-14 h-14 mb-4 rounded-2xl flex items-center justify-center transition-all ${
            uploading 
              ? 'bg-brand-50 text-brand-600' 
              : 'bg-white text-slate-600 shadow-sm border border-slate-200/80 group-hover:scale-105'
          }`}>
            {uploading ? (
              <div className="animate-spin rounded-full h-6 w-6 border-2 border-brand-600 border-t-transparent" />
            ) : (
              <UploadCloud className="w-7 h-7 text-slate-600" />
            )}
          </div>
          
          <p className="text-sm font-semibold text-slate-800 mb-1">
            {uploading ? `Ingesting ${fileName || 'cheque image'}...` : 'Drop cheque image here, or browse file'}
          </p>
          <p className="text-xs text-slate-400 max-w-sm">
            High-resolution CTS-2010 cheque scans (JPG, PNG, WebP up to 10MB)
          </p>

          <div className="mt-4 flex items-center gap-2 text-[11px] text-slate-500 bg-white border border-slate-200 px-3 py-1 rounded-full shadow-xs">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
            Dual-Pass OCR & Spatial Anchoring enabled
          </div>
        </label>
      </div>

      {error && (
        <div className="flex items-center gap-2.5 text-rose-700 bg-rose-50 border border-rose-200/70 p-3.5 rounded-xl text-xs">
          <AlertCircle className="w-4 h-4 flex-shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
};

export default ChequeUploader;
