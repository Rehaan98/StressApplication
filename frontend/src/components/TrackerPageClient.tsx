"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  HeartPulse,
  Info,
  Loader2,
  RefreshCw,
  Save,
  Watch,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Sidebar } from "@/components/Sidebar";
import { GlassCard } from "@/components/GlassCard";
import { LiveTrackerCard } from "@/components/LiveTrackerCard";
import { api, TrackerIngestPayload, TrackerReading } from "@/lib/api";
import { notifyDataUpdated } from "@/lib/liveData";
import { useLiveData } from "@/lib/liveData";

const SOURCE_OPTIONS = [
  { value: "manual", label: "Manual entry" },
  { value: "bluetooth", label: "Bluetooth device" },
  { value: "apple_health", label: "Apple Health" },
  { value: "google_fit", label: "Google Fit" },
  { value: "fitbit", label: "Fitbit" },
  { value: "garmin", label: "Garmin" },
  { value: "other", label: "Other" },
] as const;

type TrackerSource = (typeof SOURCE_OPTIONS)[number]["value"];
type TrackerMetricKey =
  | "heart_rate"
  | "hrv_sdnn"
  | "sleep_hours"
  | "sleep_efficiency"
  | "physical_activity_min"
  | "work_hours"
  | "screen_time_hours"
  | "breaks_per_day"
  | "sentiment_score"
  | "anxiety_score";
type SaveMode = "save" | "assess";

interface MetricField {
  key: TrackerMetricKey;
  label: string;
  unit: string;
  min: number;
  max: number;
  step: number;
  integer?: boolean;
  hint: string;
}

const METRIC_FIELDS: MetricField[] = [
  {
    key: "heart_rate",
    label: "Heart rate",
    unit: "bpm",
    min: 40,
    max: 220,
    step: 1,
    integer: true,
    hint: "Resting or current heart rate.",
  },
  {
    key: "hrv_sdnn",
    label: "HRV (SDNN)",
    unit: "ms",
    min: 1,
    max: 250,
    step: 0.1,
    hint: "Heart-rate variability from your device.",
  },
  {
    key: "sleep_hours",
    label: "Sleep duration",
    unit: "hours",
    min: 0,
    max: 24,
    step: 0.1,
    hint: "Total sleep in the last night.",
  },
  {
    key: "sleep_efficiency",
    label: "Sleep quality",
    unit: "%",
    min: 0,
    max: 100,
    step: 1,
    integer: true,
    hint: "Sleep efficiency or quality percentage.",
  },
  {
    key: "physical_activity_min",
    label: "Physical activity",
    unit: "min/day",
    min: 0,
    max: 600,
    step: 1,
    integer: true,
    hint: "Active minutes per day.",
  },
  {
    key: "work_hours",
    label: "Work hours",
    unit: "hours/day",
    min: 0,
    max: 24,
    step: 0.1,
    hint: "Time spent working today.",
  },
  {
    key: "screen_time_hours",
    label: "Screen time",
    unit: "hours/day",
    min: 0,
    max: 24,
    step: 0.1,
    hint: "Total daily phone and computer time.",
  },
  {
    key: "breaks_per_day",
    label: "Breaks",
    unit: "per day",
    min: 0,
    max: 50,
    step: 1,
    integer: true,
    hint: "Short breaks taken during the day.",
  },
  {
    key: "sentiment_score",
    label: "Mood balance",
    unit: "−1 to 1",
    min: -1,
    max: 1,
    step: 0.05,
    hint: "Negative values indicate a lower mood.",
  },
  {
    key: "anxiety_score",
    label: "Anxiety level",
    unit: "0–10",
    min: 0,
    max: 10,
    step: 0.1,
    hint: "Your self-rated anxiety level.",
  },
];

function createEmptyMetricValues(): Record<TrackerMetricKey, string> {
  return {
    heart_rate: "",
    hrv_sdnn: "",
    sleep_hours: "",
    sleep_efficiency: "",
    physical_activity_min: "",
    work_hours: "",
    screen_time_hours: "",
    breaks_per_day: "",
    sentiment_score: "",
    anxiety_score: "",
  };
}

function getErrorMessage(error: unknown, fallback: string): string {
  const candidate = error as {
    message?: unknown;
    response?: { data?: { detail?: unknown } };
  };
  const detail = candidate?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object" && "msg" in item) {
          return String((item as { msg: unknown }).msg);
        }
        return "";
      })
      .filter(Boolean);
    if (messages.length) return messages.join("; ");
  }
  return typeof candidate?.message === "string" ? candidate.message : fallback;
}

