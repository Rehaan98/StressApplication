"use client";

import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  AlertCircle,
  Battery,
  BatteryFull,
  BatteryLow,
  BatteryMedium,
  Bluetooth,
  BluetoothConnected,
  BluetoothOff,
  CheckCircle2,
  ChevronRight,
  ClipboardCheck,
  Globe,
  HeartPulse,
  Info,
  Loader2,
  Monitor,
  RefreshCw,
  Save,
  Search,
  Timer,
} from 'lucide-react';
import { GlassCard } from '@/components/GlassCard';
import { api, TrackerIngestPayload } from '@/lib/api';
import { notifyDataUpdated } from '@/lib/liveData';
import { useHeartRateMonitor } from '@/lib/bluetoothHeartRate';
import { useServerBleTracker } from '@/lib/serverBleTracker';

interface LiveTrackerCardProps {
  onSaved?: () => void | Promise<void>;
}

type SaveMode = 'save' | 'assess' | 'auto';
type ConnectionMethod = 'server' | 'browser';

const STATUS_STYLES: Record<
  string,
  { label: string; className: string; dot: string }
> = {
  unsupported: {
    label: 'Not supported',
    className: 'bg-slate-500/10 text-slate-400 border-slate-600/40',
    dot: 'bg-slate-500',
  },
  idle: {
    label: 'Not connected',
    className: 'bg-slate-500/10 text-slate-400 border-slate-600/40',
    dot: 'bg-slate-500',
  },
  connecting: {
    label: 'Connecting',
    className: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
    dot: 'bg-amber-400 animate-pulse',
  },
  connected: {
    label: 'Live',
    className: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
    dot: 'bg-emerald-400 animate-pulse',
  },
  disconnected: {
    label: 'Disconnected',
    className: 'bg-slate-500/10 text-slate-400 border-slate-600/40',
    dot: 'bg-slate-500',
  },
  error: {
    label: 'Connection error',
    className: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
    dot: 'bg-rose-400',
  },
};

const formatHrv = (value: number | null) =>
  value === null || value === undefined ? '—' : value.toFixed(1);

const formatTime = (value: number) =>
  new Date(value).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });

function LiveMetric({
  label,
  value,
  unit,
  icon: Icon,
  accent,
}: {
  label: string;
  value: string | number;
  unit?: string;
  icon: React.ComponentType<{ className?: string }>;
  accent: string;
}) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-950/50 px-3 py-3">
      <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
        <Icon className={`w-3.5 h-3.5 ${accent}`} />
        {label}
      </div>
      <div className="mt-1.5 flex items-baseline gap-1">
        <span className="text-2xl font-extrabold text-white tabular-nums">{value}</span>
        {unit ? <span className="text-[11px] text-slate-500">{unit}</span> : null}
      </div>
    </div>
  );
}

