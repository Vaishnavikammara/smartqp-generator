import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { apiClient } from '../../api/client';
import {
  AdminDashboardStats, AdminPaperItem, User
} from '../../types';
import {
  Users, FileText, CheckCircle2, XCircle, Search, Filter, Plus,
  ShieldCheck, Settings, LogOut, Eye, Download, RefreshCw,
  Edit, Key, Trash2, BookOpen, Layers, Clock, AlertTriangle, X,
  Upload, CheckSquare, Square, UserCheck, UserX, FileSpreadsheet, Sparkles
} from 'lucide-react';

export const AdminDashboard: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const isInitialAdmin = user?.is_primary_admin === true || user?.user_id === 'ADM001';

  const [activeTab, setActiveTab] = useState<'overview' | 'faculty' | 'moderators' | 'approved_papers' | 'papers' | 'admins' | 'settings'>('overview');
  const [stats, setStats] = useState<AdminDashboardStats | null>(null);
  const [facultyList, setFacultyList] = useState<User[]>([]);
  const [adminList, setAdminList] = useState<User[]>([]);
  const [paperList, setPaperList] = useState<AdminPaperItem[]>([]);
  const [allUsersList, setAllUsersList] = useState<any[]>([]);
  const [moderatorsList, setModeratorsList] = useState<any[]>([]);
  const [approvedPapersList, setApprovedPapersList] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Filters & Search
  const [facultySearch, setFacultySearch] = useState('');
  const [moderatorSearch, setModeratorSearch] = useState('');
  const [approvedSearch, setApprovedSearch] = useState('');
  const [paperSearch, setPaperSearch] = useState('');
  const [paperSemesterFilter, setPaperSemesterFilter] = useState('');
  const [paperExamTypeFilter, setPaperExamTypeFilter] = useState('');

  // Modals
  const [isCreateFacultyOpen, setIsCreateFacultyOpen] = useState(false);
  const [isCreateAdminOpen, setIsCreateAdminOpen] = useState(false);
  const [isEditFacultyOpen, setIsEditFacultyOpen] = useState(false);
  const [isResetPwdOpen, setIsResetPwdOpen] = useState(false);
  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  const [isPreviewPaperOpen, setIsPreviewPaperOpen] = useState(false);

  // Selected Records
  const [selectedFaculty, setSelectedFaculty] = useState<User | null>(null);
  const [selectedPaper, setSelectedPaper] = useState<AdminPaperItem | null>(null);

  // Form Inputs
  const [facultyForm, setFacultyForm] = useState({
    faculty_name: '',
    faculty_id: '',
    email: '',
    mobile_number: '',
    department: 'Computer Science & Engineering',
    initial_password: 'Password@123'
  });
  const [adminForm, setAdminForm] = useState({
    user_id: '',
    full_name: '',
    email: '',
    mobile_number: '',
    institute_name: user?.institute_name || 'Presidency University',
    department: 'Examination Cell',
    password: 'Password@123'
  });
  const [editForm, setEditForm] = useState({
    full_name: '',
    user_id: '',
    email: '',
    mobile_number: '',
    department: ''
  });
  const [resetPwdInput, setResetPwdInput] = useState('NewFaculty@123');
  const [modalError, setModalError] = useState('');
  const [actionSuccess, setActionSuccess] = useState('');

  // Bulk Faculty Upload State
  const [isBulkFacultyOpen, setIsBulkFacultyOpen] = useState(false);
  const [bulkCsvFile, setBulkCsvFile] = useState<File | null>(null);
  const [bulkPreviewRows, setBulkPreviewRows] = useState<any[]>([]);
  const [isUploadingBulk, setIsUploadingBulk] = useState(false);
  const [bulkUploadResult, setBulkUploadResult] = useState<{
    success: boolean;
    created_count: number;
    skipped_count: number;
    errors: string[];
  } | null>(null);

  // Administrator Management Enhancements State
  const [adminSelectionMode, setAdminSelectionMode] = useState(false);
  const [selectedAdminIds, setSelectedAdminIds] = useState<number[]>([]);
  const [selectedAdmin, setSelectedAdmin] = useState<User | null>(null);
  const [isEditAdminOpen, setIsEditAdminOpen] = useState(false);
  const [editAdminForm, setEditAdminForm] = useState({
    full_name: '',
    user_id: '',
    email: '',
    mobile_number: '',
    department: '',
  });
  const [isResetAdminPwdOpen, setIsResetAdminPwdOpen] = useState(false);
  const [resetAdminPwdInput, setResetAdminPwdInput] = useState('NewAdmin@123');
  const [isDeleteAdminModalOpen, setIsDeleteAdminModalOpen] = useState(false);
  const [isBulkActionLoading, setIsBulkActionLoading] = useState(false);

  useEffect(() => {
    loadDashboardData();
  }, []);

  const loadDashboardData = async () => {
    setIsLoading(true);
    try {
      const [statsRes, facultyRes, papersRes, adminsRes, usersRes, modsRes, approvedRes] = await Promise.all([
        apiClient.getAdminStats(),
        apiClient.listFaculty(),
        apiClient.getAdminPapers(),
        apiClient.listAdministrators(),
        apiClient.listAllUsers(),
        apiClient.listModerators(),
        apiClient.getApprovedPapers()
      ]);
      setStats(statsRes.data);
      setFacultyList(facultyRes.data);
      setPaperList(papersRes.data);
      setAdminList(adminsRes.data);
      setAllUsersList(usersRes.data);
      setModeratorsList(modsRes.data);
      setApprovedPapersList(approvedRes.data);
    } catch (err) {
      console.error('Failed to load admin data', err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleToggleUserRole = async (targetUser: any, roleToToggle: string) => {
    const currentRoles: string[] = (Array.isArray(targetUser.roles)
      ? targetUser.roles
      : (targetUser.roles || targetUser.role || 'faculty').split(',')
    ).map((r: string) => r.trim().toLowerCase());

    let newRoles: string[];
    if (currentRoles.includes(roleToToggle.toLowerCase())) {
      newRoles = currentRoles.filter((r) => r !== roleToToggle.toLowerCase());
    } else {
      newRoles = [...currentRoles, roleToToggle.toLowerCase()];
    }

    if (newRoles.length === 0) {
      alert('At least one role must remain selected for this user account.');
      return;
    }

    try {
      await apiClient.updateUserRoles(targetUser.id, { roles: newRoles });
      showNotification(`Roles updated for ${targetUser.full_name}: [${newRoles.join(', ')}]`);
      loadDashboardData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to update user roles.');
    }
  };

  const handleToggleModeratorAccess = async (targetUser: any) => {
    const newStatus = !targetUser.moderator_enabled;
    try {
      await apiClient.toggleModeratorAccess(targetUser.id, newStatus);
      showNotification(`Moderator access ${newStatus ? 'enabled' : 'disabled'} for ${targetUser.full_name}.`);
      loadDashboardData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to update moderator access.');
    }
  };

  const showNotification = (msg: string) => {
    setActionSuccess(msg);
    setTimeout(() => setActionSuccess(''), 4500);
  };

  // Faculty Actions
  const handleCreateFaculty = async (e: React.FormEvent) => {
    e.preventDefault();
    setModalError('');
    try {
      await apiClient.createFaculty(facultyForm);
      setIsCreateFacultyOpen(false);
      setFacultyForm({
        faculty_name: '',
        faculty_id: '',
        email: '',
        mobile_number: '',
        department: 'Computer Science & Engineering',
        initial_password: 'Password@123'
      });
      showNotification('Faculty account created successfully with initial temporary password.');
      loadDashboardData();
    } catch (err: any) {
      setModalError(err.response?.data?.detail || 'Failed to create faculty account.');
    }
  };

  // Administrator Actions
  const handleCreateAdmin = async (e: React.FormEvent) => {
    e.preventDefault();
    setModalError('');
    try {
      await apiClient.createAdministrator(adminForm);
      setIsCreateAdminOpen(false);
      setAdminForm({
        user_id: '',
        full_name: '',
        email: '',
        mobile_number: '',
        institute_name: user?.institute_name || 'Presidency University',
        department: 'Examination Cell',
        password: 'Password@123'
      });
      showNotification('New administrator account created successfully!');
      loadDashboardData();
    } catch (err: any) {
      setModalError(err.response?.data?.detail || 'Failed to create administrator account.');
    }
  };

  const handleToggleStatus = async (targetUser: any) => {
    try {
      const newStatus = !targetUser.is_active;
      await apiClient.toggleUserStatus(targetUser.id, newStatus);
      showNotification(`Account for ${targetUser.full_name} is now ${newStatus ? 'Activated' : 'Disabled'}.`);
      loadDashboardData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Could not update user status.');
    }
  };

  const handleEditSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFaculty) return;
    setModalError('');
    try {
      await apiClient.updateFaculty(selectedFaculty.id, editForm);
      setIsEditFacultyOpen(false);
      showNotification(`Updated details for ${editForm.full_name}.`);
      loadDashboardData();
    } catch (err: any) {
      setModalError(err.response?.data?.detail || 'Failed to update faculty details.');
    }
  };

  const handleResetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFaculty) return;
    setModalError('');
    try {
      await apiClient.resetFacultyPassword(selectedFaculty.id, { new_password: resetPwdInput });
      setIsResetPwdOpen(false);
      showNotification(`Password reset for ${selectedFaculty.full_name}. They must change it upon next login.`);
    } catch (err: any) {
      setModalError(err.response?.data?.detail || 'Failed to reset password.');
    }
  };

  const handleDeleteFaculty = async () => {
    if (!selectedFaculty) return;
    try {
      await apiClient.deleteFaculty(selectedFaculty.id);
      setIsDeleteModalOpen(false);
      showNotification(`Faculty account removed. Historical question papers have been preserved.`);
      loadDashboardData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to delete faculty account.');
    }
  };

  // --- Faculty Bulk Upload CSV Handlers ---
  const handleDownloadCsvTemplate = async (e: React.MouseEvent) => {
    e.preventDefault();
    try {
      const res = await apiClient.downloadFacultyCsvTemplate();
      const blob = new Blob([res.data as any], { type: 'text/csv;charset=utf-8;' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'faculty_bulk_upload_sample.csv';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
    } catch {
      // Direct client fallback ensures instant download under any network conditions
      const sampleCsv =
        "faculty_name,faculty_id,email,mobile_number,department,initial_password\r\n" +
        "Dr. Ramesh Sharma,FAC101,ramesh.sharma@presidencyuniversity.in,9876543210,Computer Science & Engineering,Password@123\r\n" +
        "Prof. Anita Desai,FAC102,anita.desai@presidencyuniversity.in,9876543211,Information Science & Engineering,Password@123\r\n" +
        "Dr. Vikram Rao,FAC103,vikram.rao@presidencyuniversity.in,9876543212,Data Science & AI,Password@123\r\n";
      const blob = new Blob([sampleCsv], { type: 'text/csv;charset=utf-8;' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'faculty_bulk_upload_sample.csv';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
    }
  };

  const handleCsvFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBulkCsvFile(file);
    setModalError('');
    setBulkUploadResult(null);

    const reader = new FileReader();
    reader.onload = (event) => {
      const text = event.target?.result as string;
      if (!text) return;
      const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
      if (lines.length <= 1) {
        setBulkPreviewRows([]);
        return;
      }
      const parsed = [];
      for (let i = 1; i < lines.length && i <= 8; i++) {
        const parts = lines[i].split(',').map((p) => p.trim());
        if (parts.length >= 3) {
          parsed.push({
            name: parts[0] || '—',
            id: parts[1] || '—',
            email: parts[2] || '—',
            mobile: parts[3] || '—',
            dept: parts[4] || 'Computer Science & Engineering',
          });
        }
      }
      setBulkPreviewRows(parsed);
    };
    reader.readAsText(file);
  };

  const handleExecuteBulkFacultyUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bulkCsvFile) {
      setModalError('Please select a valid .csv file to upload.');
      return;
    }
    setIsUploadingBulk(true);
    setModalError('');
    try {
      const formData = new FormData();
      formData.append('file', bulkCsvFile);
      const res = await apiClient.bulkUploadFaculty(formData);
      setBulkUploadResult(res.data);
      if (res.data.created_count > 0) {
        showNotification(`Bulk import complete: Created ${res.data.created_count} faculty account(s)!`);
        loadDashboardData();
      }
    } catch (err: any) {
      setModalError(err.response?.data?.detail || 'Failed to upload and process CSV file.');
    } finally {
      setIsUploadingBulk(false);
    }
  };

  // --- Administrator Management Actions ---
  const handleToggleAdminStatus = async (targetAdmin: User) => {
    try {
      const newStatus = !targetAdmin.is_active;
      await apiClient.toggleAdministratorStatus(targetAdmin.id, newStatus);
      showNotification(`Administrator account for ${targetAdmin.full_name} is now ${newStatus ? 'Activated / Enabled' : 'Disabled'}.`);
      loadDashboardData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Could not update administrator status.');
    }
  };

  const handleStartEditAdmin = (adm: User) => {
    setSelectedAdmin(adm);
    setEditAdminForm({
      full_name: adm.full_name,
      user_id: adm.user_id || '',
      email: adm.email,
      mobile_number: adm.mobile_number || '',
      department: adm.department || 'Examination Cell',
    });
    setModalError('');
    setIsEditAdminOpen(true);
  };

  const handleSaveEditAdmin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedAdmin) return;
    setModalError('');
    try {
      await apiClient.updateAdministrator(selectedAdmin.id, editAdminForm);
      setIsEditAdminOpen(false);
      showNotification(`Administrator details updated for ${editAdminForm.full_name}.`);
      loadDashboardData();
    } catch (err: any) {
      setModalError(err.response?.data?.detail || 'Failed to update administrator details.');
    }
  };

  const handleStartResetAdminPwd = (adm: User) => {
    setSelectedAdmin(adm);
    setResetAdminPwdInput('NewAdmin@123');
    setModalError('');
    setIsResetAdminPwdOpen(true);
  };

  const handleSaveResetAdminPwd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedAdmin) return;
    setModalError('');
    try {
      await apiClient.resetAdministratorPassword(selectedAdmin.id, { new_password: resetAdminPwdInput });
      setIsResetAdminPwdOpen(false);
      showNotification(`Password reset successfully for administrator ${selectedAdmin.full_name}.`);
      loadDashboardData();
    } catch (err: any) {
      setModalError(err.response?.data?.detail || 'Failed to reset administrator password.');
    }
  };

  const handleStartDeleteAdmin = (adm: User) => {
    setSelectedAdmin(adm);
    setIsDeleteAdminModalOpen(true);
  };

  const handleDeleteAdmin = async () => {
    if (!selectedAdmin) return;
    try {
      await apiClient.deleteAdministrator(selectedAdmin.id);
      setIsDeleteAdminModalOpen(false);
      showNotification(`Administrator account for ${selectedAdmin.full_name} was removed.`);
      loadDashboardData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to delete administrator account.');
    }
  };

  const selectableAdmins = adminList.filter(
    (adm) => adm.id !== user?.id && !adm.is_primary_admin && adm.user_id !== 'ADM001'
  );

  const handleToggleSelectAdmin = (adminId: number) => {
    setSelectedAdminIds((prev) =>
      prev.includes(adminId) ? prev.filter((id) => id !== adminId) : [...prev, adminId]
    );
  };

  const handleSelectAllAdmins = (checked: boolean) => {
    if (checked) {
      setSelectedAdminIds(selectableAdmins.map((a) => a.id));
    } else {
      setSelectedAdminIds([]);
    }
  };

  const handleBulkAdminAction = async (action: 'activate' | 'deactivate' | 'delete') => {
    if (selectedAdminIds.length === 0) {
      alert('Please select at least one administrator.');
      return;
    }
    const actionLabel = action === 'activate' ? 'activate / enable' : action === 'deactivate' ? 'disable' : 'delete';
    if (!confirm(`Are you sure you want to ${actionLabel} ${selectedAdminIds.length} selected administrator(s)?`)) {
      return;
    }

    setIsBulkActionLoading(true);
    try {
      const res = await apiClient.bulkAdministratorAction({ admin_ids: selectedAdminIds, action });
      showNotification(res.data.message);
      setSelectedAdminIds([]);
      loadDashboardData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to perform bulk administrator action.');
    } finally {
      setIsBulkActionLoading(false);
    }
  };

  // Filtered Lists
  const usersToDisplay = allUsersList.length > 0 ? allUsersList : facultyList;
  const filteredFaculty = usersToDisplay.filter((f: any) => {
    const s = facultySearch.toLowerCase();
    return (
      f.full_name?.toLowerCase().includes(s) ||
      (f.user_id && f.user_id.toLowerCase().includes(s)) ||
      f.email?.toLowerCase().includes(s) ||
      (f.department && f.department.toLowerCase().includes(s))
    );
  });

  const filteredModerators = moderatorsList.filter((m: any) => {
    const s = moderatorSearch.toLowerCase();
    return (
      m.full_name?.toLowerCase().includes(s) ||
      (m.user_id && m.user_id.toLowerCase().includes(s)) ||
      m.email?.toLowerCase().includes(s) ||
      (m.department && m.department.toLowerCase().includes(s))
    );
  });

  const filteredApprovedPapers = approvedPapersList.filter((p: any) => {
    const s = approvedSearch.toLowerCase();
    return (
      p.title?.toLowerCase().includes(s) ||
      p.course_name?.toLowerCase().includes(s) ||
      p.course_code?.toLowerCase().includes(s) ||
      p.faculty_name?.toLowerCase().includes(s) ||
      (p.approved_by_name && p.approved_by_name.toLowerCase().includes(s)) ||
      (p.department && p.department.toLowerCase().includes(s))
    );
  });

  const filteredPapers = paperList.filter((p) => {
    const s = paperSearch.toLowerCase();
    const matchSearch =
      p.course_name.toLowerCase().includes(s) ||
      p.faculty_name.toLowerCase().includes(s) ||
      p.course_code.toLowerCase().includes(s) ||
      p.examination_name.toLowerCase().includes(s);
    const matchSem = !paperSemesterFilter || p.semester.toLowerCase().includes(paperSemesterFilter.toLowerCase());
    const matchType = !paperExamTypeFilter || p.examination_type.toLowerCase().includes(paperExamTypeFilter.toLowerCase());
    return matchSearch && matchSem && matchType;
  });

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex font-sans">
      {/* SIDEBAR */}
      <aside className="w-64 bg-slate-950 border-r border-slate-800 flex flex-col shrink-0">
        <div className="p-5 border-b border-slate-800 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-amber-500 to-indigo-600 flex items-center justify-center text-white shadow-md shadow-indigo-950">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <h1 className="font-extrabold text-base tracking-tight text-white leading-tight">
              Smart<span className="text-amber-400">QP</span>
            </h1>
            <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Institutional Admin</p>
          </div>
        </div>

        <nav className="p-4 space-y-1.5 flex-1">
          <button
            onClick={() => setActiveTab('overview')}
            className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold transition ${
              activeTab === 'overview'
                ? 'bg-amber-400 text-slate-950 shadow-md font-bold'
                : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
            }`}
          >
            <Layers className="w-4 h-4" />
            Dashboard Overview
          </button>

          {/* Faculty & User Role Management */}
          <button
            onClick={() => setActiveTab('faculty')}
            className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold transition ${
              activeTab === 'faculty'
                ? 'bg-amber-400 text-slate-950 shadow-md font-bold'
                : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
            }`}
          >
            <Users className="w-4 h-4" />
            User & Role Management
          </button>

          {/* Moderator Management */}
          <button
            onClick={() => setActiveTab('moderators')}
            className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold transition ${
              activeTab === 'moderators'
                ? 'bg-amber-400 text-slate-950 shadow-md font-bold'
                : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
            }`}
          >
            <ShieldCheck className="w-4 h-4 text-teal-400" />
            Moderator Management
          </button>

          {/* Approved Question Papers (Level 3 View) */}
          <button
            onClick={() => setActiveTab('approved_papers')}
            className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold transition ${
              activeTab === 'approved_papers'
                ? 'bg-amber-400 text-slate-950 shadow-md font-bold'
                : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
            }`}
          >
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            Approved Question Papers
          </button>

          <button
            onClick={() => {
              setIsCreateFacultyOpen(true);
              setModalError('');
            }}
            className="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold text-emerald-400 hover:bg-emerald-500/10 transition border border-emerald-500/20"
          >
            <Plus className="w-4 h-4" />
            Create Faculty Account
          </button>

          <button
            onClick={() => {
              setIsBulkFacultyOpen(true);
              setModalError('');
              setBulkUploadResult(null);
              setBulkPreviewRows([]);
              setBulkCsvFile(null);
            }}
            className="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold text-indigo-400 hover:bg-indigo-500/10 transition border border-indigo-500/20"
          >
            <Upload className="w-4 h-4" />
            Bulk Upload Faculty (CSV)
          </button>

          <button
            onClick={() => setActiveTab('papers')}
            className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold transition ${
              activeTab === 'papers'
                ? 'bg-amber-400 text-slate-950 shadow-md font-bold'
                : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
            }`}
          >
            <FileText className="w-4 h-4" />
            All Generated Question Papers
          </button>

          {/* Administrator Management: Visible to all admins, with create option for Initial Admin */}
          <button
            onClick={() => setActiveTab('admins')}
            className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold transition ${
              activeTab === 'admins'
                ? 'bg-amber-400 text-slate-950 shadow-md font-bold'
                : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
            }`}
          >
            <ShieldCheck className="w-4 h-4" />
            Administrator Management
          </button>

          {isInitialAdmin && (
            <button
              onClick={() => {
                setIsCreateAdminOpen(true);
                setModalError('');
              }}
              className="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold text-amber-300 hover:bg-amber-500/10 transition border border-amber-500/20"
            >
              <Plus className="w-4 h-4" />
              Create Admin Account
            </button>
          )}

          <button
            onClick={() => setActiveTab('settings')}
            className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold transition ${
              activeTab === 'settings'
                ? 'bg-amber-400 text-slate-950 shadow-md font-bold'
                : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
            }`}
          >
            <Settings className="w-4 h-4" />
            Account Settings
          </button>
        </nav>

        <div className="p-4 border-t border-slate-800">
          <div className="mb-3 px-2">
            <p className="text-xs font-bold text-white truncate">{user?.full_name || 'Admin User'}</p>
            <p className="text-[11px] text-slate-400 truncate">{user?.user_id || user?.email}</p>
          </div>
          <button
            onClick={logout}
            className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl text-xs font-semibold text-rose-300 hover:bg-rose-500/10 border border-rose-500/20 transition"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* MAIN CONTENT AREA */}
      <main className="flex-1 overflow-y-auto p-6 lg:p-8">
        {/* Global Notification */}
        {actionSuccess && (
          <div className="mb-6 p-4 bg-emerald-500/20 border border-emerald-500/40 rounded-2xl text-xs font-semibold text-emerald-300 flex items-center gap-3">
            <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0" />
            {actionSuccess}
          </div>
        )}

        {/* 1. OVERVIEW TAB */}
        {activeTab === 'overview' && (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h2 className="text-2xl font-extrabold text-white">
                  {isInitialAdmin ? 'University Governance Overview' : 'Institutional Dashboard Overview'}
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  {isInitialAdmin
                    ? 'Primary administration, administrator directory, and examination governance'
                    : 'Real-time status of faculty accounts and generated question papers'}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={loadDashboardData}
                  className="px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xl text-xs font-semibold flex items-center gap-2 transition border border-slate-700"
                >
                  <RefreshCw className="w-3.5 h-3.5" /> Refresh
                </button>
                <button
                  onClick={() => {
                    setIsCreateFacultyOpen(true);
                    setModalError('');
                  }}
                  className="px-4 py-2 bg-amber-400 hover:bg-amber-300 text-slate-950 rounded-xl text-xs font-bold flex items-center gap-2 shadow-md transition"
                >
                  <Plus className="w-4 h-4" /> Add Faculty Account
                </button>
                <button
                  onClick={() => {
                    setIsCreateAdminOpen(true);
                    setModalError('');
                  }}
                  className="px-3.5 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl text-xs font-bold flex items-center gap-2 shadow-md transition"
                >
                  <ShieldCheck className="w-4 h-4" /> Add Administrator
                </button>
              </div>
            </div>

            {/* Summary Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
              <div className="p-5 bg-slate-800/80 border border-slate-700/80 rounded-2xl shadow-sm">
                <div className="flex items-center justify-between text-slate-400 mb-2">
                  <span className="text-xs font-bold uppercase tracking-wider">Total Faculty</span>
                  <Users className="w-4 h-4 text-indigo-400" />
                </div>
                <div className="text-3xl font-extrabold text-white">{stats?.total_faculty ?? facultyList.length}</div>
                <p className="text-[11px] text-slate-400 mt-1">Registered instructors</p>
              </div>

              <div className="p-5 bg-slate-800/80 border border-slate-700/80 rounded-2xl shadow-sm">
                <div className="flex items-center justify-between text-slate-400 mb-2">
                  <span className="text-xs font-bold uppercase tracking-wider">Active Faculty</span>
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                </div>
                <div className="text-3xl font-extrabold text-emerald-400">{stats?.active_faculty ?? facultyList.filter(f => f.is_active).length}</div>
                <p className="text-[11px] text-slate-400 mt-1">Authorized for generation</p>
              </div>

              <div className="p-5 bg-slate-800/80 border border-slate-700/80 rounded-2xl shadow-sm">
                <div className="flex items-center justify-between text-slate-400 mb-2">
                  <span className="text-xs font-bold uppercase tracking-wider">Total Admins</span>
                  <ShieldCheck className="w-4 h-4 text-amber-400" />
                </div>
                <div className="text-3xl font-extrabold text-amber-300">{stats?.total_admins ?? adminList.length}</div>
                <p className="text-[11px] text-slate-400 mt-1">Authorized administrators</p>
              </div>

              <div className="p-5 bg-slate-800/80 border border-slate-700/80 rounded-2xl shadow-sm">
                <div className="flex items-center justify-between text-slate-400 mb-2">
                  <span className="text-xs font-bold uppercase tracking-wider">Total Papers</span>
                  <FileText className="w-4 h-4 text-indigo-400" />
                </div>
                <div className="text-3xl font-extrabold text-white">{stats?.total_papers ?? 0}</div>
                <p className="text-[11px] text-slate-400 mt-1">All examination papers</p>
              </div>

              <div className="p-5 bg-slate-800/80 border border-slate-700/80 rounded-2xl shadow-sm">
                <div className="flex items-center justify-between text-slate-400 mb-2">
                  <span className="text-xs font-bold uppercase tracking-wider">Total Sets</span>
                  <Layers className="w-4 h-4 text-sky-400" />
                </div>
                <div className="text-3xl font-extrabold text-sky-400">{stats?.total_sets ?? 0}</div>
                <p className="text-[11px] text-slate-400 mt-1">Distinct question sets</p>
              </div>
            </div>

            {/* Recent Activity Table */}
            <div className="bg-slate-800/90 border border-slate-700 rounded-3xl p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-base font-bold text-white">Recent Question Paper Generation Activity</h3>
                <button
                  onClick={() => setActiveTab('papers')}
                  className="text-xs font-semibold text-amber-400 hover:underline"
                >
                  View All Papers →
                </button>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-[11px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-700 bg-slate-900/50">
                    <tr>
                      <th className="py-3 px-4">Subject & Paper</th>
                      <th className="py-3 px-4">Faculty Author</th>
                      <th className="py-3 px-4">Examination</th>
                      <th className="py-3 px-4">Marks & Sets</th>
                      <th className="py-3 px-4">Generated At</th>
                      <th className="py-3 px-4 text-right">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-700/60">
                    {stats?.recent_activity.map((act) => (
                      <tr key={act.id} className="hover:bg-slate-700/40 transition">
                        <td className="py-3.5 px-4 font-semibold text-white">
                          <div>{act.subject_name}</div>
                          <div className="text-[10px] text-slate-400 font-normal">{act.title}</div>
                        </td>
                        <td className="py-3.5 px-4 text-slate-300">{act.faculty_name}</td>
                        <td className="py-3.5 px-4 text-slate-300">{act.examination_name}</td>
                        <td className="py-3.5 px-4 text-slate-300">
                          {act.total_marks} Marks ({act.num_sets} Sets)
                        </td>
                        <td className="py-3.5 px-4 text-slate-400">
                          {act.created_at ? new Date(act.created_at).toLocaleString() : 'N/A'}
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <span className="px-2.5 py-1 rounded-full text-[10px] font-bold bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 uppercase">
                            {act.status}
                          </span>
                        </td>
                      </tr>
                    ))}
                    {(!stats?.recent_activity || stats.recent_activity.length === 0) && (
                      <tr>
                        <td colSpan={6} className="py-8 text-center text-slate-500">
                          No recent question papers generated yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* 2. USER & ROLE MANAGEMENT TAB (Admin / Faculty / Moderator) */}
        {activeTab === 'faculty' && (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h2 className="text-2xl font-extrabold text-white">User & Role Management</h2>
                <p className="text-xs text-slate-400 mt-1">
                  Manage accounts, assign three roles (<span className="text-amber-400 font-bold">Admin</span>, <span className="text-indigo-400 font-bold">Faculty</span>, <span className="text-teal-400 font-bold">Moderator</span>), and control moderator access.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2.5 self-start sm:self-auto">
                <button
                  onClick={() => {
                    setIsBulkFacultyOpen(true);
                    setModalError('');
                    setBulkUploadResult(null);
                    setBulkPreviewRows([]);
                    setBulkCsvFile(null);
                  }}
                  className="px-4 py-2.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl text-xs font-bold flex items-center gap-2 shadow-md transition"
                  title="Upload CSV to create multiple faculty accounts in one step"
                >
                  <Upload className="w-4 h-4" /> Bulk Upload Faculty (CSV)
                </button>
                <button
                  onClick={() => {
                    setIsCreateFacultyOpen(true);
                    setModalError('');
                  }}
                  className="px-4 py-2.5 bg-amber-400 hover:bg-amber-300 text-slate-950 rounded-xl text-xs font-bold flex items-center gap-2 shadow-md transition"
                >
                  <Plus className="w-4 h-4" /> Create User Account
                </button>
              </div>
            </div>

            {/* Search Bar */}
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-4 top-3.5" />
              <input
                type="text"
                placeholder="Search by name, User ID, department, or email..."
                value={facultySearch}
                onChange={(e) => setFacultySearch(e.target.value)}
                className="w-full pl-11 pr-4 py-3 bg-slate-800/90 border border-slate-700 rounded-2xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
              />
            </div>

            {/* User & Role Management Table */}
            <div className="bg-slate-800/90 border border-slate-700 rounded-3xl overflow-hidden shadow-xl">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-[11px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-700 bg-slate-900/60">
                    <tr>
                      <th className="py-3.5 px-4 w-12">S. No.</th>
                      <th className="py-3.5 px-4">User Name & Email</th>
                      <th className="py-3.5 px-4">User ID</th>
                      <th className="py-3.5 px-4">Department</th>
                      <th className="py-3.5 px-4">Assigned Roles (3 Checkboxes)</th>
                      <th className="py-3.5 px-4 text-center">Moderator Access</th>
                      <th className="py-3.5 px-4">Status</th>
                      <th className="py-3.5 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-700/60">
                    {filteredFaculty.map((f: any, idx) => {
                      const rolesList: string[] = (Array.isArray(f.roles)
                        ? f.roles
                        : (f.roles || f.role || 'faculty').split(',')
                      ).map((r: string) => r.trim().toLowerCase());

                      const isAdminRole = rolesList.includes('admin') || f.role === 'admin';
                      const isFacultyRole = rolesList.includes('faculty') || f.role === 'faculty';
                      const isModeratorRole = rolesList.includes('moderator') || f.role === 'moderator';

                      return (
                        <tr key={f.id} className="hover:bg-slate-700/30 transition">
                          <td className="py-3.5 px-4 text-slate-400 font-mono">{idx + 1}</td>
                          <td className="py-3.5 px-4 font-semibold text-white">
                            <div>{f.full_name}</div>
                            <div className="text-[11px] text-slate-400 font-normal">{f.email}</div>
                          </td>
                          <td className="py-3.5 px-4 font-mono font-bold text-amber-300">
                            {f.user_id || `USR${f.id.toString().padStart(3, '0')}`}
                          </td>
                          <td className="py-3.5 px-4 text-slate-300">{f.department || 'General'}</td>
                          
                          {/* 3 Role Checkboxes */}
                          <td className="py-3.5 px-4">
                            <div className="flex items-center gap-3">
                              <label className="flex items-center gap-1.5 cursor-pointer text-xs select-none">
                                <input
                                  type="checkbox"
                                  checked={isAdminRole}
                                  onChange={() => handleToggleUserRole(f, 'admin')}
                                  className="w-3.5 h-3.5 rounded border-slate-600 bg-slate-900 text-amber-500 focus:ring-amber-400"
                                />
                                <span className={isAdminRole ? "text-amber-300 font-bold" : "text-slate-500"}>Admin</span>
                              </label>

                              <label className="flex items-center gap-1.5 cursor-pointer text-xs select-none">
                                <input
                                  type="checkbox"
                                  checked={isFacultyRole}
                                  onChange={() => handleToggleUserRole(f, 'faculty')}
                                  className="w-3.5 h-3.5 rounded border-slate-600 bg-slate-900 text-indigo-500 focus:ring-indigo-400"
                                />
                                <span className={isFacultyRole ? "text-indigo-300 font-bold" : "text-slate-500"}>Faculty</span>
                              </label>

                              <label className="flex items-center gap-1.5 cursor-pointer text-xs select-none">
                                <input
                                  type="checkbox"
                                  checked={isModeratorRole}
                                  onChange={() => handleToggleUserRole(f, 'moderator')}
                                  className="w-3.5 h-3.5 rounded border-slate-600 bg-slate-900 text-teal-500 focus:ring-teal-400"
                                />
                                <span className={isModeratorRole ? "text-teal-300 font-bold" : "text-slate-500"}>Moderator</span>
                              </label>
                            </div>
                          </td>

                          {/* Moderator Access Enable/Disable Toggle */}
                          <td className="py-3.5 px-4 text-center">
                            {isModeratorRole ? (
                              <button
                                onClick={() => handleToggleModeratorAccess(f)}
                                className={`px-2.5 py-1 rounded-full text-[10px] font-bold transition border ${
                                  f.moderator_enabled !== false
                                    ? 'bg-teal-500/20 text-teal-300 border-teal-500/40 hover:bg-teal-500/30'
                                    : 'bg-rose-500/20 text-rose-300 border-rose-500/40 hover:bg-rose-500/30'
                                }`}
                                title="Click to enable or disable Moderator access"
                              >
                                {f.moderator_enabled !== false ? '✓ Enabled' : '✕ Disabled'}
                              </button>
                            ) : (
                              <span className="text-slate-600 text-xs">—</span>
                            )}
                          </td>

                          {/* Account Status */}
                          <td className="py-3.5 px-4">
                            {f.is_active ? (
                              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span> Active
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30">
                                <span className="w-1.5 h-1.5 rounded-full bg-rose-400"></span> Disabled
                              </span>
                            )}
                          </td>

                          <td className="py-3.5 px-4 text-right">
                            <div className="flex items-center justify-end gap-1.5">
                              {/* Toggle Active / Disabled */}
                              <button
                                onClick={() => handleToggleStatus(f)}
                                title={f.is_active ? 'Disable Account' : 'Enable Account'}
                                className={`p-1.5 rounded-lg border transition ${
                                  f.is_active
                                    ? 'text-rose-400 hover:bg-rose-500/20 border-rose-500/30'
                                    : 'text-emerald-400 hover:bg-emerald-500/20 border-emerald-500/30'
                                }`}
                              >
                                {f.is_active ? <XCircle className="w-3.5 h-3.5" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                              </button>

                              {/* Edit */}
                              <button
                                onClick={() => {
                                  setSelectedFaculty(f);
                                  setEditForm({
                                    full_name: f.full_name,
                                    user_id: f.user_id || '',
                                    email: f.email,
                                    mobile_number: f.mobile_number || '',
                                    department: f.department || ''
                                  });
                                  setIsEditFacultyOpen(true);
                                  setModalError('');
                                }}
                                title="Edit User Details"
                                className="p-1.5 rounded-lg text-slate-300 hover:bg-slate-700 border border-slate-600 transition"
                              >
                                <Edit className="w-3.5 h-3.5" />
                              </button>

                              {/* Reset Password */}
                              <button
                                onClick={() => {
                                  setSelectedFaculty(f);
                                  setResetPwdInput('TempPass@2026');
                                  setIsResetPwdOpen(true);
                                  setModalError('');
                                }}
                                title="Reset Password"
                                className="p-1.5 rounded-lg text-amber-300 hover:bg-amber-500/20 border border-amber-500/30 transition"
                              >
                                <Key className="w-3.5 h-3.5" />
                              </button>

                              {/* Delete */}
                              <button
                                onClick={() => {
                                  setSelectedFaculty(f);
                                  setIsDeleteModalOpen(true);
                                }}
                                title="Delete Account"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/10 border border-slate-700 transition"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                    {filteredFaculty.length === 0 && (
                      <tr>
                        <td colSpan={8} className="py-10 text-center text-slate-500">
                          No accounts match the search criteria.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* MODERATOR MANAGEMENT TAB */}
        {activeTab === 'moderators' && (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h2 className="text-2xl font-extrabold text-white flex items-center gap-2">
                  <ShieldCheck className="w-6 h-6 text-teal-400" />
                  <span>Moderator Management</span>
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  Manage assigned examination paper moderators, inspect review throughput, and enable or disable portal access.
                </p>
              </div>
              <button
                onClick={loadDashboardData}
                className="flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-xl text-xs font-semibold self-start sm:self-auto transition"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
                <span>Refresh Moderators</span>
              </button>
            </div>

            {/* Search */}
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-4 top-3.5" />
              <input
                type="text"
                placeholder="Search moderators by name, department, or email..."
                value={moderatorSearch}
                onChange={(e) => setModeratorSearch(e.target.value)}
                className="w-full pl-11 pr-4 py-3 bg-slate-800/90 border border-slate-700 rounded-2xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>

            {/* Moderators Table */}
            <div className="bg-slate-800/90 border border-slate-700 rounded-3xl overflow-hidden shadow-xl">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-[11px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-700 bg-slate-900/60">
                    <tr>
                      <th className="py-3.5 px-4 w-12">S. No.</th>
                      <th className="py-3.5 px-4">Moderator Name</th>
                      <th className="py-3.5 px-4">User ID / Email</th>
                      <th className="py-3.5 px-4">Department</th>
                      <th className="py-3.5 px-4">Contact</th>
                      <th className="py-3.5 px-4 text-center">Approved Papers</th>
                      <th className="py-3.5 px-4">Account Status</th>
                      <th className="py-3.5 px-4 text-center">Moderator Portal Access</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-700/60 font-medium">
                    {filteredModerators.map((m: any, idx) => (
                      <tr key={m.id} className="hover:bg-slate-700/30 transition">
                        <td className="py-3.5 px-4 text-slate-400 font-mono">{idx + 1}</td>
                        <td className="py-3.5 px-4 font-bold text-white">{m.full_name}</td>
                        <td className="py-3.5 px-4">
                          <p className="font-mono text-teal-300 font-bold">{m.user_id || `MOD${m.id.toString().padStart(3, '0')}`}</p>
                          <p className="text-[11px] text-slate-400 font-normal">{m.email}</p>
                        </td>
                        <td className="py-3.5 px-4 text-slate-300">{m.department || 'N/A'}</td>
                        <td className="py-3.5 px-4 font-mono text-slate-300">{m.mobile_number || 'Not Set'}</td>
                        <td className="py-3.5 px-4 text-center">
                          <span className="font-mono text-teal-300 font-bold px-2.5 py-1 bg-teal-500/10 border border-teal-500/20 rounded-lg">
                            {m.approved_papers_count || 0} Papers
                          </span>
                        </td>
                        <td className="py-3.5 px-4">
                          {m.is_active ? (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                              Active Account
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30">
                              Disabled Account
                            </span>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-center">
                          <button
                            onClick={() => handleToggleModeratorAccess(m)}
                            className={`px-3 py-1.5 rounded-xl text-xs font-bold transition border ${
                              m.moderator_enabled !== false
                                ? 'bg-teal-500 text-slate-950 border-teal-400 font-extrabold shadow-sm hover:bg-teal-400'
                                : 'bg-rose-500/20 text-rose-300 border-rose-500/40 hover:bg-rose-500/30'
                            }`}
                            title="Toggle whether this moderator can log into the Moderator Portal"
                          >
                            {m.moderator_enabled !== false ? '✓ Enabled' : '✕ Disabled'}
                          </button>
                        </td>
                      </tr>
                    ))}
                    {filteredModerators.length === 0 && (
                      <tr>
                        <td colSpan={8} className="py-12 text-center text-slate-500">
                          No moderators registered yet. Assign the "Moderator" role in User & Role Management.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* APPROVED QUESTION PAPERS TAB (Level 3 Admin View) */}
        {activeTab === 'approved_papers' && (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h2 className="text-2xl font-extrabold text-white flex items-center gap-2">
                  <CheckCircle2 className="w-6 h-6 text-emerald-400" />
                  <span>Approved Question Papers</span>
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  Official repository of Level 2 moderator-approved and OTP-verified university examination papers.
                </p>
              </div>
              <button
                onClick={loadDashboardData}
                className="flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-xl text-xs font-semibold self-start sm:self-auto transition"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
                <span>Refresh Repository</span>
              </button>
            </div>

            {/* Search */}
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-4 top-3.5" />
              <input
                type="text"
                placeholder="Search approved papers by title, course, faculty, or moderator..."
                value={approvedSearch}
                onChange={(e) => setApprovedSearch(e.target.value)}
                className="w-full pl-11 pr-4 py-3 bg-slate-800/90 border border-slate-700 rounded-2xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-emerald-500"
              />
            </div>

            {/* Approved Papers Table */}
            <div className="bg-slate-800/90 border border-slate-700 rounded-3xl overflow-hidden shadow-xl">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-[11px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-700 bg-slate-900/60">
                    <tr>
                      <th className="py-3.5 px-4 w-12">S. No.</th>
                      <th className="py-3.5 px-4">Question Paper Title</th>
                      <th className="py-3.5 px-4">Course & Code</th>
                      <th className="py-3.5 px-4">Faculty Author</th>
                      <th className="py-3.5 px-4">Approved By (Moderator)</th>
                      <th className="py-3.5 px-4">Approval Date</th>
                      <th className="py-3.5 px-4 text-center">Marks / Sets</th>
                      <th className="py-3.5 px-4 text-right">Official Exports</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-700/60 font-medium">
                    {filteredApprovedPapers.map((p: any, idx) => (
                      <tr key={p.id} className="hover:bg-slate-700/30 transition">
                        <td className="py-3.5 px-4 text-slate-400 font-mono">{idx + 1}</td>
                        <td className="py-3.5 px-4">
                          <p className="font-bold text-white max-w-[220px] truncate" title={p.title}>{p.title}</p>
                          <p className="text-[10px] text-emerald-400 font-mono mt-0.5">OTP Verified Final</p>
                        </td>
                        <td className="py-3.5 px-4">
                          <p className="font-semibold text-slate-200">{p.course_name || p.subject_name}</p>
                          <p className="text-[10px] text-teal-400 font-mono">{p.course_code || 'CODE-N/A'}</p>
                        </td>
                        <td className="py-3.5 px-4 text-slate-300">{p.faculty_name}</td>
                        <td className="py-3.5 px-4 text-emerald-300 font-semibold">{p.approved_by_name || 'Moderator'}</td>
                        <td className="py-3.5 px-4 text-slate-400 font-mono text-[11px]">
                          {p.approved_at ? new Date(p.approved_at).toLocaleDateString() : 'N/A'}
                        </td>
                        <td className="py-3.5 px-4 text-center">
                          <span className="font-mono text-teal-300 font-bold">{p.total_marks}M</span>
                          <span className="text-slate-500 text-[10px] block">({p.num_sets || p.sets_count} sets)</span>
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            <a
                              href={apiClient.getBundleUrl(p.id, 'pdf')}
                              target="_blank"
                              rel="noreferrer"
                              className="px-2.5 py-1.5 rounded-lg bg-emerald-500/20 text-emerald-300 hover:bg-emerald-500/30 border border-emerald-500/40 font-bold text-[11px] flex items-center gap-1 transition"
                            >
                              <Download className="w-3.5 h-3.5" /> PDF
                            </a>
                            <a
                              href={apiClient.getBundleUrl(p.id, 'docx')}
                              target="_blank"
                              rel="noreferrer"
                              className="px-2.5 py-1.5 rounded-lg bg-indigo-500/20 text-indigo-300 hover:bg-indigo-500/30 border border-indigo-500/40 font-bold text-[11px] flex items-center gap-1 transition"
                            >
                              <Download className="w-3.5 h-3.5" /> DOCX
                            </a>
                          </div>
                        </td>
                      </tr>
                    ))}
                    {filteredApprovedPapers.length === 0 && (
                      <tr>
                        <td colSpan={8} className="py-12 text-center text-slate-500">
                          No approved question papers available yet. Only papers that are officially signed off by a Moderator appear here.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* 3. ALL GENERATED PAPERS TAB */}
        {activeTab === 'papers' && (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h2 className="text-2xl font-extrabold text-white">All Generated Question Papers</h2>
                <p className="text-xs text-slate-400 mt-1">
                  Centralized repository of all examination papers across academic departments
                </p>
              </div>
            </div>

            {/* Filters & Search */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="text"
                  placeholder="Search by course, faculty, or code..."
                  value={paperSearch}
                  onChange={(e) => setPaperSearch(e.target.value)}
                  className="w-full pl-10 pr-4 py-2.5 bg-slate-800 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
              </div>

              <div>
                <input
                  type="text"
                  placeholder="Filter by Semester (e.g. V, IV)..."
                  value={paperSemesterFilter}
                  onChange={(e) => setPaperSemesterFilter(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-slate-800 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
              </div>

              <div>
                <select
                  value={paperExamTypeFilter}
                  onChange={(e) => setPaperExamTypeFilter(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-slate-800 border border-slate-700 rounded-xl text-xs text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                >
                  <option value="">All Examination Types</option>
                  <option value="End-Semester Examination">End-Semester Examination</option>
                  <option value="Mid-Semester Examination">Mid-Semester Examination</option>
                  <option value="Internal Assessment">Internal Assessment</option>
                  <option value="Model Examination">Model Examination</option>
                </select>
              </div>
            </div>

            {/* Question Papers Table */}
            <div className="bg-slate-800/90 border border-slate-700 rounded-3xl overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-[11px] font-bold text-slate-400 uppercase tracking-wider border-b border-slate-700 bg-slate-900/60">
                    <tr>
                      <th className="py-3.5 px-3">S. No.</th>
                      <th className="py-3.5 px-3">Faculty Name</th>
                      <th className="py-3.5 px-3">Course & Code</th>
                      <th className="py-3.5 px-3">Department & Program</th>
                      <th className="py-3.5 px-3">Sem / AY</th>
                      <th className="py-3.5 px-3">Exam Type</th>
                      <th className="py-3.5 px-3">L-T-P-C</th>
                      <th className="py-3.5 px-3">Weightage</th>
                      <th className="py-3.5 px-3">Marks</th>
                      <th className="py-3.5 px-3">Time</th>
                      <th className="py-3.5 px-3">Sets</th>
                      <th className="py-3.5 px-3">Generated Date</th>
                      <th className="py-3.5 px-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-700/60">
                    {filteredPapers.map((p) => (
                      <tr key={p.id} className="hover:bg-slate-700/30 transition">
                        <td className="py-3.5 px-3 text-slate-400 font-mono">{p.s_no}</td>
                        <td className="py-3.5 px-3 font-semibold text-white">{p.faculty_name}</td>
                        <td className="py-3.5 px-3">
                          <div className="font-semibold text-indigo-300">{p.course_name}</div>
                          <div className="font-mono text-[10px] text-slate-400">{p.course_code}</div>
                        </td>
                        <td className="py-3.5 px-3 text-slate-300">
                          <div>{p.department}</div>
                          <div className="text-[10px] text-slate-400">{p.program_name}</div>
                        </td>
                        <td className="py-3.5 px-3 text-slate-300">
                          <div>{p.semester}</div>
                          <div className="text-[10px] text-slate-400">{p.academic_year}</div>
                        </td>
                        <td className="py-3.5 px-3 text-slate-300">{p.examination_type}</td>
                        <td className="py-3.5 px-3 font-mono text-slate-300">
                          {p.l}-{p.t}-{p.p}-{p.c}
                        </td>
                        <td className="py-3.5 px-3 text-slate-300">{p.weightage}</td>
                        <td className="py-3.5 px-3 font-bold text-amber-300">{p.examination_marks}M</td>
                        <td className="py-3.5 px-3 text-slate-300">{p.time_duration}m</td>
                        <td className="py-3.5 px-3 font-semibold text-sky-300">{p.set_number}</td>
                        <td className="py-3.5 px-3 text-slate-400 whitespace-nowrap">{p.generated_date}</td>
                        <td className="py-3.5 px-3 text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            {/* Preview Modal Button */}
                            <button
                              onClick={() => {
                                setSelectedPaper(p);
                                setIsPreviewPaperOpen(true);
                              }}
                              className="px-2.5 py-1.5 rounded-lg bg-indigo-500/20 text-indigo-300 hover:bg-indigo-500/30 border border-indigo-500/40 text-[11px] font-semibold flex items-center gap-1 transition"
                            >
                              <Eye className="w-3 h-3" /> Preview
                            </button>

                            {/* Download First Set PDF */}
                            {p.sets && p.sets.length > 0 && (
                              <a
                                href={apiClient.getExportUrl(p.id, p.sets[0].id, 'pdf')}
                                target="_blank"
                                rel="noreferrer"
                                className="px-2.5 py-1.5 rounded-lg bg-amber-400/20 text-amber-300 hover:bg-amber-400/30 border border-amber-400/40 text-[11px] font-semibold flex items-center gap-1 transition"
                              >
                                <Download className="w-3 h-3" /> PDF
                              </a>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                    {filteredPapers.length === 0 && (
                      <tr>
                        <td colSpan={13} className="py-12 text-center text-slate-500">
                          No question papers match the filters or search criteria.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* 4. ADMINISTRATOR MANAGEMENT TAB */}
        {activeTab === 'admins' && (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h2 className="text-2xl font-extrabold text-white">Administrator Management</h2>
                <p className="text-xs text-slate-400 mt-1">
                  Institutional examination authorities and portal administrators. Configure permissions, statuses, and credentials.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2.5 self-start sm:self-auto">
                <button
                  type="button"
                  onClick={() => {
                    const newMode = !adminSelectionMode;
                    setAdminSelectionMode(newMode);
                    if (!newMode) setSelectedAdminIds([]);
                  }}
                  className={`px-3.5 py-2.5 rounded-xl text-xs font-bold flex items-center gap-2 transition ${
                    adminSelectionMode
                      ? 'bg-amber-400 text-slate-950 shadow-md'
                      : 'bg-slate-800 text-slate-200 border border-slate-700 hover:bg-slate-700'
                  }`}
                  title="Toggle checkboxes to perform batch actions on administrators"
                >
                  <CheckSquare className="w-4 h-4" />
                  <span>{adminSelectionMode ? 'Hide Checkboxes' : 'Select / Batch Actions'}</span>
                </button>
                <button
                  onClick={() => {
                    setIsCreateAdminOpen(true);
                    setModalError('');
                  }}
                  className="px-4 py-2.5 bg-gradient-to-r from-amber-400 to-amber-500 hover:from-amber-300 hover:to-amber-400 text-slate-950 rounded-xl text-xs font-bold flex items-center gap-2 shadow-lg shadow-amber-400/20 transition"
                >
                  <Plus className="w-4 h-4" /> Create New Administrator
                </button>
              </div>
            </div>

            {/* Batch Action Toolbar */}
            {adminSelectionMode && (
              <div className="p-4 bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 border-2 border-amber-400/40 rounded-2xl flex flex-wrap items-center justify-between gap-3 shadow-xl">
                <div className="flex items-center gap-3">
                  <span className="px-3 py-1 rounded-lg bg-amber-400/20 text-amber-300 border border-amber-400/40 font-mono font-bold text-xs">
                    {selectedAdminIds.length} of {selectableAdmins.length} Selected
                  </span>
                  <span className="text-xs text-slate-300 hidden sm:inline">
                    Select administrators to activate, enable, disable, or delete in batch.
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={selectedAdminIds.length === 0 || isBulkActionLoading}
                    onClick={() => handleBulkAdminAction('activate')}
                    className="px-3.5 py-1.5 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white flex items-center gap-1.5 shadow-sm transition disabled:opacity-40"
                    title="Activate and enable all selected administrator accounts"
                  >
                    <UserCheck className="w-3.5 h-3.5" />
                    <span>Active / Enable</span>
                  </button>
                  <button
                    type="button"
                    disabled={selectedAdminIds.length === 0 || isBulkActionLoading}
                    onClick={() => handleBulkAdminAction('deactivate')}
                    className="px-3.5 py-1.5 rounded-xl text-xs font-bold bg-amber-600 hover:bg-amber-500 text-white flex items-center gap-1.5 shadow-sm transition disabled:opacity-40"
                    title="Disable all selected administrator accounts"
                  >
                    <UserX className="w-3.5 h-3.5" />
                    <span>Disable</span>
                  </button>
                  <button
                    type="button"
                    disabled={selectedAdminIds.length === 0 || isBulkActionLoading}
                    onClick={() => handleBulkAdminAction('delete')}
                    className="px-3.5 py-1.5 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white flex items-center gap-1.5 shadow-sm transition disabled:opacity-40"
                    title="Delete all selected administrator accounts"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>Delete</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setSelectedAdminIds([])}
                    className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white transition"
                  >
                    Clear
                  </button>
                </div>
              </div>
            )}

            <div className="bg-slate-800/80 border border-slate-700/80 rounded-3xl overflow-hidden shadow-xl">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-900/80 text-slate-400 font-bold uppercase tracking-wider border-b border-slate-700/80 text-[11px]">
                    <tr>
                      {adminSelectionMode && (
                        <th className="py-4 px-4 w-12 text-center">
                          <input
                            type="checkbox"
                            checked={selectableAdmins.length > 0 && selectedAdminIds.length === selectableAdmins.length}
                            onChange={(e) => handleSelectAllAdmins(e.target.checked)}
                            className="w-4 h-4 rounded text-amber-500 bg-slate-800 border-slate-700 focus:ring-amber-400 cursor-pointer"
                            title="Select all non-primary administrators"
                          />
                        </th>
                      )}
                      <th className="py-4 px-4 w-14">S. No.</th>
                      <th className="py-4 px-4">Administrator Name</th>
                      <th className="py-4 px-4">Admin User ID</th>
                      <th className="py-4 px-4">Official Email</th>
                      <th className="py-4 px-4">Mobile (for OTP)</th>
                      <th className="py-4 px-4">Department / Cell</th>
                      <th className="py-4 px-4">Status</th>
                      <th className="py-4 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-700/60 font-medium">
                    {adminList.map((adm, index) => {
                      const isCurrent = adm.id === user?.id;
                      const isProtected = adm.is_primary_admin || adm.user_id === 'ADM001';
                      const isSelected = selectedAdminIds.includes(adm.id);

                      return (
                        <tr key={adm.id} className={`hover:bg-slate-750 transition ${isSelected ? 'bg-amber-500/10' : ''}`}>
                          {adminSelectionMode && (
                            <td className="py-3.5 px-4 text-center">
                              {isProtected || isCurrent ? (
                                <span className="text-[10px] text-slate-600" title="Protected account">—</span>
                              ) : (
                                <input
                                  type="checkbox"
                                  checked={isSelected}
                                  onChange={() => handleToggleSelectAdmin(adm.id)}
                                  className="w-4 h-4 rounded text-amber-500 bg-slate-800 border-slate-700 focus:ring-amber-400 cursor-pointer"
                                />
                              )}
                            </td>
                          )}
                          <td className="py-3.5 px-4 text-slate-400">{index + 1}</td>
                          <td className="py-3.5 px-4 font-bold text-white flex items-center gap-2">
                            <div className="w-7 h-7 rounded-lg bg-amber-400/20 border border-amber-400/40 text-amber-300 flex items-center justify-center font-bold text-xs">
                              {adm.full_name?.charAt(0) || 'A'}
                            </div>
                            <span>{adm.full_name}</span>
                            {isCurrent && (
                              <span className="px-1.5 py-0.5 rounded text-[10px] bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 font-semibold">
                                You
                              </span>
                            )}
                            {adm.is_primary_admin && (
                              <span className="px-1.5 py-0.5 rounded text-[10px] bg-amber-500/20 text-amber-300 border border-amber-500/30 font-semibold">
                                Primary
                              </span>
                            )}
                          </td>
                          <td className="py-3.5 px-4 font-mono font-bold text-amber-300">{adm.user_id}</td>
                          <td className="py-3.5 px-4 text-slate-300">{adm.email}</td>
                          <td className="py-3.5 px-4 font-mono text-slate-300">{adm.mobile_number || '—'}</td>
                          <td className="py-3.5 px-4 text-slate-300">{adm.department || 'Examination Cell'}</td>
                          <td className="py-3.5 px-4">
                            <button
                              type="button"
                              disabled={isProtected || isCurrent}
                              onClick={() => handleToggleAdminStatus(adm)}
                              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold border transition ${
                                adm.is_active
                                  ? 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30 hover:bg-rose-500/20 hover:text-rose-400 hover:border-rose-500/30'
                                  : 'bg-rose-500/20 text-rose-400 border-rose-500/30 hover:bg-emerald-500/20 hover:text-emerald-400 hover:border-emerald-500/30'
                              } ${isProtected || isCurrent ? 'opacity-80 cursor-default' : 'cursor-pointer'}`}
                              title={isProtected || isCurrent ? 'Protected account' : 'Click to toggle Active / Disabled'}
                            >
                              {adm.is_active ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                              <span>{adm.is_active ? 'Active' : 'Disabled'}</span>
                            </button>
                          </td>
                          <td className="py-3.5 px-4 text-right">
                            <div className="flex items-center justify-end gap-1">
                              {/* Edit Admin */}
                              <button
                                onClick={() => handleStartEditAdmin(adm)}
                                className="p-1.5 rounded-lg text-slate-400 hover:text-amber-300 hover:bg-slate-700/60 transition"
                                title="Edit administrator details"
                              >
                                <Edit className="w-3.5 h-3.5" />
                              </button>

                              {/* Reset Password */}
                              <button
                                onClick={() => handleStartResetAdminPwd(adm)}
                                className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-300 hover:bg-slate-700/60 transition"
                                title="Reset administrator password"
                              >
                                <Key className="w-3.5 h-3.5" />
                              </button>

                              {/* Delete Admin */}
                              <button
                                disabled={isProtected || isCurrent}
                                onClick={() => handleStartDeleteAdmin(adm)}
                                className={`p-1.5 rounded-lg transition ${
                                  isProtected || isCurrent
                                    ? 'text-slate-600 cursor-not-allowed'
                                    : 'text-slate-400 hover:text-rose-400 hover:bg-slate-700/60'
                                }`}
                                title={isProtected || isCurrent ? 'Cannot delete primary or current admin' : 'Delete administrator'}
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                    {adminList.length === 0 && (
                      <tr>
                        <td colSpan={adminSelectionMode ? 9 : 8} className="py-12 text-center text-slate-500">
                          No administrators found.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* 5. SETTINGS TAB */}
        {activeTab === 'settings' && (
          <div className="max-w-2xl space-y-6">
            <h2 className="text-2xl font-extrabold text-white">Administrator Account Settings</h2>
            <div className="p-6 bg-slate-800 border border-slate-700 rounded-3xl space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-400 mb-1">Administrator User ID</label>
                <div className="text-sm font-mono font-bold text-amber-300">{user?.user_id || 'ADM001'}</div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-400 mb-1">Official Name</label>
                <div className="text-sm font-semibold text-white">{user?.full_name}</div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-400 mb-1">Email</label>
                <div className="text-sm text-slate-300">{user?.email}</div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-400 mb-1">Mobile Number (for OTP)</label>
                <div className="text-sm font-mono text-slate-300">{user?.mobile_number || 'Not Configured'}</div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-400 mb-1">Institution</label>
                <div className="text-sm text-slate-300">{user?.institute_name}</div>
              </div>
            </div>
          </div>
        )}
      </main>

      {/* MODAL: CREATE FACULTY ACCOUNT */}
      {isCreateFacultyOpen && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-3xl max-w-lg w-full p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3 border-b border-slate-700 mb-4">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Users className="w-5 h-5 text-amber-400" /> Create Faculty Account
              </h3>
              <button onClick={() => setIsCreateFacultyOpen(false)} className="text-slate-400 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            {modalError && (
              <div className="mb-4 p-3 bg-rose-500/20 border border-rose-500/40 rounded-xl text-xs text-rose-300">
                {modalError}
              </div>
            )}

            <form onSubmit={handleCreateFaculty} className="space-y-3.5">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Faculty Full Name</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Dr. Ramesh Sharma / Vaishnavi K"
                  value={facultyForm.faculty_name}
                  onChange={(e) => setFacultyForm({ ...facultyForm, faculty_name: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Faculty / User ID</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. FAC004 / 2026CSE01"
                    value={facultyForm.faculty_id}
                    onChange={(e) => setFacultyForm({ ...facultyForm, faculty_id: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Department</label>
                  <input
                    type="text"
                    required
                    value={facultyForm.department}
                    onChange={(e) => setFacultyForm({ ...facultyForm, department: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Official Email</label>
                  <input
                    type="email"
                    required
                    placeholder="faculty@university.edu"
                    value={facultyForm.email}
                    onChange={(e) => setFacultyForm({ ...facultyForm, email: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Mobile (for OTP)</label>
                  <input
                    type="text"
                    required
                    placeholder="+91 9876543210"
                    value={facultyForm.mobile_number}
                    onChange={(e) => setFacultyForm({ ...facultyForm, mobile_number: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Initial Temporary Password</label>
                <input
                  type="text"
                  required
                  value={facultyForm.initial_password}
                  onChange={(e) => setFacultyForm({ ...facultyForm, initial_password: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs font-mono text-amber-300 focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
                <p className="text-[10px] text-slate-400 mt-1">
                  The faculty member will be required to change this password on their first login.
                </p>
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-slate-700">
                <button
                  type="button"
                  onClick={() => setIsCreateFacultyOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-400 hover:bg-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 bg-amber-400 hover:bg-amber-300 text-slate-950 rounded-xl text-xs font-bold shadow-md transition"
                >
                  Create Faculty Account
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: EDIT FACULTY */}
      {isEditFacultyOpen && selectedFaculty && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-3xl max-w-md w-full p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3 border-b border-slate-700 mb-4">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Edit className="w-4 h-4 text-amber-400" /> Edit Faculty Details
              </h3>
              <button onClick={() => setIsEditFacultyOpen(false)} className="text-slate-400 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            {modalError && (
              <div className="mb-4 p-3 bg-rose-500/20 border border-rose-500/40 rounded-xl text-xs text-rose-300">
                {modalError}
              </div>
            )}

            <form onSubmit={handleEditSubmit} className="space-y-3.5">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={editForm.full_name}
                  onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">User ID</label>
                <input
                  type="text"
                  required
                  value={editForm.user_id}
                  onChange={(e) => setEditForm({ ...editForm, user_id: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Email</label>
                <input
                  type="email"
                  required
                  value={editForm.email}
                  onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Mobile Number</label>
                <input
                  type="text"
                  required
                  value={editForm.mobile_number}
                  onChange={(e) => setEditForm({ ...editForm, mobile_number: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Department</label>
                <input
                  type="text"
                  required
                  value={editForm.department}
                  onChange={(e) => setEditForm({ ...editForm, department: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white"
                />
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-slate-700">
                <button
                  type="button"
                  onClick={() => setIsEditFacultyOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-400 hover:bg-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 bg-amber-400 hover:bg-amber-300 text-slate-950 rounded-xl text-xs font-bold"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: RESET PASSWORD */}
      {isResetPwdOpen && selectedFaculty && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-3xl max-w-sm w-full p-6 shadow-2xl">
            <h3 className="text-base font-bold text-white mb-2 flex items-center gap-2">
              <Key className="w-4 h-4 text-amber-400" /> Reset Password
            </h3>
            <p className="text-xs text-slate-400 mb-4">
              Set temporary password for <span className="text-white font-semibold">{selectedFaculty.full_name}</span>.
            </p>

            <form onSubmit={handleResetPassword} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">New Temporary Password</label>
                <input
                  type="text"
                  required
                  value={resetPwdInput}
                  onChange={(e) => setResetPwdInput(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs font-mono text-amber-300"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsResetPwdOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs text-slate-400"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-amber-400 hover:bg-amber-300 text-slate-950 rounded-xl text-xs font-bold"
                >
                  Apply Reset
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: CONFIRM DELETE */}
      {isDeleteModalOpen && selectedFaculty && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-3xl max-w-md w-full p-6 shadow-2xl">
            <div className="flex items-center gap-3 text-rose-400 mb-3">
              <AlertTriangle className="w-6 h-6" />
              <h3 className="text-base font-bold text-white">Delete Faculty Account?</h3>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed mb-4">
              Are you sure you want to delete the account of{' '}
              <span className="font-bold text-white">{selectedFaculty.full_name}</span> ({selectedFaculty.user_id})?
            </p>
            <div className="p-3 bg-indigo-500/10 border border-indigo-500/20 rounded-xl text-[11px] text-indigo-300 mb-5">
              <span className="font-bold">Historical Record Retention Policy:</span> All question papers generated by this
              faculty member will remain permanently preserved and downloadable in the institutional repository.
            </div>

            <div className="flex justify-end gap-2">
              <button
                onClick={() => setIsDeleteModalOpen(false)}
                className="px-4 py-2 rounded-xl text-xs text-slate-400 hover:bg-slate-700"
              >
                Cancel
              </button>
              <button
                onClick={handleDeleteFaculty}
                className="px-5 py-2 bg-rose-500 hover:bg-rose-400 text-white rounded-xl text-xs font-bold transition shadow-md"
              >
                Confirm Account Deletion
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: PREVIEW PAPER */}
      {isPreviewPaperOpen && selectedPaper && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-3xl max-w-3xl w-full p-6 shadow-2xl max-h-[85vh] flex flex-col">
            <div className="flex items-center justify-between pb-3 border-b border-slate-700">
              <div>
                <h3 className="text-base font-bold text-white">{selectedPaper.course_name}</h3>
                <p className="text-xs text-slate-400">{selectedPaper.examination_name} ({selectedPaper.examination_type})</p>
              </div>
              <button onClick={() => setIsPreviewPaperOpen(false)} className="text-slate-400 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="my-4 p-4 bg-slate-900 rounded-2xl border border-slate-700/80 grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div>
                <span className="text-slate-400 block text-[10px] uppercase">Faculty Author</span>
                <span className="font-semibold text-white">{selectedPaper.faculty_name}</span>
              </div>
              <div>
                <span className="text-slate-400 block text-[10px] uppercase">Course Code</span>
                <span className="font-mono text-amber-300 font-bold">{selectedPaper.course_code}</span>
              </div>
              <div>
                <span className="text-slate-400 block text-[10px] uppercase">Structure (L-T-P-C)</span>
                <span className="font-mono text-white">{selectedPaper.l}-{selectedPaper.t}-{selectedPaper.p}-{selectedPaper.c}</span>
              </div>
              <div>
                <span className="text-slate-400 block text-[10px] uppercase">Max Marks & Time</span>
                <span className="font-bold text-white">{selectedPaper.examination_marks}M / {selectedPaper.time_duration} mins</span>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto space-y-3 pr-2">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">Available Examination Sets:</h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {selectedPaper.sets.map((set) => (
                  <div key={set.id} className="p-4 bg-slate-900 border border-slate-700/80 rounded-2xl flex items-center justify-between">
                    <div>
                      <span className="text-xs font-bold text-white block">{set.label}</span>
                      <span className="text-[11px] text-slate-400">{set.marks} Total Marks</span>
                    </div>
                    <div className="flex gap-2">
                      <a
                        href={apiClient.getExportUrl(selectedPaper.id, set.id, 'pdf')}
                        target="_blank"
                        rel="noreferrer"
                        className="px-3 py-1.5 rounded-xl bg-amber-400 text-slate-950 font-bold text-xs flex items-center gap-1.5 hover:bg-amber-300 transition"
                      >
                        <Download className="w-3.5 h-3.5" /> PDF
                      </a>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="pt-3 border-t border-slate-700 flex justify-between items-center text-xs">
              <a
                href={apiClient.getBundleUrl(selectedPaper.id, 'pdf')}
                target="_blank"
                rel="noreferrer"
                className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl font-bold flex items-center gap-2"
              >
                <Download className="w-3.5 h-3.5" /> Download All Sets (ZIP)
              </a>
              <button
                onClick={() => setIsPreviewPaperOpen(false)}
                className="px-4 py-2 bg-slate-700 hover:bg-slate-600 rounded-xl text-slate-300 font-semibold"
              >
                Close Preview
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: CREATE ADMINISTRATOR ACCOUNT */}
      {isCreateAdminOpen && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-3xl max-w-lg w-full p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3 border-b border-slate-700 mb-4">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <ShieldCheck className="w-5 h-5 text-amber-400" /> Create Administrator Account
              </h3>
              <button onClick={() => setIsCreateAdminOpen(false)} className="text-slate-400 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            {modalError && (
              <div className="mb-4 p-3 bg-rose-500/20 border border-rose-500/40 rounded-xl text-xs text-rose-300">
                {modalError}
              </div>
            )}

            <form onSubmit={handleCreateAdmin} className="space-y-3.5 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Admin User ID *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. ADM002"
                    value={adminForm.user_id}
                    onChange={(e) => setAdminForm({ ...adminForm, user_id: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white font-mono focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Full Name *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Dr. K. Srinivasan"
                    value={adminForm.full_name}
                    onChange={(e) => setAdminForm({ ...adminForm, full_name: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Official Email *</label>
                  <input
                    type="email"
                    required
                    placeholder="coe@university.edu"
                    value={adminForm.email}
                    onChange={(e) => setAdminForm({ ...adminForm, email: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Mobile Number (for OTP) *</label>
                  <input
                    type="text"
                    required
                    placeholder="+91 9876543200"
                    value={adminForm.mobile_number}
                    onChange={(e) => setAdminForm({ ...adminForm, mobile_number: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Institution</label>
                  <input
                    type="text"
                    required
                    value={adminForm.institute_name}
                    onChange={(e) => setAdminForm({ ...adminForm, institute_name: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Department / Cell</label>
                  <input
                    type="text"
                    required
                    value={adminForm.department}
                    onChange={(e) => setAdminForm({ ...adminForm, department: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-slate-300 font-semibold mb-1">Initial Password *</label>
                <input
                  type="password"
                  required
                  placeholder="••••••••••••"
                  value={adminForm.password}
                  onChange={(e) => setAdminForm({ ...adminForm, password: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
              </div>

              <div className="pt-3 border-t border-slate-700 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setIsCreateAdminOpen(false)}
                  className="px-4 py-2 bg-slate-700 hover:bg-slate-600 text-slate-300 rounded-xl font-semibold transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold rounded-xl shadow-md transition"
                >
                  Create Administrator
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: BULK FACULTY CREATION (CSV UPLOAD) */}
      {isBulkFacultyOpen && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-3xl max-w-2xl w-full p-6 shadow-2xl max-h-[90vh] flex flex-col">
            <div className="flex items-center justify-between pb-3 border-b border-slate-700 mb-4">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-indigo-600/30 border border-indigo-500/40 text-indigo-400 flex items-center justify-center">
                  <Upload className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-white">Bulk Faculty Creation via CSV</h3>
                  <p className="text-xs text-slate-400">Upload a spreadsheet to register multiple faculty accounts in one step</p>
                </div>
              </div>
              <button
                onClick={() => {
                  setIsBulkFacultyOpen(false);
                  setBulkUploadResult(null);
                  setBulkCsvFile(null);
                  setBulkPreviewRows([]);
                }}
                className="text-slate-400 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {modalError && (
              <div className="mb-4 p-3 bg-rose-500/20 border border-rose-500/40 rounded-xl text-xs text-rose-300">
                {modalError}
              </div>
            )}

            {bulkUploadResult && (
              <div className="mb-4 p-4 rounded-2xl border text-xs space-y-2 bg-slate-900 border-slate-700">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-emerald-400 flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4" /> Successfully Created: {bulkUploadResult.created_count} Accounts
                  </span>
                  {bulkUploadResult.skipped_count > 0 && (
                    <span className="font-bold text-amber-400">
                      Skipped: {bulkUploadResult.skipped_count}
                    </span>
                  )}
                </div>
                {bulkUploadResult.errors.length > 0 && (
                  <div className="mt-2 max-h-32 overflow-y-auto space-y-1 text-[11px] text-rose-300 bg-rose-950/40 p-2.5 rounded-xl border border-rose-800/40">
                    <div className="font-bold text-rose-200 mb-1">Upload Notices / Skipped Rows:</div>
                    {bulkUploadResult.errors.map((err, i) => (
                      <div key={i}>• {err}</div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <div className="space-y-4 overflow-y-auto pr-1 flex-1">
              {/* CSV Template Download Action */}
              <div className="p-4 bg-slate-900/80 border border-slate-700/80 rounded-2xl flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <FileSpreadsheet className="w-6 h-6 text-amber-400 shrink-0" />
                  <div>
                    <h4 className="text-xs font-bold text-white">Download Sample CSV Template</h4>
                    <p className="text-[11px] text-slate-400">
                      Standard format with headers: faculty_name, faculty_id, email, mobile_number, department, initial_password
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleDownloadCsvTemplate}
                  className="px-3.5 py-1.5 bg-slate-800 hover:bg-slate-700 text-amber-300 hover:text-amber-200 border border-slate-600 rounded-xl text-xs font-bold flex items-center gap-1.5 shrink-0 transition cursor-pointer"
                >
                  <Download className="w-3.5 h-3.5" /> Sample CSV
                </button>
              </div>

              {/* File Dropzone */}
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">Select or Drop CSV File</label>
                <div className="border-2 border-dashed border-slate-600 hover:border-indigo-400 rounded-2xl p-6 text-center bg-slate-900/50 hover:bg-slate-900 transition">
                  <input
                    type="file"
                    accept=".csv,.txt"
                    onChange={handleCsvFileChange}
                    className="hidden"
                    id="bulk-csv-input"
                  />
                  <label htmlFor="bulk-csv-input" className="cursor-pointer space-y-2 block">
                    <Upload className="w-8 h-8 text-indigo-400 mx-auto" />
                    <div className="text-xs font-bold text-white">
                      {bulkCsvFile ? bulkCsvFile.name : 'Click to select CSV spreadsheet'}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      {bulkCsvFile
                        ? `${(bulkCsvFile.size / 1024).toFixed(1)} KB • Click to change file`
                        : 'Supports UTF-8 comma-separated CSV with standard headers'}
                    </div>
                  </label>
                </div>
              </div>

              {/* Preview of rows if available */}
              {bulkPreviewRows.length > 0 && (
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span className="font-bold uppercase tracking-wider text-[11px] text-slate-300">
                      CSV Preview (First {bulkPreviewRows.length} Rows)
                    </span>
                    <span>Ready to parse</span>
                  </div>
                  <div className="border border-slate-700 rounded-2xl overflow-hidden max-h-48 overflow-y-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase border-b border-slate-700">
                        <tr>
                          <th className="py-2 px-3">Name</th>
                          <th className="py-2 px-3">Faculty ID</th>
                          <th className="py-2 px-3">Email</th>
                          <th className="py-2 px-3">Mobile</th>
                          <th className="py-2 px-3">Department</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-700/60 font-mono text-[11px] text-slate-300">
                        {bulkPreviewRows.map((r, i) => (
                          <tr key={i} className="hover:bg-slate-750">
                            <td className="py-2 px-3 text-white font-sans font-medium">{r.name}</td>
                            <td className="py-2 px-3 text-amber-300">{r.id}</td>
                            <td className="py-2 px-3">{r.email}</td>
                            <td className="py-2 px-3">{r.mobile}</td>
                            <td className="py-2 px-3 text-slate-400 font-sans">{r.dept}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>

            <div className="pt-4 border-t border-slate-700 flex justify-end gap-2 mt-4">
              <button
                type="button"
                onClick={() => {
                  setIsBulkFacultyOpen(false);
                  setBulkUploadResult(null);
                  setBulkCsvFile(null);
                  setBulkPreviewRows([]);
                }}
                className="px-4 py-2 bg-slate-700 hover:bg-slate-600 text-slate-300 rounded-xl text-xs font-semibold"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={!bulkCsvFile || isUploadingBulk}
                onClick={handleExecuteBulkFacultyUpload}
                className="px-5 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl text-xs font-bold shadow-md transition disabled:opacity-50 flex items-center gap-2"
              >
                {isUploadingBulk ? (
                  <>
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                    <span>Processing Accounts...</span>
                  </>
                ) : (
                  <>
                    <Upload className="w-3.5 h-3.5" />
                    <span>Import Faculty Accounts</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: EDIT ADMINISTRATOR */}
      {isEditAdminOpen && selectedAdmin && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-3xl max-w-lg w-full p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3 border-b border-slate-700 mb-4">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Edit className="w-5 h-5 text-amber-400" /> Edit Administrator Details
              </h3>
              <button onClick={() => setIsEditAdminOpen(false)} className="text-slate-400 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            {modalError && (
              <div className="mb-4 p-3 bg-rose-500/20 border border-rose-500/40 rounded-xl text-xs text-rose-300">
                {modalError}
              </div>
            )}

            <form onSubmit={handleSaveEditAdmin} className="space-y-3.5 text-xs">
              <div>
                <label className="block text-slate-300 font-semibold mb-1">Full Name *</label>
                <input
                  type="text"
                  required
                  value={editAdminForm.full_name}
                  onChange={(e) => setEditAdminForm({ ...editAdminForm, full_name: e.target.value })}
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Admin User ID *</label>
                  <input
                    type="text"
                    required
                    disabled={selectedAdmin.is_primary_admin || selectedAdmin.user_id === 'ADM001'}
                    value={editAdminForm.user_id}
                    onChange={(e) => setEditAdminForm({ ...editAdminForm, user_id: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white font-mono disabled:opacity-60"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Department / Cell</label>
                  <input
                    type="text"
                    required
                    value={editAdminForm.department}
                    onChange={(e) => setEditAdminForm({ ...editAdminForm, department: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Official Email *</label>
                  <input
                    type="email"
                    required
                    value={editAdminForm.email}
                    onChange={(e) => setEditAdminForm({ ...editAdminForm, email: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 font-semibold mb-1">Mobile Number (for OTP) *</label>
                  <input
                    type="text"
                    required
                    value={editAdminForm.mobile_number}
                    onChange={(e) => setEditAdminForm({ ...editAdminForm, mobile_number: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-600 rounded-xl text-white font-mono"
                  />
                </div>
              </div>

              <div className="pt-3 border-t border-slate-700 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setIsEditAdminOpen(false)}
                  className="px-4 py-2 bg-slate-700 hover:bg-slate-600 text-slate-300 rounded-xl font-semibold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold rounded-xl shadow-md"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: RESET ADMINISTRATOR PASSWORD */}
      {isResetAdminPwdOpen && selectedAdmin && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-3xl max-w-sm w-full p-6 shadow-2xl">
            <h3 className="text-base font-bold text-white mb-2 flex items-center gap-2">
              <Key className="w-4 h-4 text-amber-400" /> Reset Administrator Password
            </h3>
            <p className="text-xs text-slate-400 mb-4">
              Set new temporary password for <span className="text-white font-semibold">{selectedAdmin.full_name}</span> ({selectedAdmin.user_id}).
            </p>

            <form onSubmit={handleSaveResetAdminPwd} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">New Temporary Password</label>
                <input
                  type="text"
                  required
                  value={resetAdminPwdInput}
                  onChange={(e) => setResetAdminPwdInput(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs font-mono text-amber-300"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsResetAdminPwdOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs text-slate-400 hover:bg-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-amber-400 hover:bg-amber-300 text-slate-950 rounded-xl text-xs font-bold"
                >
                  Apply Reset
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: DELETE ADMINISTRATOR */}
      {isDeleteAdminModalOpen && selectedAdmin && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-3xl max-w-md w-full p-6 shadow-2xl">
            <div className="flex items-center gap-3 text-rose-400 mb-3">
              <AlertTriangle className="w-6 h-6" />
              <h3 className="text-base font-bold text-white">Delete Administrator Account?</h3>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed mb-4">
              Are you sure you want to permanently remove administrator{' '}
              <span className="font-bold text-white">{selectedAdmin.full_name}</span> ({selectedAdmin.user_id})?
            </p>
            <p className="text-[11px] text-slate-400 mb-5">
              This action will revoke all administrative access to the examination portal immediately.
            </p>

            <div className="flex justify-end gap-2">
              <button
                onClick={() => setIsDeleteAdminModalOpen(false)}
                className="px-4 py-2 rounded-xl text-xs text-slate-400 hover:bg-slate-700"
              >
                Cancel
              </button>
              <button
                onClick={handleDeleteAdmin}
                className="px-5 py-2 bg-rose-500 hover:bg-rose-400 text-white rounded-xl text-xs font-bold transition shadow-md"
              >
                Confirm Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
