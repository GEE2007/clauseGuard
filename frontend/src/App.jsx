import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import Navbar from './components/Navbar';
import LandingPage from './pages/LandingPage';
import DashboardPage from './pages/DashboardPage';
import AnalyzePage from './pages/AnalyzePage';
import HistoryPage from './pages/HistoryPage';
import AboutPage from './pages/AboutPage';
import LoginPage from './pages/LoginPage';
import SignUpPage from './pages/SignUpPage';
import { AuthProvider } from './context/AuthContext';
import './App.css';

/**
 * App Component
 * Multi-page router configuration and shared application shell.
 */
function App() {
  return (
    <AuthProvider>
      <div className="app-canvas">
        {/* Persistent Responsive Navbar */}
        <Navbar />

        {/* Page Viewport */}
        <main className="content-stage">
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/analyze" element={<AnalyzePage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/about" element={<AboutPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/signup" element={<SignUpPage />} />
            {/* Fallback redirect */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>

        {/* Persistent Colophon Footer */}
        <footer className="colophon-footer">
          <div className="footer-content">
            <div className="footer-brand-info">
              <span className="footer-logo">CLAUSEGUARD</span>
              <p className="footer-tagline">Automated Contract Intelligence Platform</p>
            </div>
            <div className="footer-disclaimer-box">
              <span className="disclaimer-title">IMPORTANT LEGAL NOTICE</span>
              <p className="disclaimer-text">
                ClauseGuard is an automated document analysis utility provided exclusively for preliminary informational
                and educational workflows. It does not generate legal advice, form an attorney-client relationship, or
                replace formal counsel from a certified legal practitioner. Always obtain professional legal review
                prior to executing any commercial or personal contract.
              </p>
            </div>
          </div>
        </footer>
      </div>
    </AuthProvider>
  );
}

export default App;
