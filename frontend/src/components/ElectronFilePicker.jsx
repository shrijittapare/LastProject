import React, { useState } from 'react';
import { FolderOpen, AlertCircle } from 'lucide-react';

const ElectronFilePicker = ({ onFileSelected }) => {
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleFileSelect = async () => {
    // Check if running in Electron
    if (!window.electronAPI) {
      setError('File picker only available in desktop app');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const filePath = await window.electronAPI.selectFile();
      
      if (filePath) {
        const fileData = await window.electronAPI.readFile(filePath);
        
        // Convert base64 to Blob
        const byteCharacters = atob(fileData.data);
        const byteNumbers = new Array(byteCharacters.length);
        for (let i = 0; i < byteCharacters.length; i++) {
          byteNumbers[i] = byteCharacters.charCodeAt(i);
        }
        const byteArray = new Uint8Array(byteNumbers);
        const blob = new Blob([byteArray], { type: fileData.mimeType });
        
        // Create File object
        const fileName = filePath.split('\\').pop().split('/').pop();
        const file = new File([blob], fileName, { type: fileData.mimeType });
        
        onFileSelected(file);
      }
    } catch (err) {
      setError('Failed to read file. Please try again.');
      console.error('File read error:', err);
    } finally {
      setLoading(false);
    }
  };

  // Only show if running in Electron
  if (!window.electronAPI) {
    return null;
  }

  return (
    <div className="w-full">
      <button
        onClick={handleFileSelect}
        disabled={loading}
        className="w-full flex items-center justify-center gap-3 px-4 py-3 bg-gray-100 hover:bg-gray-200 rounded-lg transition-colors disabled:opacity-50"
      >
        {loading ? (
          <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-gray-600" />
        ) : (
          <FolderOpen className="h-5 w-5 text-gray-600" />
        )}
        <span className="font-medium text-gray-700">
          {loading ? 'Loading...' : 'Select File from Computer'}
        </span>
      </button>

      {error && (
        <div className="mt-4 flex items-center gap-2 text-danger bg-red-50 p-3 rounded-lg">
          <AlertCircle className="h-5 w-5" />
          <span className="text-sm">{error}</span>
        </div>
      )}
    </div>
  );
};

export default ElectronFilePicker;
