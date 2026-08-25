const { contextBridge, ipcRenderer } = require('electron');

// Expose safe, validated APIs to the renderer process
contextBridge.exposeInMainWorld('electronAPI', {
  // File operations
  selectFile: () => ipcRenderer.invoke('select-file'),
  readFile: (filePath) => ipcRenderer.invoke('read-file', filePath),
  saveFile: (defaultFilename, contentBase64) => ipcRenderer.invoke('save-file', defaultFilename, contentBase64),

  // Scanner Hardware Bridge
  scanCheque: (options) => ipcRenderer.invoke('scan-cheque', options),

  // Offline-first Operations
  cacheChequeOffline: (chequeData) => ipcRenderer.invoke('cache-cheque-offline', chequeData),
  getOfflineQueue: () => ipcRenderer.invoke('get-offline-queue'),
  syncOfflineQueue: () => ipcRenderer.invoke('sync-offline-queue'),

  // Desktop Notifications
  showNotification: (options) => ipcRenderer.invoke('show-notification', options),

  // Platform info
  platform: process.platform
});
