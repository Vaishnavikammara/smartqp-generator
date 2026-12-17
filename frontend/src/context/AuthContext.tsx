import React, { createContext, useContext, useState, useEffect } from 'react';
import { User } from '../types';
import { apiClient } from '../api/client';

interface AuthContextType {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  isAdmin: boolean;
  isFaculty: boolean;
  isModerator: boolean;
  login: (token: string, user: User) => void;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(() => {
    const saved = localStorage.getItem('smartqp_user');
    return saved ? JSON.parse(saved) : null;
  });
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('smartqp_token'));
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const initAuth = async () => {
      const storedToken = localStorage.getItem('smartqp_token');
      if (storedToken) {
        try {
          const res = await apiClient.getMe();
          setUser(res.data);
          localStorage.setItem('smartqp_user', JSON.stringify(res.data));
        } catch {
          logout();
        }
      }
      setIsLoading(false);
    };
    initAuth();
  }, []);

  const login = (newToken: string, newUser: User) => {
    localStorage.setItem('smartqp_token', newToken);
    localStorage.setItem('smartqp_user', JSON.stringify(newUser));
    setToken(newToken);
    setUser(newUser);
  };

  const logout = () => {
    localStorage.removeItem('smartqp_token');
    localStorage.removeItem('smartqp_user');
    setToken(null);
    setUser(null);
  };

  const refreshUser = async () => {
    try {
      const res = await apiClient.getMe();
      setUser(res.data);
      localStorage.setItem('smartqp_user', JSON.stringify(res.data));
    } catch (e) {
      console.error('Error refreshing user', e);
    }
  };

  const userRolesList = (): string[] => {
    if (!user) return [];
    if (Array.isArray(user.roles)) return user.roles.map(r => r.toLowerCase());
    if (typeof user.roles === 'string') return user.roles.split(',').map(r => r.trim().toLowerCase());
    return [user.role?.toLowerCase() || 'faculty'];
  };

  const roles = userRolesList();
  const isAdmin = user?.role === 'admin' || roles.includes('admin');
  const isFaculty = user?.role === 'faculty' || roles.includes('faculty');
  const isModerator = (user?.role === 'moderator' || roles.includes('moderator')) && user?.moderator_enabled !== false;

  return (
    <AuthContext.Provider value={{ user, token, isLoading, isAdmin, isFaculty, isModerator, login, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
