"use client";

import React, { useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { Sidebar } from "@/components/Sidebar";
import { GlassCard } from "@/components/GlassCard";
import { ConversationBot, CompanionStressContext } from "@/components/ConversationBot";
import { HeartHandshake, ShieldCheck, Mic, Volume2, Sparkles } from "lucide-react";
import { api, session } from "@/lib/api";
import Link from "next/link";

const VOICE_READING_MAX_AGE_MS = 24 * 60 * 60 * 1000;

function timestampMs(value: unknown): number {
  if (typeof value === "number" && Number.isFinite(value)) {
    return value < 1_000_000_000_000 ? value * 1000 : value;
  }
  if (typeof value === "string") {
    const parsed = Date.parse(value);
    return Number.isFinite(parsed) ? parsed : 0;
  }
  return 0;
}

function indicatorFromModality(modality: any, extra: Record<string, unknown> = {}) {
  if (!modality) return undefined;
  return {
    ...(typeof modality.score === "number" ? { score: Math.round(modality.score * 100) } : {}),
    ...(modality.level ? { level: modality.level } : {}),
    ...(typeof modality.confidence === "number" ? { confidence: modality.confidence } : {}),
    ...extra,
  };
}

function contextFromCombinedResult(result: any): CompanionStressContext {
  const questionnaire = result?.questionnaire_result;
  const voice = result?.voice_result;
  const face = result?.face_result;
  return {
    ...(typeof result?.overall_estimate === "number" ? { stress_score: result.overall_estimate } : {}),
    ...(result?.overall_category ? { stress_level: result.overall_category } : {}),
    ...(typeof result?.uncertainty === "number"
      ? { confidence: Math.max(0, Math.min(1, 1 - result.uncertainty)) }
      : {}),
    ...(questionnaire ? {
      questionnaire_indicators: {
        ...(typeof questionnaire.level === "string" ? { level: questionnaire.level } : {}),
        ...(typeof questionnaire.confidence === "number" ? { confidence: questionnaire.confidence } : {}),
        ...(typeof questionnaire.detail?.raw_score === "number"
          ? { pss_total: questionnaire.detail.raw_score }
          : {}),
      },
    } : {}),
    ...(voice ? {
      voice_indicators: indicatorFromModality(voice, {
        ...(voice.detail?.audio_level ? { audio_level: voice.detail.audio_level } : {}),
      }),
    } : {}),
    ...(face ? {
      webcam_indicators: indicatorFromModality(face, {
        ...(face.detail?.emotion ? { emotion: face.detail.emotion } : {}),
      }),
    } : {}),
  };
}

export default function ConversationPage() {
  const [stress, setStress] = useState<CompanionStressContext | null>(null);
  const [stressLabel, setStressLabel] = useState("");
  const [openingMessage, setOpeningMessage] = useState<string | null>(null);
  const [stressContextLoading, setStressContextLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    const loadLatestStress = async () => {
      // An explicit "talk about this result" handoff wins over background data.
      try {
        const raw = sessionStorage.getItem("stressai-result-brief");
        if (raw) {
          sessionStorage.removeItem("stressai-result-brief");
          const brief = JSON.parse(raw);
          const category = String(brief?.category ?? "");
          const modalities = Array.isArray(brief?.modalities) ? brief.modalities : [];
          if (category) {
            if (cancelled) return;
            setOpeningMessage(
              `I just got my combined stress check result: ${category}` +
              (modalities.length ? ` based on ${modalities.join(", ")}` : "") +
              `. ${String(brief?.note ?? "").slice(0, 200)} Can you help me understand it and what might help?`
            );
            setStress({
              ...(typeof brief?.score === "number" ? { stress_score: brief.score } : {}),
              stress_level: category,
              ...(typeof brief?.confidence === "number" ? { confidence: brief.confidence } : {}),
              ...(brief?.voice_indicators ? { voice_indicators: brief.voice_indicators } : {}),
              ...(brief?.webcam_indicators ? { webcam_indicators: brief.webcam_indicators } : {}),
              ...(brief?.questionnaire_indicators
                ? { questionnaire_indicators: brief.questionnaire_indicators }
                : {}),
            });
            setStressLabel(`combined stress check · ${modalities.join(" + ") || category}`);
            return;
          }
        }
      } catch { /* fall through to the latest saved reading */ }

      const candidates: Array<{
        timestamp: number;
        context: CompanionStressContext;
        label: string;
      }> = [];

      // A finalized synchronized check is the best source because its inputs
      // were collected together and its per-modality scores are persisted.
      const [combinedRes, predictionRes, facialRes] = await Promise.allSettled([
        api.multimodalHistory(1),
        api.listPredictions(1),
        api.getFacialHistory(1),
      ]);

      if (combinedRes.status === "fulfilled" && combinedRes.value?.[0]?.id) {
        try {
          const combined = await api.multimodalGet(combinedRes.value[0].id);
          const available = Array.isArray(combined.available_modalities)
            ? combined.available_modalities
            : [];
          candidates.push({
            timestamp: timestampMs(combined.assessment_timestamp ?? combinedRes.value[0].created_at),
            context: contextFromCombinedResult(combined),
            label: `combined check · ${available.join(" + ") || combined.overall_category}`,
          });
        } catch { /* try another available reading */ }
      }

      if (predictionRes.status === "fulfilled" && predictionRes.value?.[0]) {
        const prediction = predictionRes.value[0];
        candidates.push({
          timestamp: timestampMs(prediction.created_at),
          context: {
            stress_level: prediction.stress_level,
            confidence: prediction.confidence_score,
            questionnaire_indicators: {
              level: prediction.stress_level,
              confidence: prediction.confidence_score,
              source: "questionnaire-based model prediction",
            },
          },
          label: `questionnaire prediction · ${prediction.stress_level}`,
        });
      }

      if (facialRes.status === "fulfilled" && facialRes.value?.items?.[0]) {
        const face = facialRes.value.items[0];
        candidates.push({
          timestamp: timestampMs(face.created_at),
          context: {
            stress_score: face.stress_score,
            stress_level: face.stress_level,
            confidence: face.confidence_score,
            webcam_indicators: {
              score: face.stress_score,
              level: face.stress_level,
              confidence: face.confidence_score,
              emotion: face.dominant_emotion,
              experimental: true,
            },
          },
          label: `face expression signal · ${face.stress_level}`,
        });
      }

      // Standalone voice checks are held in session storage only (no audio or
      // transcript). This makes the latest result available to the companion
      // when navigating in the same tab, without persisting voice recordings.
      try {
        const userId = session.getUser()?.id ?? "guest";
        const rawVoice = sessionStorage.getItem(`stressai-latest-voice-reading:${userId}`);
        if (rawVoice) {
          const voice = JSON.parse(rawVoice);
          const timestamp = timestampMs(voice.timestamp);
          if (timestamp && Date.now() - timestamp <= VOICE_READING_MAX_AGE_MS) {
            candidates.push({
              timestamp,
              context: {
                stress_score: voice.stress_score,
                stress_level: voice.stress_level,
                confidence: voice.confidence,
                voice_indicators: voice.voice_indicators ?? {},
              },
              label: `voice check · ${voice.stress_level}`,
            });
          }
        }
      } catch { /* browser storage may be disabled or contain invalid data */ }

      if (cancelled) return;
      candidates.sort((a, b) => b.timestamp - a.timestamp);
      const latest = candidates[0];
      if (latest) {
        setStress(latest.context);
        setStressLabel(latest.label);
      }
    };

    void loadLatestStress().finally(() => {
      if (!cancelled) setStressContextLoading(false);
    });
    return () => { cancelled = true; };
  }, []);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <Navbar />
      <div className="flex flex-1">
        <Sidebar />
        <main className="flex-1 p-8 max-w-6xl mx-auto w-full space-y-6">
          <div>
            <h1 className="text-3xl font-extrabold text-white flex items-center gap-3">
              <HeartHandshake className="w-8 h-8 text-teal-300" />
              Calm Companion
            </h1>
            <p className="text-slate-400 mt-2 text-sm max-w-2xl">
              A calm place to talk things through — by voice or by typing. The companion
              listens, asks one gentle question at a time, and can guide you through
              breathing, grounding, or sorting out what&apos;s on your mind. No pressure, ever.
            </p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
            <div className="lg:col-span-2">
              {stressContextLoading ? (
                <GlassCard className="flex min-h-48 items-center justify-center text-sm text-slate-400">
                  Checking for a recent stress result…
                </GlassCard>
              ) : (
                <ConversationBot initialStressContext={stress} stressSourceLabel={stressLabel} openingMessage={openingMessage} />
              )}
            </div>

            <div className="space-y-4">
              <GlassCard className="border border-teal-500/20">
                <h3 className="font-bold text-white text-sm mb-2 flex items-center gap-2">
                  <Mic className="w-4 h-4 text-teal-300" /> How voice chat works
                </h3>
                <ol className="text-xs text-slate-300 space-y-1.5 list-decimal list-inside leading-relaxed">
                  <li>Tap the microphone and talk naturally.</li>
                  <li>Tap stop — your words are transcribed and sent to the companion.</li>
                  <li>The companion replies in text and speaks aloud.</li>
                  <li>Interrupt anytime: tap the mic or press Stop. ✕ discards a take.</li>
                </ol>
                <p className="text-[11px] text-slate-500 mt-2 flex items-center gap-1">
                  <Volume2 className="w-3 h-3" /> Use the speaker icon to mute or unmute spoken replies.
                </p>
              </GlassCard>

              <GlassCard className="border border-cyan-500/20">
                <h3 className="font-bold text-white text-sm mb-2 flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-cyan-300" /> Want step-by-step exercises?
                </h3>
                <p className="text-xs text-slate-300 leading-relaxed">
                  The companion can guide you right here, or you can browse the full
                  library of coping exercises matched to how you feel.
                </p>
                <Link
                  href="/rag-coping"
                  className="mt-3 inline-block px-4 py-2 rounded-xl text-xs font-bold bg-cyan-500/20 text-cyan-200 border border-cyan-500/40 hover:bg-cyan-500/30 transition-all"
                >
                  Open Coping Help →
                </Link>
              </GlassCard>

              <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-700 flex items-start gap-3">
                <ShieldCheck className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
                <div className="text-xs text-slate-300 leading-relaxed">
                  <strong className="text-emerald-300">Private by design:</strong> this chat
                  stays in your current session and is never stored as a medical record. The
                  sharing toggle controls whether a result summary and modality indicators are
                  sent — never webcam images or voice recordings.
                  The companion is supportive, not a diagnosis — if you&apos;re ever in crisis,
                  please contact someone you trust or your local emergency support.
                </div>
              </div>
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
