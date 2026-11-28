"use client";

import React, { useEffect, useMemo, useState } from 'react';
import { Navbar } from '@/components/Navbar';
import { Sidebar } from '@/components/Sidebar';
import { GlassCard } from '@/components/GlassCard';
import { StatCard } from '@/components/StatCard';
import {
  ShieldCheck, Users, Activity, BarChart2, CheckCircle2, RefreshCw,
  UserCog, ScrollText, AlertCircle, Loader2, Power,
} from 'lucide-react';
import { api, AuditLogEntry } from '@/lib/api';
import { useAuth } from '@/lib/auth';

const ROLE_BADGE: Record<string, string> = {
  admin: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  clinician: 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40',
  user: 'bg-slate-700 text-slate-300 border-slate-600',
};

const ACTION_BADGE = (action: string) => {
  if (action.includes('FAILED') || action.includes('DEACTIVATED')) {
    return 'bg-rose-500/15 text-rose-300 border-rose-500/30';
  }
  if (action.startsWith('ADMIN_')) {
    return 'bg-amber-500/15 text-amber-300 border-amber-500/30';
  }
  if (action.startsWith('LOGIN') || action.startsWith('TOKEN')) {
    return 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30';
  }
  return 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30';
};

interface AdminAnalytics {
  total_users: number;
  total_assessments: number;
  total_predictions: number;
  system_stress_breakdown: Record<string, number>;
  active_users_7d: number;
  model_performance_summary: Record<string, any>;
}