function formatRecordedAt(value: string): string {
  const timestamp = Date.parse(value);
  if (!Number.isFinite(timestamp)) return value;
  return `${new Date(timestamp).toLocaleString("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC",
  })} UTC`;
}

function formatMetric(value: number | null | undefined, unit: string): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  const formatted = Number.isInteger(value) ? String(value) : value.toFixed(1);
  return unit ? `${formatted} ${unit}` : formatted;
}

function formatSource(source: string): string {
  const matchingOption = SOURCE_OPTIONS.find((option) => option.value === source);
  if (matchingOption) return matchingOption.label;
  return source.replace(/_/g, " ").replace(/\b\w/g, (character) => character.toUpperCase());
}

function ReadingMetrics({
  reading,
  compact = false,
}: {
  reading: TrackerReading;
  compact?: boolean;
}) {
  return (
    <div
      className={`grid grid-cols-2 gap-2 ${
        compact ? "sm:grid-cols-5" : "sm:grid-cols-3 xl:grid-cols-5"
      }`}
    >
      {METRIC_FIELDS.map((field) => (
        <div
          key={field.key}
          className="min-w-0 rounded-lg border border-slate-800 bg-slate-950/50 px-3 py-2"
        >
          <p className="truncate text-[10px] font-semibold uppercase tracking-wide text-slate-500">
            {field.label}
          </p>
          <p className="mt-1 truncate text-sm font-bold text-slate-100">
            {formatMetric(reading[field.key], field.unit)}
          </p>
        </div>
      ))}
    </div>
  );
}

