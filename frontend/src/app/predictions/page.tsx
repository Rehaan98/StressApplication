"use client";

import React, { useCallback, useEffect, useRef, useState, Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import { Navbar } from '@/components/Navbar';
import { Sidebar } from '@/components/Sidebar';
import { GlassCard } from '@/components/GlassCard';
import { StressGauge } from '@/components/StressGauge';
import { ShapBarChart } from '@/components/ShapBarChart';
import { RagInterventionCard } from '@/components/RagInterventionCard';
import { Activity, Sparkles, Eye, TrendingUp, Layers } from 'lucide-react';
import { api } from '@/lib/api';
import { useLiveData } from '@/lib/liveData';
import Link from 'next/link';

const STRESS_GAUGE_MAP: Record<string, number> = {
  Low: 18, Moderate: 48, High: 73, Severe: 92,
};

const LEVEL_COLORS: Record<string, string> = {
  Low: 'text-emerald-400 border-emerald-500/40 bg-emerald-500/10',
  Moderate: 'text-amber-400 border-amber-500/40 bg-amber-500/10',
  High: 'text-orange-400 border-orange-500/40 bg-orange-500/10',
  Severe: 'text-rose-400 border-rose-500/40 bg-rose-500/10',
};

// Demo fallback data
const DEMO_RESULT = {
  id: 'demo',
  stress_level: 'Moderate',
  confidence_score: 0.942,
  class_probabilities: { Low: 0.04, Moderate: 0.94, High: 0.02, Severe: 0.00 },
  shap_explanation: {
    top_drivers: [
      { feature: 'total_pss', shap_value: 0.312, impact: 'increases_stress' },
      { feature: 'hrv_sdnn', shap_value: -0.218, impact: 'reduces_stress' },
      { feature: 'anxiety_score', shap_value: 0.187, impact: 'increases_stress' },
      { feature: 'sleep_hours', shap_value: -0.142, impact: 'reduces_stress' },
      { feature: 'work_stress_factor', shap_value: 0.121, impact: 'increases_stress' },
    ],
  },
  rag_interventions: [
    {
      id: 'KB-ANS-02',
      category: 'Autonomic Nervous System Regulation',
      title: 'Calm Breathing Exercise',
      summary: 'A simple 4-4-4-4 breathing pattern that calms your body and mind quickly.',
      protocol: ['Inhale through nose 4s', 'Hold 4s', 'Exhale through mouth 4s', 'Hold empty 4s — repeat 5 cycles'],
      evidence_base: 'Recommended by health researchers for quick calm',
      difficulty: 'Immediate',
      duration_min: 5,
      relevance_score: 0.89,
    },
    {
      id: 'KB-CBT-01',
      category: 'Cognitive Behavioral Therapy (CBT)',
      title: 'Reframe Your Thoughts',
      summary: 'Catch stressful thoughts and replace them with more balanced, helpful ones.',
      protocol: [
        'Catch automatic negative thoughts',
        'Examine the evidence',
        'Write a balanced alternative',
        'Break the stressor into a 5-min first step',
      ],
      evidence_base: 'A well-studied technique for anxiety and stress',
      difficulty: 'Beginner',
      duration_min: 10,
      relevance_score: 0.77,
    },
  ],
};

function PredictionContent() {
  const searchParams = useSearchParams();
  const predId = searchParams.get('id');
  const [result, setResult] = useState<any>(null);
  const [xai, setXai] = useState<any>(null);
  const [rag, setRag] = useState<any>(null);
  const [latestCombined, setLatestCombined] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [isDemo, setIsDemo] = useState(false);
  const inFlight = useRef(false);

  const refreshLatestCombined = useCallback(async () => {
    try {
      const history: any = await api.multimodalHistory(1);
      if (!Array.isArray(history) || history.length === 0) {
        setLatestCombined(null);
        return;
      }
      const detail = await api.multimodalGet(history[0].id);
      setLatestCombined(detail);
    } catch {
      // Keep the last combined result visible if a refresh fails.
    }
  }, []);

  const load = useCallback(async (showSpinner = false) => {
    if (inFlight.current) return;
    inFlight.current = true;
    if (showSpinner) setLoading(true);
    void refreshLatestCombined();

    const hydrate = async (id: string): Promise<boolean> => {
      // Primary: full prediction detail endpoint (real confidence + probabilities)
      const [detailRes, ragRes] = await Promise.allSettled([
        api.getPrediction(id),
        api.queryRAG(id),
      ]);

      const detail: any = detailRes.status === 'fulfilled' ? detailRes.value : null;
      const ragResult: any = ragRes.status === 'fulfilled' ? ragRes.value : null;

      if (detail) {
        setResult({
          id: detail.id,
          stress_level: detail.stress_level ?? 'Moderate',
          confidence_score: detail.confidence_score ?? 0,
          class_probabilities: detail.class_probabilities ?? {},
        });
        setXai({
          top_drivers: detail.shap_explanation?.top_drivers ?? [],
        });
        setRag(ragResult?.interventions ?? detail.rag_interventions ?? []);
        setIsDemo(false);
        return true;
      }

      // Fallback: compose from the explainability endpoint
      try {
        const xaiData: any = await api.getExplainability(id);
        setResult({
          id,
          stress_level: xaiData.predicted_class ?? 'Moderate',
          confidence_score: 0,
          class_probabilities: {},
        });
        setXai({
          top_drivers: xaiData.top_drivers ?? [],
        });
        setIsDemo(false);
        return true;
      } catch {
        return false;
      }
    };

    try {
      // Use the requested prediction, or load the user's latest prediction
      // when arriving from the sidebar without a query parameter.
      let latestId: string | null = null;
      try {
        const latest = await api.listPredictions(1);
        latestId = latest?.[0]?.id ?? null;
      } catch {
        latestId = null;
      }

      const requestedId = predId && predId !== 'demo' ? predId : null;
      const targetId = requestedId ?? latestId;
      const loaded = targetId ? await hydrate(targetId) : false;
      const loadedLatest = !loaded && latestId && latestId !== targetId
        ? await hydrate(latestId)
        : false;

      if (!loaded && !loadedLatest) {
        setResult(DEMO_RESULT);
        setXai({
          top_drivers: DEMO_RESULT.shap_explanation.top_drivers,
        });
        setRag(DEMO_RESULT.rag_interventions);
        setIsDemo(true);
      }
    } finally {
      inFlight.current = false;
      setLoading(false);
    }
  }, [predId, refreshLatestCombined]);

  useEffect(() => { load(); }, [load]);
  useLiveData(() => load(false), { intervalMs: 30000 });

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center p-12">
        <div className="text-center">
          <div className="w-16 h-16 border-4 border-indigo-500/30 border-t-indigo-500 rounded-full animate-spin mx-auto mb-4" />
          <p className="text-slate-300 font-semibold">Working out your stress level…</p>
          <p className="text-slate-500 text-xs mt-1">Checking your answers, understanding what matters, and preparing your coping plan</p>
        </div>
      </div>
    );
  }

  const level = result?.stress_level ?? 'Moderate';
  const badge = LEVEL_COLORS[level] ?? LEVEL_COLORS.Moderate;

  const shapDrivers = xai?.top_drivers ?? result?.shap_explanation?.top_drivers ?? [];
  const ragInterventions = rag ?? result?.rag_interventions ?? [];
  const combinedInputs = [
    { key: "questionnaire", label: "Questionnaire", data: latestCombined?.questionnaire_result },
    { key: "voice", label: "Voice", data: latestCombined?.voice_result },
    { key: "facial", label: "Face scan", data: latestCombined?.face_result },
  ];
  const combinedScore = typeof latestCombined?.overall_estimate === "number"
    ? Math.round(latestCombined.overall_estimate * 100)
    : null;

  return (
    <main className="flex-1 p-8 max-w-7xl mx-auto w-full space-y-8">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <h1 className="text-3xl font-extrabold text-white flex items-center gap-3">
          <Activity className="w-8 h-8 text-indigo-400" />
          My Stress Results
        </h1>
        <div className="flex items-center gap-3">
          {isDemo && (
            <span className="text-xs px-3 py-1 rounded-full bg-slate-700 text-slate-400 border border-slate-600">Demo Data</span>
          )}
          <span className={`px-4 py-1.5 rounded-full text-sm font-bold border uppercase tracking-wider ${badge}`}>
            {latestCombined && !isDemo ? `Questionnaire model · ${level} Risk` : `${level} Risk`}
          </span>
          {!isDemo && result?.id && (
            <Link href={`/explainability?id=${result.id}`} className="px-4 py-2 rounded-xl text-xs font-bold bg-cyan-600/20 text-cyan-300 border border-cyan-500/40 hover:bg-cyan-600/35 flex items-center gap-1.5 transition-all">
              <Eye className="w-4 h-4" /> Why This Score
            </Link>
          )}
          <Link href="/stress-check" className="px-4 py-2 rounded-xl text-xs font-bold bg-indigo-600/30 text-indigo-300 border border-indigo-500/40 hover:bg-indigo-600/50 flex items-center gap-1.5 transition-all">
            <Layers className="w-4 h-4" /> Start Stress Check
          </Link>
        </div>
      </div>

      {latestCombined && (
        <GlassCard gradient className="border border-cyan-500/30">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-white">Latest Combined Stress Check</h2>
              <p className="mt-1 text-xs text-slate-400">
                This result is calculated from the inputs listed below. Missing inputs are excluded.
              </p>
            </div>
            <span className={`rounded-full border px-3 py-1 text-xs font-bold ${LEVEL_COLORS[latestCombined.overall_category] ?? 'text-slate-300 border-slate-600 bg-slate-800'}`}>
              {latestCombined.overall_category ?? 'Uncertain'}
            </span>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-xl border border-cyan-500/20 bg-slate-950/50 p-3">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">Combined estimate</p>
              <p className="mt-1 text-2xl font-extrabold text-white">
                {combinedScore === null ? '—' : `${combinedScore}/100`}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">
                {latestCombined.available_modalities?.length
                  ? latestCombined.available_modalities.join(' + ')
                  : 'No available inputs'}
              </p>
            </div>

            {combinedInputs.map((input) => (
              <div key={input.key} className="rounded-xl border border-slate-800 bg-slate-950/50 p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{input.label}</p>
                {input.data ? (
                  <>
                    <p className="mt-1 text-xl font-extrabold text-white">
                      {typeof input.data.score === 'number'
                        ? `${Math.round(input.data.score * 100)}/100`
                        : '—'}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-400">
                      {input.data.level ?? 'Included'} · confidence {Math.round((input.data.confidence ?? 0) * 100)}%
                    </p>
                  </>
                ) : (
                  <p className="mt-2 text-xs text-slate-500">Not included in this check</p>
                )}
              </div>
            ))}
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-700/60 pt-3">
            <p className="text-xs text-slate-400">
              {latestCombined.overall_note || 'Experimental combined estimate; not a diagnosis.'}
              {latestCombined.assessment_timestamp
                ? ` · ${new Date(latestCombined.assessment_timestamp).toLocaleString()}`
                : ''}
            </p>
            <Link href="/stress-check" className="shrink-0 rounded-xl border border-cyan-500/40 bg-cyan-500/10 px-3 py-2 text-xs font-bold text-cyan-200 hover:bg-cyan-500/20">
              Run another Stress Check
            </Link>
          </div>
        </GlassCard>
      )}

      <div>
        <h2 className="text-lg font-bold text-white">Questionnaire-Based Model Prediction</h2>
        <p className="mt-1 text-xs text-slate-400">
          This prediction uses questionnaire data. The combined result above shows voice and face inputs when they were included.
        </p>
      </div>

      {/* Confidence + Class Probabilities */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <GlassCard gradient>
          <h3 className="font-bold text-white mb-4 text-base flex items-center gap-2">
            <TrendingUp className="w-5 h-5 text-indigo-400" /> Questionnaire Stress Estimate
          </h3>
          <StressGauge level={level} score={STRESS_GAUGE_MAP[level] ?? 50} />
          <div className="mt-4 pt-4 border-t border-slate-700/50 grid grid-cols-2 gap-3">
            <div className="text-center p-3 rounded-xl bg-slate-900">
              <p className="text-xs text-slate-400 uppercase tracking-wider">How sure are we?</p>
              <p className="text-2xl font-extrabold text-white mt-1">
                {((result?.confidence_score ?? 0) * 100).toFixed(1)}%
              </p>
            </div>
            <div className="text-center p-3 rounded-xl bg-slate-900">
              <p className="text-xs text-slate-400 uppercase tracking-wider">Method</p>
              <p className="text-sm font-bold text-indigo-300 mt-1">AI Analysis</p>
            </div>
          </div>
        </GlassCard>

        <GlassCard gradient>
          <h3 className="font-bold text-white mb-4 text-base">Chances of Each Stress Level</h3>
          <p className="text-xs text-slate-400 mb-4">The likelihood, based on your answers, that your stress is at each level.</p>
          <div className="space-y-3 mt-2">
            {Object.entries(result?.class_probabilities ?? {}).map(([cls, prob]: [string, any]) => (
              <div key={cls}>
                <div className="flex justify-between text-xs text-slate-300 mb-1 font-semibold">
                  <span>{cls}</span><span>{(prob * 100).toFixed(1)}%</span>
                </div>
                <div className="h-2.5 rounded-full bg-slate-800 p-0.5">
                  <div
                    className={`h-1.5 rounded-full transition-all duration-700 ${
                      cls === 'Low' ? 'bg-emerald-500'
                        : cls === 'Moderate' ? 'bg-amber-500'
                        : cls === 'High' ? 'bg-orange-500'
                        : 'bg-rose-500'
                    }`}
                    style={{ width: `${prob * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>

      {/* What affects the score */}
      <div className="grid grid-cols-1 gap-6">
        <GlassCard gradient>
          <h3 className="font-bold text-white mb-2 text-base flex items-center gap-2">
            <Eye className="w-5 h-5 text-cyan-400" /> What Raises Your Stress
          </h3>
          <p className="text-xs text-slate-400 mb-4">Red bars increase stress · Green bars reduce stress</p>
          {shapDrivers.length > 0 ? (
            <ShapBarChart drivers={shapDrivers} />
          ) : (
            <p className="text-slate-500 text-sm text-center py-8">No data available yet.</p>
          )}
        </GlassCard>
      </div>

      {/* Coping interventions */}
      {ragInterventions.length > 0 && (
        <div>
          <h2 className="text-xl font-bold text-white mb-5 flex items-center gap-2">
            <Sparkles className="w-6 h-6 text-cyan-400" />
            Your Coping Plan
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {ragInterventions.map((intervention: any) => (
              <RagInterventionCard key={intervention.id} intervention={intervention} />
            ))}
          </div>
        </div>
      )}
    </main>
  );
}

export default function PredictionsPage() {
  return (
    <div className="min-h-screen bg-slate-950 flex flex-col">
      <Navbar />
      <div className="flex flex-1">
        <Sidebar />
        <Suspense fallback={<div className="flex-1 flex items-center justify-center text-slate-400">Loading…</div>}>
          <PredictionContent />
        </Suspense>
      </div>
    </div>
  );
}
