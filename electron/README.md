# Cheque Fraud Detection - Electron Desktop App

Electron wrapper for the React frontend to create a native desktop application.

## Setup

1. Install dependencies:
```bash
npm install
```

2. Build the React frontend first:
```bash
cd ../frontend
npm run build
cd ../electron
```

3. Run the Electron app:
```bash
npm start
```

## Development

For development with hot reload:
1. Start the React dev server: `cd ../frontend && npm run dev`
2. Start Electron: `cd ../electron && npm start`

The app will load from the React dev server at `http://localhost:5173`

## Build for Distribution

Build the React frontend and then create the Electron executable:

```bash
cd ../frontend
npm run build
cd ../electron
npm run build
```

The installer will be created in the `dist` directory.

## Features

- Native file dialog for selecting cheque images
- File system access for local image reading
- Desktop notifications for fraud alerts
- Standalone Windows executable
- Auto-updates support (can be added)