export default function AdminPage() {
  const { user } = useAuth();
  const [adminData, setAdminData] = useState<AdminAnalytics | null>(null);
  const [users, setUsers] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [auditFilter, setAuditFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState('');

  const loadData = async () => {
    setLoading(true);
    try {
      const [analyticsRes, usersRes, auditRes] = await Promise.allSettled([
        api.getAdminAnalytics(),
        api.adminListUsers(0, 100),
        api.adminAuditLogs({ limit: 100 }),
      ]);
      if (analyticsRes.status === 'fulfilled') setAdminData(analyticsRes.value);
      if (usersRes.status === 'fulfilled') setUsers(usersRes.value);
      if (auditRes.status === 'fulfilled') setAuditLogs(auditRes.value);
    } catch {
      // non-admin users will get 403 — silently degrade
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadData(); }, []);

  const updateUser = async (
    userId: string,
    updates: { role?: string; is_active?: boolean; is_verified?: boolean }
  ) => {
    setSavingId(userId);
    setActionError('');
    try {
      const updated = await api.adminUpdateUser(userId, updates);
      setUsers(prev => prev.map(u => (u.id === userId ? { ...u, ...updated } : u)));
      const logs = await api.adminAuditLogs({ limit: 100 });
      setAuditLogs(logs);
    } catch (e: any) {
      setActionError(e.response?.data?.detail || 'Could not update this user.');
    } finally {
      setSavingId(null);
    }
  };

  const perf = adminData?.model_performance_summary ?? {};

  const filteredLogs = useMemo(() => {
    const term = auditFilter.trim().toLowerCase();
    if (!term) return auditLogs;
    return auditLogs.filter(log =>
      [log.action, log.user_email, log.user_id, log.ip_address, JSON.stringify(log.details ?? {})]
        .filter(Boolean)
        .some(value => String(value).toLowerCase().includes(term))
    );
  }, [auditLogs, auditFilter]);

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col">
      <Navbar />
      <div className="flex flex-1">
        <Sidebar />
        <main className="flex-1 p-8 max-w-7xl mx-auto w-full space-y-8">
          <div className="flex items-center justify-between flex-wrap gap-4">
            <div>
              <h1 className="text-3xl font-extrabold text-white flex items-center gap-3">
                <ShieldCheck className="w-8 h-8 text-rose-400" />
                Admin Control Panel
              </h1>
              <p className="text-slate-400 mt-2 text-sm">
                System-wide management: user administration, model performance monitoring, and audit oversight.
              </p>
            </div>
            <button
              onClick={loadData}
              disabled={loading}
              className="flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-bold glass-morphism border border-slate-700 text-slate-300 hover:bg-slate-800/60 transition-all disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>

          {actionError && (
            <div className="flex items-start gap-2 p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-sm">
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
              {actionError}
            </div>
          )}

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-5">
            <StatCard
              title="Total Users"
              value={adminData?.total_users ?? '—'}
              subtitle="Registered accounts"
              icon={Users}
              color="indigo"
            />
            <StatCard
              title="Total Assessments"
              value={adminData?.total_assessments ?? '—'}
              subtitle="System-wide all time"
              icon={Activity}
              color="cyan"
            />
            <StatCard
              title="Total Predictions"
              value={adminData?.total_predictions ?? '—'}
              subtitle="ML predictions run"
              icon={BarChart2}
              color="emerald"
            />
            <StatCard
              title="Model F1-Score"
              value={perf.f1_score ? `${(perf.f1_score * 100).toFixed(1)}%` : '—'}
              subtitle={perf.model_type ?? 'ML Classifier'}
              icon={ShieldCheck}
              color="pink"
            />
          </div>

          {/* Model Performance Card */}
          <GlassCard gradient className="border border-indigo-500/30">
            <h3 className="font-bold text-white text-base mb-4 flex items-center gap-2">
              <Activity className="w-5 h-5 text-indigo-400" />
              Active ML Model Performance
            </h3>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              {[
                { label: 'Accuracy', value: perf.accuracy ? `${(perf.accuracy * 100).toFixed(1)}%` : '—', color: 'text-emerald-400' },
                { label: 'F1-Score (Macro)', value: perf.f1_score ? `${(perf.f1_score * 100).toFixed(1)}%` : '—', color: 'text-indigo-400' },
                { label: 'Precision', value: perf.precision ? `${(perf.precision * 100).toFixed(1)}%` : '—', color: 'text-cyan-400' },
                { label: 'Recall', value: perf.recall ? `${(perf.recall * 100).toFixed(1)}%` : '—', color: 'text-amber-400' },
                { label: 'Model Type', value: perf.model_type ?? '—', color: 'text-slate-300' },
                { label: 'XAI Status', value: perf.xai_status ?? '—', color: 'text-emerald-400' },
                { label: 'Active Users (7d)', value: adminData?.active_users_7d ?? '—', color: 'text-cyan-400' },
                { label: 'Stress Breakdown', value: Object.keys(adminData?.system_stress_breakdown ?? {}).length > 0 ? 'Live' : 'No data', color: 'text-pink-400' },
              ].map(m => (
                <div key={m.label} className="p-3 rounded-xl bg-slate-900 border border-slate-700 text-center">
                  <p className="text-xs text-slate-400 mb-1">{m.label}</p>
                  <p className={`font-bold text-sm ${m.color}`}>{String(m.value)}</p>
                </div>
              ))}
            </div>
          </GlassCard>

          {/* Stress Level Breakdown */}
          {adminData && Object.keys(adminData.system_stress_breakdown).length > 0 && (
            <GlassCard gradient>
              <h3 className="font-bold text-white text-base mb-4">System-Wide Stress Distribution</h3>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                {['Low', 'Moderate', 'High', 'Severe'].map(level => {
                  const colors: Record<string, string> = {
                    Low: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30',
                    Moderate: 'text-amber-300 bg-amber-500/10 border-amber-500/30',
                    High: 'text-orange-300 bg-orange-500/10 border-orange-500/30',
                    Severe: 'text-rose-300 bg-rose-500/10 border-rose-500/30',
                  };
                  return (
                    <div key={level} className={`rounded-xl p-4 border text-center ${colors[level]}`}>
                      <p className="text-2xl font-extrabold">{adminData.system_stress_breakdown[level] ?? 0}</p>
                      <p className="text-xs font-semibold mt-1">{level}</p>
                    </div>
                  );
                })}
              </div>
            </GlassCard>
          )}

          {/* User Management Table */}
          <GlassCard gradient>
            <div className="flex items-center justify-between mb-5">
              <h3 className="font-bold text-white text-base flex items-center gap-2">
                <UserCog className="w-5 h-5 text-indigo-400" />
                User Management
              </h3>
              <span className="text-xs text-slate-400">{users.length} registered users</span>
            </div>

            {users.length === 0 ? (
              <p className="text-slate-500 text-sm text-center py-8">
                {loading ? 'Loading users…' : 'No users found or insufficient permissions.'}
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-slate-700 text-xs text-slate-400 uppercase tracking-wider">
                      <th className="text-left pb-3 font-semibold">Name</th>
                      <th className="text-left pb-3 font-semibold">Email</th>
                      <th className="text-left pb-3 font-semibold">Role</th>
                      <th className="text-left pb-3 font-semibold">Status</th>
                      <th className="text-right pb-3 font-semibold">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {users.map((u: any) => {
                      const isSelf = u.id === user?.id;
                      const busy = savingId === u.id;
                      return (
                        <tr key={u.id} className="hover:bg-slate-800/30 transition-colors">
                          <td className="py-3.5 font-semibold text-white">
                            {u.full_name}
                            {isSelf && <span className="ml-2 text-[10px] uppercase tracking-wider text-indigo-400">you</span>}
                          </td>
                          <td className="py-3.5 text-slate-400">{u.email}</td>
                          <td className="py-3.5">
                            {isSelf ? (
                              <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold border capitalize ${ROLE_BADGE[u.role] ?? ROLE_BADGE.user}`}>
                                {u.role}
                              </span>
                            ) : (
                              <select
                                value={u.role}
                                disabled={busy}
                                onChange={e => updateUser(u.id, { role: e.target.value })}
                                className="bg-slate-900 border border-slate-600 rounded-lg px-2 py-1 text-xs font-semibold text-slate-200 focus:outline-none focus:border-indigo-500 disabled:opacity-50"
                              >
                                <option value="user">user</option>
                                <option value="clinician">clinician</option>
                                <option value="admin">admin</option>
                              </select>
                            )}
                          </td>
                          <td className="py-3.5">
                            <span className={`flex items-center gap-1.5 text-xs font-semibold ${u.is_active ? 'text-emerald-400' : 'text-slate-500'}`}>
                              <CheckCircle2 className="w-4 h-4" />
                              {u.is_active ? 'Active' : 'Inactive'}
                            </span>
                          </td>
                          <td className="py-3.5 text-right">
                            <button
                              onClick={() => updateUser(u.id, { is_active: !u.is_active })}
                              disabled={isSelf || busy}
                              title={isSelf ? 'You cannot deactivate your own account.' : undefined}
                              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-bold border transition-all disabled:opacity-40 disabled:cursor-not-allowed ${
                                u.is_active
                                  ? 'border-rose-500/40 text-rose-300 hover:bg-rose-500/10'
                                  : 'border-emerald-500/40 text-emerald-300 hover:bg-emerald-500/10'
                              }`}
                            >
                              {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Power className="w-3.5 h-3.5" />}
                              {u.is_active ? 'Deactivate' : 'Reactivate'}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            <p className="text-[11px] text-slate-500 mt-3">
              Role changes and deactivations are written to the audit log. At least one active administrator must remain.
            </p>
          </GlassCard>

          {/* Audit Log */}
          <GlassCard gradient>
            <div className="flex items-center justify-between flex-wrap gap-3 mb-5">
              <h3 className="font-bold text-white text-base flex items-center gap-2">
                <ScrollText className="w-5 h-5 text-amber-400" />
                Audit Log
              </h3>
              <div className="flex items-center gap-2">
                <input
                  value={auditFilter}
                  onChange={e => setAuditFilter(e.target.value)}
                  placeholder="Filter by action, user, IP…"
                  className="glass-input rounded-lg px-3 py-1.5 text-xs w-56"
                />
                <span className="text-xs text-slate-400">{filteredLogs.length} entries</span>
              </div>
            </div>

            {filteredLogs.length === 0 ? (
              <p className="text-slate-500 text-sm text-center py-8">
                {loading ? 'Loading audit events…' : 'No audit events match this filter.'}
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-slate-700 text-xs text-slate-400 uppercase tracking-wider">
                      <th className="text-left pb-3 font-semibold">Time</th>
                      <th className="text-left pb-3 font-semibold">Action</th>
                      <th className="text-left pb-3 font-semibold">User</th>
                      <th className="text-left pb-3 font-semibold">IP</th>
                      <th className="text-left pb-3 font-semibold">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {filteredLogs.map(log => (
                      <tr key={log.id} className="hover:bg-slate-800/30 transition-colors align-top">
                        <td className="py-3 text-xs text-slate-400 whitespace-nowrap">
                          {new Date(log.created_at).toLocaleString()}
                        </td>
                        <td className="py-3">
                          <span className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold border ${ACTION_BADGE(log.action)}`}>
                            {log.action}
                          </span>
                        </td>
                        <td className="py-3 text-xs text-slate-300">
                          {log.user_email || log.user_id || '—'}
                        </td>
                        <td className="py-3 text-xs text-slate-500 font-mono">{log.ip_address || '—'}</td>
                        <td className="py-3 text-xs text-slate-400 max-w-md break-words">
                          {log.details && Object.keys(log.details).length > 0
                            ? JSON.stringify(log.details)
                            : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </GlassCard>
        </main>
      </div>
    </div>
  );
}