export function LiveTrackerCard({ onSaved }: LiveTrackerCardProps) {
  const browserBle = useHeartRateMonitor();
  const serverBle = useServerBleTracker();

  const [method, setMethod] = useState<ConnectionMethod>('server');
  const [showScan, setShowScan] = useState(false);
  const [connectingAddress, setConnectingAddress] = useState<string | null>(null);
  const [autoSave, setAutoSave] = useState(true);
  const [intervalSeconds, setIntervalSeconds] = useState(60);
  const [saving, setSaving] = useState<SaveMode | null>(null);
  const [saveError, setSaveError] = useState('');
  const [saveNotice, setSaveNotice] = useState('');
  const [lastSavedAt, setLastSavedAt] = useState<number | null>(null);

  const savingRef = useRef(false);
  const lastSavedAtRef = useRef<number | null>(null);
  const onSavedRef = useRef(onSaved);

  const canUseBrowser = browserBle.supported === true;
  const isBrowser = method === 'browser' && canUseBrowser;
  const liveState = isBrowser ? browserBle.state : serverBle.state;
  const getSummary = isBrowser ? browserBle.getSummary : serverBle.getSummary;
  const isConnected = liveState.status === 'connected';
  const isConnecting = liveState.status === 'connecting';
  const isBusy = saving !== null;

  useEffect(() => {
    onSavedRef.current = onSaved;
  }, [onSaved]);

  // Each new connection starts a fresh auto-save window.
  useEffect(() => {
    if (liveState.status === 'connected') {
      lastSavedAtRef.current = Date.now();
      setLastSavedAt(null);
      setSaveError('');
      setSaveNotice('');
    }
  }, [liveState.status]);

  const save = useCallback(
    async (mode: SaveMode) => {
      if (savingRef.current) return;

      const summary = getSummary();
      if (summary.heart_rate === null) {
        if (mode !== 'auto') {
          setSaveError('Waiting for the first heart-rate reading from the device.');
        }
        return;
      }
      if (summary.heart_rate < 40 || summary.heart_rate > 220) {
        if (mode !== 'auto') {
          setSaveError(
            `The device reported ${summary.heart_rate} bpm, outside the supported 40–220 bpm range.`
          );
        }
        return;
      }

      const payload: TrackerIngestPayload = {
        source: 'bluetooth',
        device_name: summary.device_name || 'Bluetooth heart-rate device',
        recorded_at: new Date().toISOString(),
        heart_rate: summary.heart_rate,
      };
      if (
        summary.hrv_sdnn !== null &&
        summary.hrv_sdnn >= 1 &&
        summary.hrv_sdnn <= 250
      ) {
        payload.hrv_sdnn = summary.hrv_sdnn;
      }

      savingRef.current = true;
      setSaving(mode);
      setSaveError('');
      if (mode !== 'auto') setSaveNotice('');

      try {
        if (mode === 'assess') {
          const res = await api.trackerIngestWithAssessment(payload);
          setSaveNotice(
            `${res.message} Assessment score: ${res.total_pss}/40.`
          );
        } else {
          const res = await api.trackerIngest(payload);
          setSaveNotice(
            mode === 'auto'
              ? `Auto-saved ${payload.heart_rate} bpm at ${formatTime(Date.now())}.`
              : res.message || 'Live reading saved.'
          );
        }

        lastSavedAtRef.current = Date.now();
        setLastSavedAt(lastSavedAtRef.current);
        notifyDataUpdated(true);
        await onSavedRef.current?.();
      } catch (error: any) {
        setSaveError(
          error.response?.data?.detail ||
            error.message ||
            'Could not save the live reading.'
        );
        // Do not hammer the API every 5 seconds while it is unreachable.
        if (mode === 'auto') lastSavedAtRef.current = Date.now();
      } finally {
        savingRef.current = false;
        setSaving(null);
      }
    },
    [getSummary]
  );

  useEffect(() => {
    if (liveState.status !== 'connected' || !autoSave) return;

    if (lastSavedAtRef.current === null) {
      lastSavedAtRef.current = Date.now();
    }

    const timer = window.setInterval(() => {
      if (savingRef.current) return;
      const last = lastSavedAtRef.current ?? Date.now();
      if (Date.now() - last >= intervalSeconds * 1000) {
        void save('auto');
      }
    }, 5000);

    return () => window.clearInterval(timer);
  }, [liveState.status, autoSave, intervalSeconds, save]);

  const switchMethod = (next: ConnectionMethod) => {
    if (next === method) return;
    if (isConnected || isConnecting) return;
    setMethod(next);
    setShowScan(false);
  };

  const startConnection = () => {
    if (isBrowser) {
      void browserBle.connect();
      return;
    }
    setShowScan(true);
    if (serverBle.devices.length === 0 && !serverBle.scanning) {
      void serverBle.scan();
    }
  };

  const stopConnection = () => {
    setShowScan(false);
    if (isBrowser) {
      browserBle.disconnect();
    } else {
      void serverBle.disconnect();
    }
  };

  const connectToDevice = async (address: string) => {
    setConnectingAddress(address);
    try {
      await serverBle.connect(address);
    } finally {
      setConnectingAddress(null);
    }
  };

  const statusMeta = STATUS_STYLES[liveState.status] || STATUS_STYLES.idle;
  const contactLabel =
    liveState.sensorContact === null
      ? 'Unknown'
      : liveState.sensorContact
        ? 'Detected'
        : 'No contact';
  const BatteryIcon =
    liveState.battery === null
      ? Battery
      : liveState.battery > 60
        ? BatteryFull
        : liveState.battery > 20
          ? BatteryMedium
          : BatteryLow;

  const chartData = liveState.samples.map((sample) => ({
    time: sample.t,
    bpm: sample.bpm,
  }));

  return (
    <GlassCard gradient className="overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <BluetoothConnected className="w-5 h-5 text-cyan-400" />
            Live fitness tracker
          </h2>
          <p className="text-xs text-slate-400 mt-1 max-w-xl">
            Connect a Bluetooth heart-rate strap or a watch in heart-rate
            broadcast mode. BPM and beat-to-beat HRV stream here in real time
            and stay on this device until you save them.
          </p>
          <div className="inline-flex items-center gap-0.5 mt-3 rounded-lg border border-slate-700 bg-slate-900/60 p-0.5">
            <button
              type="button"
              onClick={() => switchMethod('server')}
              disabled={isConnected || isConnecting}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[10px] font-bold transition-all disabled:opacity-60 ${
                !isBrowser
                  ? 'bg-slate-700 text-white'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Monitor className="w-3 h-3" />
              This computer
            </button>
            <button
              type="button"
              onClick={() => switchMethod('browser')}
              disabled={!canUseBrowser || isConnected || isConnecting}
              title={
                canUseBrowser
                  ? 'Use the browser Web Bluetooth API'
                  : 'Requires Chrome or Edge'
              }
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[10px] font-bold transition-all disabled:opacity-40 ${
                isBrowser
                  ? 'bg-slate-700 text-white'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Globe className="w-3 h-3" />
              This browser
            </button>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider border ${statusMeta.className}`}
          >
            <span className={`w-1.5 h-1.5 rounded-full ${statusMeta.dot}`} />
            {statusMeta.label}
          </span>

          {isConnected || isConnecting ? (
            <button
              type="button"
              onClick={stopConnection}
              className="flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold bg-slate-800 border border-slate-600 text-slate-200 hover:bg-slate-700 transition-all"
            >
              <BluetoothOff className="w-3.5 h-3.5" />
              Disconnect
            </button>
          ) : (
            <button
              type="button"
              onClick={startConnection}
              disabled={
                isBrowser
                  ? browserBle.supported === false
                  : serverBle.available === false
              }
              className="flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold bg-gradient-to-r from-indigo-600 to-cyan-500 text-white glow-primary transition-all disabled:opacity-50"
            >
              <Bluetooth className="w-3.5 h-3.5" />
              {liveState.status === 'disconnected' ? 'Reconnect' : 'Connect device'}
            </button>
          )}
        </div>
      </div>

      {!isBrowser && serverBle.available === false && (
        <div className="mt-4 flex items-start gap-2 p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs">
          <Info className="w-4 h-4 mt-0.5 shrink-0" />
          <span>
            The server Bluetooth bridge is unavailable. Install the backend
            requirements (<span className="font-mono">pip install -r backend/requirements.txt</span>)
            and restart the backend. You can still add readings manually below.
          </span>
        </div>
      )}

      {!isBrowser && serverBle.available === true && (
        <p className="text-[10px] text-slate-500 mt-2">
          Using this computer&apos;s Bluetooth through the backend — works in
          Safari and other browsers.
        </p>
      )}

      {isBrowser && browserBle.supported === false && (
        <div className="mt-4 flex items-start gap-2 p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs">
          <Info className="w-4 h-4 mt-0.5 shrink-0" />
          <span>
            Web Bluetooth needs Chrome or Edge (desktop or Android) on localhost
            or HTTPS. Safari and Firefox do not support it.
          </span>
        </div>
      )}

      {liveState.error && (
        <div className="mt-4 flex items-start gap-2 p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{liveState.error}</span>
        </div>
      )}

      {!isBrowser && showScan && !isConnected && !isConnecting && (
        <div className="mt-4 rounded-xl border border-slate-700 bg-slate-950/60 p-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-xs font-semibold text-white flex items-center gap-2">
                <Search className="w-3.5 h-3.5 text-cyan-400" />
                Nearby Bluetooth devices
              </p>
              <p className="text-[10px] text-slate-500 mt-0.5">
                For Fitbit Air, open Google Health on your phone and go to
                Connections → your device → Share heart rate → Get started.
                Keep the band near this computer while scanning.
              </p>
            </div>
            <button
              type="button"
              onClick={() => void serverBle.scan()}
              disabled={serverBle.scanning}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-bold bg-slate-800 border border-slate-600 text-slate-200 hover:bg-slate-700 transition-all disabled:opacity-50"
            >
              <RefreshCw
                className={`w-3 h-3 ${serverBle.scanning ? 'animate-spin' : ''}`}
              />
              {serverBle.scanning ? 'Scanning…' : 'Scan again'}
            </button>
          </div>

          <div className="mt-3 space-y-2">
            {serverBle.scanning && serverBle.devices.length === 0 && (
              <div className="flex items-center gap-2 text-xs text-slate-400 py-3">
                <Loader2 className="w-4 h-4 animate-spin text-cyan-400" />
                Looking for Bluetooth devices…
              </div>
            )}

            {serverBle.devices.map((device) => {
              const hasHR = device.has_heart_rate ? (
                <span className="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase tracking-wider bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                  Heart rate
                </span>
              ) : null;
              return (
                <div
                  key={device.address}
                  className="flex items-center justify-between gap-3 rounded-lg border border-slate-800 bg-slate-900/40 px-3 py-2"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-slate-200 truncate flex items-center gap-2">
                      {device.name}
                      {hasHR}
                    </p>
                    <p className="text-[10px] text-slate-500 font-mono truncate">
                      {device.address}
                      {typeof device.rssi === 'number' ? ` · ${device.rssi} dBm` : ''}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => void connectToDevice(device.address)}
                    disabled={connectingAddress !== null}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-bold bg-slate-800 border border-slate-600 text-slate-200 hover:bg-slate-700 transition-all disabled:opacity-50 shrink-0"
                  >
                    {connectingAddress === device.address ? (
                      <Loader2 className="w-3 h-3 animate-spin" />
                    ) : (
                      <ChevronRight className="w-3 h-3" />
                    )}
                    Connect
                  </button>
                </div>
              );
            })}

            {!serverBle.scanning && serverBle.devices.length === 0 && (
              <p className="text-xs text-slate-500 py-2">
                {serverBle.scanHint ||
                  'No devices found. Wake the tracker, enable heart-rate broadcast/pairing mode, and keep it near the computer. Only devices advertising the standard Bluetooth LE Heart Rate Service (0x180D) will show heart-rate support.'}
              </p>
            )}

            {serverBle.scanHint && serverBle.devices.length > 0 && (
              <p className="text-[10px] text-amber-300/90 leading-relaxed">
                {serverBle.scanHint}
              </p>
            )}

            {serverBle.scanError && (
              <div className="flex items-start gap-2 p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-[11px]">
                <AlertCircle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
                <span>{serverBle.scanError}</span>
              </div>
            )}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6 mt-6">
        <div className="lg:col-span-3 space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <LiveMetric
              label="Heart rate"
              value={liveState.heartRate ?? '—'}
              unit="bpm"
              icon={HeartPulse}
              accent="text-rose-400"
            />
            <LiveMetric
              label="HRV (SDNN)"
              value={formatHrv(liveState.hrvSdnn)}
              unit="ms"
              icon={Activity}
              accent="text-cyan-400"
            />
            <LiveMetric
              label="Skin contact"
              value={contactLabel}
              icon={Activity}
              accent="text-emerald-400"
            />
            <LiveMetric
              label="Battery"
              value={liveState.battery === null ? '—' : liveState.battery}
              unit={liveState.battery === null ? undefined : '%'}
              icon={BatteryIcon}
              accent="text-amber-400"
            />
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3">
            <div className="flex items-center justify-between mb-2">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                Heart-rate stream
              </span>
              <span className="text-[10px] text-slate-500">
                {liveState.samples.length > 0
                  ? `${liveState.samples.length} samples · last 5 min`
                  : 'waiting for data'}
              </span>
            </div>
            <div className="h-40 w-full">
              {chartData.length >= 2 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData}>
                    <defs>
                      <linearGradient id="liveHrFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#22d3ee" stopOpacity={0.35} />
                        <stop offset="100%" stopColor="#22d3ee" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis
                      dataKey="time"
                      tickFormatter={(value) => formatTime(Number(value))}
                      tick={{ fill: '#64748b', fontSize: 10 }}
                      stroke="#334155"
                      minTickGap={40}
                    />
                    <YAxis
                      domain={['dataMin - 5', 'dataMax + 5']}
                      tick={{ fill: '#64748b', fontSize: 10 }}
                      stroke="#334155"
                      width={34}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f172a',
                        border: '1px solid #334155',
                        borderRadius: 8,
                        fontSize: 12,
                      }}
                      labelFormatter={(value) => formatTime(Number(value))}
                      formatter={(value) => [`${value} bpm`, 'Heart rate']}
                    />
                    <Area
                      type="monotone"
                      dataKey="bpm"
                      stroke="#22d3ee"
                      strokeWidth={2}
                      fill="url(#liveHrFill)"
                      isAnimationActive={false}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex flex-col items-center justify-center gap-2 text-slate-500">
                  <HeartPulse className="w-6 h-6 text-slate-700" />
                  <p className="text-xs">
                    {isConnected
                      ? 'Waiting for heart-rate packets…'
                      : 'Connect a device to see a live stream.'}
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="lg:col-span-2 space-y-3">
          <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3 space-y-2 text-xs">
            <div className="flex items-center justify-between gap-3">
              <span className="text-slate-400">Device</span>
              <span className="text-slate-200 font-semibold truncate max-w-[65%] text-right">
                {liveState.deviceName || '—'}
              </span>
            </div>
            <div className="flex items-center justify-between gap-3">
              <span className="text-slate-400">Last packet</span>
              <span className="text-slate-200">
                {liveState.lastUpdated ? formatTime(liveState.lastUpdated) : '—'}
              </span>
            </div>
            <div className="flex items-center justify-between gap-3">
              <span className="text-slate-400">Last saved</span>
              <span className="text-slate-200">
                {lastSavedAt ? formatTime(lastSavedAt) : '—'}
              </span>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-3 space-y-3">
            <label className="flex items-center justify-between gap-3 cursor-pointer">
              <span className="flex items-center gap-2 text-xs font-semibold text-slate-300">
                <Timer className="w-3.5 h-3.5 text-cyan-400" />
                Auto-save while connected
              </span>
              <input
                type="checkbox"
                checked={autoSave}
                onChange={(event) => setAutoSave(event.target.checked)}
                className="h-4 w-4 rounded accent-cyan-500"
              />
            </label>

            <div className="flex items-center justify-between gap-2">
              <span className="text-xs text-slate-400">Snapshot interval</span>
              <select
                value={intervalSeconds}
                onChange={(event) => setIntervalSeconds(Number(event.target.value))}
                disabled={!autoSave}
                className="glass-input rounded-lg px-2 py-1.5 text-xs disabled:opacity-50"
              >
                <option value={30}>30 seconds</option>
                <option value={60}>1 minute</option>
                <option value={300}>5 minutes</option>
                <option value={600}>10 minutes</option>
              </select>
            </div>

            <p className="text-[10px] text-slate-500 leading-relaxed">
              Each snapshot stores the average BPM and short-term HRV from the
              last minute. Turn this off to only save manually.
            </p>
          </div>

          <div className="flex flex-col gap-2">
            <button
              type="button"
              onClick={() => save('save')}
              disabled={!isConnected || isBusy}
              className="flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold bg-slate-800 border border-slate-600 text-slate-200 hover:bg-slate-700 transition-all disabled:opacity-50"
            >
              {saving === 'save' || saving === 'auto' ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Save className="w-3.5 h-3.5" />
              )}
              {saving === 'auto'
                ? 'Auto-saving…'
                : saving === 'save'
                  ? 'Saving…'
                  : 'Save snapshot'}
            </button>
            <button
              type="button"
              onClick={() => save('assess')}
              disabled={!isConnected || isBusy}
              className="flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold bg-gradient-to-r from-indigo-600 to-cyan-500 text-white glow-primary transition-all disabled:opacity-50"
            >
              {saving === 'assess' ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <ClipboardCheck className="w-3.5 h-3.5" />
              )}
              {saving === 'assess' ? 'Creating…' : 'Save & create assessment'}
            </button>
          </div>

          {saveError && (
            <div className="flex items-start gap-2 p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-300 text-[11px]">
              <AlertCircle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
              <span>{saveError}</span>
            </div>
          )}
          {saveNotice && (
            <div className="flex items-start gap-2 p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-[11px]">
              <CheckCircle2 className="w-3.5 h-3.5 mt-0.5 shrink-0" />
              <span>{saveNotice}</span>
            </div>
          )}
        </div>
      </div>

      <p className="text-[10px] text-slate-500 mt-4 leading-relaxed">
        Works with devices that expose the standard BLE Heart Rate Service:
        Polar H9/H10, Wahoo TICKR, Garmin HRM straps, Coospo, and watches with
        &quot;broadcast heart rate&quot; enabled. Google Fitbit Air is supported
        when Share heart rate is active in the Google Health app. Apple Watch
        and most other Fitbit models do not broadcast this service directly.
      </p>
    </GlassCard>
  );
}