export function TrackerPageClient() {
  const [source, setSource] = useState<TrackerSource>("manual");
  const [deviceName, setDeviceName] = useState("");
  const [metricValues, setMetricValues] =
    useState<Record<TrackerMetricKey, string>>(createEmptyMetricValues);
  const [readings, setReadings] = useState<TrackerReading[]>([]);
  const [latest, setLatest] = useState<TrackerReading | null>(null);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [historyError, setHistoryError] = useState("");
  const [formError, setFormError] = useState("");
  const [notice, setNotice] = useState("");
  const [savingMode, setSavingMode] = useState<SaveMode | null>(null);
  const submittingRef = useRef(false);

  const refreshReadings = useCallback(async () => {
    setLoadingHistory(true);
    setHistoryError("");
    try {
      const [historyResponse, latestResponse] = await Promise.all([
        api.trackerHistory(25),
        api.trackerLatest(),
      ]);
      setReadings(historyResponse);
      setLatest(latestResponse ?? historyResponse[0] ?? null);
    } catch (error) {
      setHistoryError(getErrorMessage(error, "Could not load tracker readings."));
    } finally {
      setLoadingHistory(false);
    }
  }, []);

  useEffect(() => {
    void refreshReadings();
  }, [refreshReadings]);

  useLiveData(refreshReadings, { intervalMs: 60_000 });

  const createPayload = (): TrackerIngestPayload | null => {
    const payload: TrackerIngestPayload = {
      source,
      recorded_at: new Date().toISOString(),
    };
    const trimmedDeviceName = deviceName.trim();
    if (trimmedDeviceName) payload.device_name = trimmedDeviceName;

    let metricCount = 0;
    for (const field of METRIC_FIELDS) {
      const rawValue = metricValues[field.key].trim();
      if (!rawValue) continue;

      const value = Number(rawValue);
      if (
        !Number.isFinite(value) ||
        value < field.min ||
        value > field.max ||
        (field.integer && !Number.isInteger(value))
      ) {
        const range = `${field.min} to ${field.max}${field.integer ? " (whole numbers)" : ""}`;
        setFormError(`${field.label} must be between ${range}.`);
        return null;
      }

      payload[field.key] = value;
      metricCount += 1;
    }

    if (metricCount === 0) {
      setFormError("Enter at least one metric before saving the reading.");
      return null;
    }
    return payload;
  };

  const saveManualReading = async (mode: SaveMode) => {
    if (submittingRef.current) return;
    setFormError("");
    setNotice("");

    const payload = createPayload();
    if (!payload) return;

    submittingRef.current = true;
    setSavingMode(mode);
    try {
      if (mode === "assess") {
        const result = await api.trackerIngestWithAssessment(payload);
        setNotice(`${result.message} Assessment score: ${result.total_pss}/40.`);
      } else {
        const result = await api.trackerIngest(payload);
        setNotice(result.message || "Tracker reading saved.");
      }

      setMetricValues(createEmptyMetricValues());
      setDeviceName("");
      notifyDataUpdated(true);
      await refreshReadings();
    } catch (error) {
      setFormError(getErrorMessage(error, "Could not save this tracker reading."));
    } finally {
      submittingRef.current = false;
      setSavingMode(null);
    }
  };

  const latestReading = latest ?? readings[0] ?? null;
  const busy = savingMode !== null;

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col">
      <Navbar />
      <div className="flex flex-1">
        <Sidebar />
        <main className="flex-1 p-5 md:p-8 max-w-7xl mx-auto w-full space-y-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="flex items-center gap-3 text-3xl font-extrabold text-white">
                <Watch className="h-8 w-8 text-cyan-400" />
                Fitness Tracker
              </h1>
              <p className="mt-2 text-sm text-slate-400">
                Add wellness readings manually or stream heart rate from a Bluetooth device.
              </p>
            </div>
            <button
              type="button"
              onClick={() => void refreshReadings()}
              disabled={loadingHistory}
              className="flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-800/70 px-4 py-2 text-sm font-semibold text-slate-200 transition-colors hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <RefreshCw className={`h-4 w-4 ${loadingHistory ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>

          <LiveTrackerCard onSaved={refreshReadings} />

          {historyError && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-300"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{historyError}</span>
            </div>
          )}

          <div className="grid grid-cols-1 gap-6 2xl:grid-cols-3">
            <GlassCard gradient className="2xl:col-span-2">
              <div className="mb-6 flex items-start gap-3">
                <div className="rounded-xl bg-cyan-500/10 p-2.5 text-cyan-300">
                  <Activity className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-lg font-bold text-white">Add a reading</h2>
                  <p className="mt-1 text-xs leading-relaxed text-slate-400">
                    Enter any metrics you have. Blank fields are left out; at least one metric is
                    required.
                  </p>
                </div>
              </div>

              <form
                onSubmit={(event) => {
                  event.preventDefault();
                  void saveManualReading("save");
                }}
                className="space-y-6"
              >
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  {METRIC_FIELDS.map((field) => (
                    <label key={field.key} className="block">
                      <span className="mb-1.5 flex items-baseline justify-between gap-2 text-xs font-semibold text-slate-300">
                        <span>{field.label}</span>
                        <span className="font-normal text-slate-500">{field.unit}</span>
                      </span>
                      <input
                        type="number"
                        min={field.min}
                        max={field.max}
                        step={field.step}
                        inputMode="decimal"
                        value={metricValues[field.key]}
                        onChange={(event) => {
                          setMetricValues((current) => ({
                            ...current,
                            [field.key]: event.target.value,
                          }));
                          setFormError("");
                        }}
                        placeholder="Optional"
                        className="glass-input w-full rounded-xl px-3 py-2.5 text-sm"
                      />
                      <span className="mt-1 block text-[10px] text-slate-500">{field.hint}</span>
                    </label>
                  ))}
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <label className="block">
                    <span className="mb-1.5 block text-xs font-semibold text-slate-300">Source</span>
                    <select
                      value={source}
                      onChange={(event) => setSource(event.target.value as TrackerSource)}
                      className="glass-input w-full rounded-xl px-3 py-2.5 text-sm"
                    >
                      {SOURCE_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="block">
                    <span className="mb-1.5 block text-xs font-semibold text-slate-300">
                      Device / provider name <span className="font-normal text-slate-500">(optional)</span>
                    </span>
                    <input
                      type="text"
                      maxLength={120}
                      value={deviceName}
                      onChange={(event) => setDeviceName(event.target.value)}
                      placeholder="e.g. Apple Watch, Garmin, or notes"
                      className="glass-input w-full rounded-xl px-3 py-2.5 text-sm"
                    />
                  </label>
                </div>

                <div className="flex items-start gap-2 rounded-xl border border-slate-700/70 bg-slate-900/50 p-3 text-[11px] leading-relaxed text-slate-400">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" />
                  <p>
                    Apple Health, Google Fit, Fitbit, and Garmin cloud accounts are not connected
                    directly. Choose the source above and enter or copy those values here.
                  </p>
                </div>

                {formError && (
                  <div
                    role="alert"
                    className="flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300"
                  >
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{formError}</span>
                  </div>
                )}
                {notice && (
                  <div
                    role="status"
                    className="flex items-start gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-300"
                  >
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{notice}</span>
                  </div>
                )}

                <div className="flex flex-wrap justify-end gap-3">
                  <button
                    type="button"
                    onClick={() => {
                      setMetricValues(createEmptyMetricValues());
                      setDeviceName("");
                      setFormError("");
                      setNotice("");
                    }}
                    disabled={busy}
                    className="rounded-xl border border-slate-700 px-4 py-2.5 text-xs font-bold text-slate-300 transition-colors hover:bg-slate-800 disabled:opacity-50"
                  >
                    Clear fields
                  </button>
                  <button
                    type="submit"
                    disabled={busy}
                    className="flex items-center gap-2 rounded-xl border border-slate-600 bg-slate-800 px-4 py-2.5 text-xs font-bold text-slate-100 transition-colors hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {savingMode === "save" ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Save className="h-4 w-4" />
                    )}
                    {savingMode === "save" ? "Saving…" : "Save snapshot"}
                  </button>
                  <button
                    type="button"
                    onClick={() => void saveManualReading("assess")}
                    disabled={busy}
                    className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-500 px-4 py-2.5 text-xs font-bold text-white shadow-lg transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {savingMode === "assess" ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <ClipboardCheck className="h-4 w-4" />
                    )}
                    {savingMode === "assess" ? "Creating assessment…" : "Save & create assessment"}
                  </button>
                </div>
              </form>
            </GlassCard>

            <GlassCard gradient className="h-fit">
              <div className="mb-5 flex items-center gap-2">
                <HeartPulse className="h-5 w-5 text-rose-400" />
                <h2 className="text-lg font-bold text-white">Latest reading</h2>
              </div>
              {latestReading ? (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-cyan-300">
                      {formatSource(latestReading.source)}
                    </span>
                    <span className="flex items-center gap-1 text-[10px] text-slate-500">
                      <Clock className="h-3 w-3" />
                      {formatRecordedAt(latestReading.recorded_at)}
                    </span>
                  </div>
                  {latestReading.device_name && (
                    <p className="text-xs text-slate-400">{latestReading.device_name}</p>
                  )}
                  <ReadingMetrics reading={latestReading} />
                </div>
              ) : loadingHistory ? (
                <div className="flex items-center gap-2 py-4 text-xs text-slate-400">
                  <Loader2 className="h-4 w-4 animate-spin text-cyan-400" /> Loading readings…
                </div>
              ) : (
                <p className="py-3 text-sm text-slate-500">No readings yet. Add one using the form.</p>
              )}
            </GlassCard>
          </div>

          <GlassCard gradient>
            <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Watch className="h-5 w-5 text-indigo-300" />
                <h2 className="text-lg font-bold text-white">Reading history</h2>
                <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] font-semibold text-slate-400">
                  {readings.length}
                </span>
              </div>
              <span className="text-[10px] text-slate-500">Showing the 25 most recent readings</span>
            </div>

            {loadingHistory && readings.length === 0 ? (
              <div className="flex items-center gap-2 py-6 text-sm text-slate-400">
                <Loader2 className="h-4 w-4 animate-spin text-cyan-400" /> Loading history…
              </div>
            ) : readings.length === 0 ? (
              <p className="py-5 text-sm text-slate-500">No tracker readings have been saved yet.</p>
            ) : (
              <div className="space-y-4">
                {readings.map((reading) => (
                  <article
                    key={reading.id}
                    className="rounded-xl border border-slate-800 bg-slate-950/40 p-3 sm:p-4"
                  >
                    <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                      <div className="flex min-w-0 items-center gap-2">
                        <span className="shrink-0 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-1 text-[10px] font-bold text-indigo-300">
                          {formatSource(reading.source)}
                        </span>
                        {reading.device_name && (
                          <span className="truncate text-xs text-slate-400">{reading.device_name}</span>
                        )}
                      </div>
                      <span className="flex items-center gap-1 text-[10px] text-slate-500">
                        <Clock className="h-3 w-3" /> {formatRecordedAt(reading.recorded_at)}
                      </span>
                    </div>
                    <ReadingMetrics reading={reading} compact />
                  </article>
                ))}
              </div>
            )}
          </GlassCard>
        </main>
      </div>
    </div>
  );
}
