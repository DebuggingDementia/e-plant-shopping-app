import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import Dashboard from './Dashboard.jsx'
import './index.css'
import { Provider } from 'react-redux'
import store from './store.js'
import { CommerceProvider } from './CommerceContext.jsx'
ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <Provider store={store}>
    {window.location.pathname === '/dashboard' ? <Dashboard /> : <CommerceProvider><App /></CommerceProvider>}
    </Provider>
  </React.StrictMode>,
)
