import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'

// Note: StrictMode is intentionally omitted - it double-invokes effects in
// dev mode, which would open two WebSocket connections per conversation
// (confusing while debugging the real-time audio pipeline).
createRoot(document.getElementById('root')).render(<App />)
