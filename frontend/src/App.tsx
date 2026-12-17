import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { Navbar } from './components/Navbar';
import { Sidebar } from './components/Sidebar';
import { Login } from './pages/Login';
import { AdminLogin } from './pages/Admin/AdminLogin';
import { AdminDashboard } from './pages/Admin/AdminDashboard';
import { ForgotPassword } from './pages/ForgotPassword';
import { Dashboard } from './pages/Dashboard';
import { CreatePaperWizard } from './pages/CreatePaper/CreatePaperWizard';
import { PaperReview } from './pages/PaperReview';
import { PaperCompare } from './pages/PaperCompare';
import { SavedPapers } from './pages/SavedPapers';
import { CoursePlans } from './pages/CoursePlans';
import { ModeratorLayout } from './pages/Moderator/ModeratorLayout';
import { ModeratorDashboard } from './pages/Moderator/ModeratorDashboard';
import { PendingSubmissions } from './pages/Moderator/PendingSubmissions';
import { ModeratorPaperReview } from './pages/Moderator/ModeratorPaperReview';
import { ModeratorHistory } from './pages/Moderator/ModeratorHistory';
import { ShapReport } from './pages/Moderator/ShapReport';
import { Loader2 } from 'lucide-react';

const ProtectedLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="text-center">
          <Loader2 className="w-8 h-8 animate-spin text-indigo-600 mx-auto mb-2" />
          <p className="text-xs font-semibold text-slate-500">Loading SmartQP Portal...</p>
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col font-sans">
      <Navbar />
      <div className="flex flex-1">
        <Sidebar />
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl mx-auto w-full overflow-y-auto">
          {children}
        </main>
      </div>
    </div>
  );
};

const ProtectedAdminLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, isLoading, isAdmin } = useAuth();

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-900 text-slate-100">
        <div className="text-center">
          <Loader2 className="w-8 h-8 animate-spin text-amber-400 mx-auto mb-2" />
          <p className="text-xs font-semibold text-slate-400">Loading SmartQP Admin Portal...</p>
        </div>
      </div>
    );
  }

  if (!user || !isAdmin) {
    return <Navigate to="/login?tab=admin" replace />;
  }

  return <>{children}</>;
};

const ProtectedModeratorLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, isLoading, isModerator } = useAuth();

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-100">
        <div className="text-center">
          <Loader2 className="w-8 h-8 animate-spin text-teal-400 mx-auto mb-2" />
          <p className="text-xs font-semibold text-slate-400">Loading SmartQP Moderator Portal...</p>
        </div>
      </div>
    );
  }

  if (!user || !isModerator) {
    return <Navigate to="/login?tab=moderator" replace />;
  }

  return (
    <ModeratorLayout>
      {children}
    </ModeratorLayout>
  );
};

class ErrorBoundary extends React.Component<{ children: React.ReactNode }, { hasError: boolean; error: any }> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: any) {
    return { hasError: true, error };
  }

  componentDidCatch(error: any, errorInfo: any) {
    console.error('ErrorBoundary caught:', error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-slate-50 p-6">
          <div className="bg-white p-8 rounded-3xl border border-slate-200 shadow-sm max-w-md text-center">
            <h2 className="text-lg font-bold text-slate-900 mb-2">Notice: Page Refresh Required</h2>
            <p className="text-xs text-slate-600 mb-6 leading-relaxed">
              A temporary display glitch occurred. Please refresh the page to view your paper.
            </p>
            <button
              onClick={() => {
                this.setState({ hasError: false });
                window.location.reload();
              }}
              className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl shadow-xs transition"
            >
              Refresh Page
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

export const App: React.FC = () => {
  return (
    <ErrorBoundary>
      <AuthProvider>
        <BrowserRouter>
        <Routes>
          {/* Admin Portal Authentication */}
          <Route path="/admin/login" element={<Navigate to="/login?tab=admin" replace />} />
          <Route
            path="/admin/dashboard"
            element={
              <ProtectedAdminLayout>
                <AdminDashboard />
              </ProtectedAdminLayout>
            }
          />
          <Route path="/admin" element={<Navigate to="/admin/dashboard" replace />} />

          {/* Moderator Portal Authentication & Protected Routes */}
          <Route path="/moderator" element={<Navigate to="/moderator/dashboard" replace />} />
          <Route
            path="/moderator/dashboard"
            element={
              <ProtectedModeratorLayout>
                <ModeratorDashboard />
              </ProtectedModeratorLayout>
            }
          />
          <Route
            path="/moderator/pending"
            element={
              <ProtectedModeratorLayout>
                <PendingSubmissions />
              </ProtectedModeratorLayout>
            }
          />
          <Route
            path="/moderator/papers/:id"
            element={
              <ProtectedModeratorLayout>
                <ModeratorPaperReview />
              </ProtectedModeratorLayout>
            }
          />
          <Route
          path="/moderator/shap-reports/:reportId"
          element={
            <ProtectedModeratorLayout>
              <ShapReport />
            </ProtectedModeratorLayout>
          }
        />
        <Route
            path="/moderator/history"
            element={
              <ProtectedModeratorLayout>
                <ModeratorHistory />
              </ProtectedModeratorLayout>
            }
          />

          {/* Faculty Portal Authentication */}
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Navigate to="/login" replace />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />

          {/* Protected Faculty Routes */}
          <Route
            path="/"
            element={
              <ProtectedLayout>
                <Dashboard />
              </ProtectedLayout>
            }
          />
          <Route
            path="/dashboard"
            element={
              <ProtectedLayout>
                <Dashboard />
              </ProtectedLayout>
            }
          />
          <Route
            path="/create-paper"
            element={
              <ProtectedLayout>
                <CreatePaperWizard />
              </ProtectedLayout>
            }
          />
          <Route
            path="/papers"
            element={
              <ProtectedLayout>
                <SavedPapers />
              </ProtectedLayout>
            }
          />
          <Route
            path="/papers/:id"
            element={
              <ProtectedLayout>
                <PaperReview />
              </ProtectedLayout>
            }
          />
          <Route
            path="/papers/:id/compare"
            element={
              <ProtectedLayout>
                <PaperCompare />
              </ProtectedLayout>
            }
          />
          <Route
            path="/course-plans"
            element={
              <ProtectedLayout>
                <CoursePlans />
              </ProtectedLayout>
            }
          />

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
    </ErrorBoundary>
  );
};

export default App;
