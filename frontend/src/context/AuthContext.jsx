import React, { createContext, useContext, useState } from 'react';

/**
 * AuthContext
 * Transparent state management for user authentication status.
 *
 * NOTE: The current ClauseGuard backend is stateless and does not have an authentication
 * database or session store yet. This context provides a simulated frontend user session
 * for UI demonstration while remaining completely explicit that backend persistence
 * and JWT/session tokens have not been hooked up yet.
 */
const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  // We do not store passwords or insecure tokens in localStorage.
  // We only track in-memory session state for UI demonstration.
  const [currentUser, setCurrentUser] = useState(null);

  const login = (email) => {
    setCurrentUser({
      name: email.split('@')[0] || 'Counsel',
      email: email,
      initials: (email[0] || 'C').toUpperCase(),
    });
  };

  const signup = (name, email) => {
    setCurrentUser({
      name: name || email.split('@')[0] || 'Counsel',
      email: email,
      initials: (name ? name[0] : email[0] || 'C').toUpperCase(),
    });
  };

  const logout = () => {
    setCurrentUser(null);
  };

  return (
    <AuthContext.Provider value={{ currentUser, login, signup, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

