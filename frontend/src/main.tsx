import ReactDOM from 'react-dom/client'
import App from './App'
import './index.css'

// No StrictMode: its dev-only double mount would start every stream twice.
ReactDOM.createRoot(document.getElementById('root')!).render(<App />)
