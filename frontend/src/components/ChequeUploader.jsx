import React, { useState } from 'react';
import { Upload, FileText, AlertCircle } from 'lucide-react';
import { chequeAPI } from '../services/api';
import ElectronFilePicker from './ElectronFilePicker';

const ChequeUploader = ({ onUploadSuccess }) => {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [dragActive, setDragActive] = useState(false);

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
    
    // Validate file type
    if (!file.type.startsWith('image/')) {
      setError('Please upload an image file');
      return;
    }

    // Validate file size (10MB)
    if (file.size > 10 * 1024 * 1024) {
      setError('File size must be less than 10MB');
      return;
    }

    setUploading(true);
    try {
      const result = await chequeAPI.uploadCheque(file);
      onUploadSuccess(result);
    } catch (err) {
      setError('Failed to upload cheque. Please try again.');
      console.error('Upload error:', err);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="w-full space-y-4">
      {/* Electron File Picker */}
      <ElectronFilePicker onFileSelected={handleFileUpload} />

      {/* Web-based Upload */}
      <div
        className={`border-2 border-dashed rounded-lg p-8 text-center transition-all ${
          dragActive
            ? 'border-primary bg-blue-50'
            : 'border-gray-300 hover:border-primary'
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
          className="cursor-pointer flex flex-col items-center"
        >
          {uploading ? (
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary mb-4" />
          ) : (
            <Upload className="h-12 w-12 text-gray-400 mb-4" />
          )}
          
          <p className="text-lg font-medium text-gray-700 mb-2">
            {uploading ? 'Uploading...' : 'Upload Cheque Image'}
          </p>
          <p className="text-sm text-gray-500">
            Drag and drop or click to select
          </p>
          <p className="text-xs text-gray-400 mt-2">
            Supported formats: JPG, PNG (Max 10MB)
          </p>
        </label>
      </div>

      {error && (
        <div className="mt-4 flex items-center gap-2 text-danger bg-red-50 p-3 rounded-lg">
          <AlertCircle className="h-5 w-5" />
          <span className="text-sm">{error}</span>
        </div>
      )}
    </div>
  );
};

export default ChequeUploader;
