"use client";

import React, { useEffect, useRef, useState, useCallback } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { notifyDataUpdated, useLiveData } from "@/lib/liveData";
import { GlassCard } from "@/components/GlassCard";
import { StressGauge } from "@/components/StressGauge";
import { RagInterventionCard } from "@/components/RagInterventionCard";
import {
  Mic, Square, Loader2, AlertCircle, ClipboardList, ScanFace,
  Layers, CheckCircle2, XCircle, FlaskConical, Play, Flag,
  MessageCircleHeart,
} from "lucide-react";

const GAUGE_MAP: Record<string, number> = {
  Low: 18, Moderate: 48, High: 73, Severe: 92, Uncertain: 50,
};

const LEVEL_STYLE: Record<string, string> = {
  Low: "text-emerald-300 border-emerald-500/40 bg-emerald-500/10",
  Moderate: "text-amber-300 border-amber-500/40 bg-amber-500/10",
  High: "text-orange-300 border-orange-500/40 bg-orange-500/10",
  Severe: "text-rose-300 border-rose-500/40 bg-rose-500/10",
  Uncertain: "text-slate-300 border-slate-600 bg-slate-800",
};

type WizardStep = "questionnaire" | "voice" | "face" | "result";

function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const result = reader.result as string;
      const i = result.indexOf(",");
      resolve(i >= 0 ? result.slice(i + 1) : result);
    };
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

export const MultimodalPanel: React.FC = () => {
  // Evaluations run in order: questionnaire → voice → face → combined result.
  const [sessionId, setSessionId] = useState("");
  const [step, setStep] = useState<WizardStep>("questionnaire");
  const [consentMic, setConsentMic] = useState(false);
  const [consentCam, setConsentCam] = useState(false);
  const [assessments, setAssessments] = useState<any[]>([]);
  const [assessmentId, setAssessmentId] = useState("");
  const [loadingAssessments, setLoadingAssessments] = useState(true);
  const [voiceText, setVoiceText] = useState("");
  const [recording, setRecording] = useState(false);
  const [camOn, setCamOn] = useState(false);
  const [busy, setBusy] = useState(false);
  const [live, setLive] = useState<any>(null);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const streamRef = useRef<MediaStream | null>(null);
  const recRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const camStreamRef = useRef<MediaStream | null>(null);

  const loadAssessments = useCallback(async () => {
    try {
      const items: any = await api.listAssessments();
      const list = Array.isArray(items) ? items : [];
      setAssessments(list);
      setAssessmentId((current) => current || (list[0]?.id ?? ""));
    } catch {
      // Retain the current questionnaire choices if a refresh fails.
    } finally {
      setLoadingAssessments(false);
    }
  }, []);

  useEffect(() => {
    void loadAssessments();
    return () => {
      streamRef.current?.getTracks().forEach((t) => { try { t.stop(); } catch {} });
      camStreamRef.current?.getTracks().forEach((t) => { try { t.stop(); } catch {} });
    };
  }, [loadAssessments]);
  useLiveData(loadAssessments);

  const refreshLive = useCallback(async (sid: string) => {
    try {
      setLive(await api.mmSessionLive(sid));
    } catch { /* provisional is best-effort */ }
  }, []);

  const start = useCallback(async () => {
    if (!assessmentId) {
      setError("Complete the Questionnaire first, then select its result here.");
      return;
    }
    setError(null);
    setBusy(true);
    let newSessionId = "";
    try {
      const s = await api.mmSessionStart();
      newSessionId = s.session_id;
      await api.mmSessionQuestionnaire(newSessionId, assessmentId);
      setSessionId(newSessionId);
      setLive(null);
      setResult(null);
      setVoiceText("");
      await refreshLive(newSessionId);
      setStep("voice");
    } catch (e: any) {
      if (newSessionId) {
        try { await api.mmSessionCancel(newSessionId); } catch { /* drop local session state below */ }
        setSessionId("");
      }
      setError(e?.response?.data?.detail || "Could not start the combined check or attach the selected questionnaire. Please try again.");
    } finally {
      setBusy(false);
    }
  }, [assessmentId, refreshLive]);

  const cancel = useCallback(async () => {
    if (!sessionId) return;
    try { await api.mmSessionCancel(sessionId); } catch { /* local close anyway */ }
    streamRef.current?.getTracks().forEach((t) => { try { t.stop(); } catch {} });
    camStreamRef.current?.getTracks().forEach((t) => { try { t.stop(); } catch {} });
    streamRef.current = null;
    camStreamRef.current = null;
    setSessionId("");
    setLive(null);
    setRecording(false);
    setCamOn(false);
    setVoiceText("");
    setConsentMic(false);
    setConsentCam(false);
    setStep("questionnaire");
  }, [sessionId]);

  const toggleRecord = useCallback(async () => {
    if (recording) {
      const rec = recRef.current;
      if (rec && rec.state !== "inactive") { try { rec.stop(); } catch {} }
      return;
    }
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const rec = new MediaRecorder(stream);
      recRef.current = rec;
      chunksRef.current = [];
      rec.ondataavailable = (e: BlobEvent) => { if (e.data?.size) chunksRef.current.push(e.data); };
      rec.onstop = async () => {
        const blob = new Blob(chunksRef.current, { type: rec.mimeType || "audio/webm" });
        setRecording(false);
        streamRef.current?.getTracks().forEach((t) => { try { t.stop(); } catch {} });
        streamRef.current = null;
        recRef.current = null;
        if (blob.size < 800) {
          setError("Nothing was recorded — try again, or type your words and press Send voice words.");
          return;
        }
        let words = voiceText.trim();
        try {
          const base64 = await blobToBase64(blob);
          setBusy(true);
          await api.mmSessionVoice(sessionId, { audio_base64: base64, ...(words ? { transcript: words } : {}) });
          await refreshLive(sessionId);
        } catch (e: any) {
          setError(e?.response?.data?.detail || "Voice analysis failed for that clip.");
        } finally {
          setBusy(false);
        }
      };
      rec.start(250);
      setRecording(true);
    } catch (e: any) {
      setError(e?.name === "NotAllowedError"
        ? "Microphone permission denied — allow it, or continue with questionnaire and face scan."
        : "Could not access the microphone.");
    }
  }, [recording, sessionId, voiceText, refreshLive]);

  const sendVoiceWords = useCallback(async () => {
    const words = voiceText.trim();
    if (!sessionId || !words || busy) return;
    setBusy(true);
    setError(null);
    try {
      await api.mmSessionVoice(sessionId, { transcript: words });
      await refreshLive(sessionId);
    } catch (e: any) {
      setError(e?.response?.data?.detail || "Voice words could not be added.");
    } finally {
      setBusy(false);
    }
  }, [sessionId, voiceText, busy, refreshLive]);

  const toggleCam = useCallback(async () => {
    if (camOn) {
      camStreamRef.current?.getTracks().forEach((t) => { try { t.stop(); } catch {} });
      camStreamRef.current = null;
      setCamOn(false);
      return;
    }
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } });
      camStreamRef.current = s;
      setCamOn(true);
      setTimeout(() => { if (videoRef.current) videoRef.current.srcObject = s; }, 50);
    } catch {
      setError("Could not access the camera. The session continues with voice and questionnaire.");
    }
  }, [camOn]);

  const snapFace = useCallback(async () => {
    const v = videoRef.current;
    if (!v || !v.videoWidth || !sessionId || busy) return;
    const c = document.createElement("canvas");
    const scale = Math.min(1, 640 / v.videoWidth);
    c.width = Math.round(v.videoWidth * scale);
    c.height = Math.round(v.videoHeight * scale);
    c.getContext("2d")?.drawImage(v, 0, 0, c.width, c.height);
    const image = c.toDataURL("image/jpeg", 0.85).split(",")[1];
    setBusy(true);
    setError(null);
    try {
      await api.mmSessionFace(sessionId, { image_base64: image });
      await refreshLive(sessionId);
    } catch (e: any) {
      setError(e?.response?.data?.detail || "That frame couldn't be analyzed (no face / poor light?). Try again.");
    } finally {
      setBusy(false);
    }
  }, [sessionId, busy, refreshLive]);

  const finish = useCallback(async () => {
    if (!sessionId || busy) return;
    if (!live?.questionnaire_result || !live?.voice_result || !live?.face_result) {
      setError("Complete the questionnaire, voice, and face steps before combining results.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await api.mmSessionFinalize(sessionId);
      setResult(res);
      setLive(null);
      notifyDataUpdated(true);
      streamRef.current?.getTracks().forEach((t) => { try { t.stop(); } catch {} });
      camStreamRef.current?.getTracks().forEach((t) => { try { t.stop(); } catch {} });
      setRecording(false);
      setCamOn(false);
      setSessionId("");
      setStep("result");
    } catch (e: any) {
      setError(e?.response?.data?.detail || "Finalize needs at least one valid input.");
    } finally {
      setBusy(false);
    }
  }, [sessionId, busy, live]);

  const startAnotherCheck = () => {
    setResult(null);
    setLive(null);
    setError(null);
    setSessionId("");
    setVoiceText("");
    setStep("questionnaire");
    setConsentMic(false);
    setConsentCam(false);
  };

  const talkAboutResult = useCallback(() => {
    if (!result) return;
    const toIndicator = (modality: any) => modality ? {
      score: typeof modality.score === "number" ? Math.round(modality.score * 100) : undefined,
      level: modality.level,
      confidence: modality.confidence,
    } : undefined;
    const brief = {
      category: result.overall_category,
      score: result.overall_estimate,
      confidence: typeof result.uncertainty === "number"
        ? Math.max(0, Math.min(1, 1 - result.uncertainty))
        : undefined,
      modalities: result.available_modalities ?? [],
      note: result.overall_note ?? "",
      questionnaire_indicators: result.questionnaire_result ? {
        ...toIndicator(result.questionnaire_result),
        pss_total: result.questionnaire_result.detail?.raw_score,
      } : undefined,
      voice_indicators: result.voice_result ? {
        ...toIndicator(result.voice_result),
        audio_level: result.voice_result.detail?.audio_level,
      } : undefined,
      webcam_indicators: result.face_result ? {
        ...toIndicator(result.face_result),
        emotion: result.face_result.detail?.emotion,
      } : undefined,
    };
    try { sessionStorage.setItem("stressai-result-brief", JSON.stringify(brief)); } catch { /* ignore */ }
  }, [result]);

  const mods = (src: any) => [
    { key: "questionnaire", label: "Questionnaire", icon: ClipboardList, data: src?.questionnaire_result },
    { key: "voice", label: "Voice", icon: Mic, data: src?.voice_result },
    { key: "facial", label: "Face scan", icon: ScanFace, data: src?.face_result },
  ];

  const shown = result ?? live;
  const isFinal = !!result;
  const progressSteps = ["Questionnaire", "Voice", "Face", "Combined result"];
  const activeStepIndex = isFinal
    ? 3
    : step === "questionnaire"
      ? 0
      : step === "voice"
        ? 1
        : 2;

  return (
    <GlassCard gradient className="border border-violet-500/30">
      <div className="flex items-center gap-2 mb-1">
        <Layers className="w-5 h-5 text-violet-300" />
        <h3 className="font-bold text-white text-base">Unified Multimodal Assessment</h3>
        <span className="text-[10px] px-2 py-0.5 rounded-full bg-violet-500/15 text-violet-200 border border-violet-500/30 flex items-center gap-1">
          <FlaskConical className="w-3 h-3" /> experimental fusion
        </span>
        {live && !result && (
          <span className="text-[10px] px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-200 border border-amber-500/30">
            provisional — updates live
          </span>
        )}
      </div>
      <p className="text-xs text-slate-400 mb-4">
        Complete the questionnaire, then the voice check, then the face scan. The final result combines all three evaluations.
        This is an experimental wellness estimate, not a diagnosis.
      </p>

      <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {progressSteps.map((label, index) => (
          <div
            key={label}
            className={`rounded-lg border px-2 py-2 text-center text-[10px] font-semibold sm:text-xs ${
              index < activeStepIndex
                ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                : index === activeStepIndex
                  ? "border-violet-500/50 bg-violet-500/15 text-violet-200"
                  : "border-slate-800 bg-slate-900/50 text-slate-500"
            }`}
          >
            <span className="mr-1 opacity-70">{index + 1}.</span>{label}
          </div>
        ))}
      </div>

      {!sessionId && !result && (
        <div className="rounded-xl border border-slate-700 bg-slate-900/60 p-4 space-y-3">
          <div>
            <h4 className="text-sm font-bold text-white">Step 1 · Select your Questionnaire result</h4>
            <p className="mt-1 text-xs text-slate-400">
              Complete the Questionnaire first, then choose it here. Next, the page will guide you through the voice and face evaluations in order.
            </p>
          </div>
          {loadingAssessments ? (
            <div className="flex items-center gap-2 py-2 text-xs text-slate-400">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading questionnaires…
            </div>
          ) : assessments.length === 0 ? (
            <div className="rounded-lg border border-amber-500/25 bg-amber-500/5 p-3 text-xs text-slate-300">
              <p>There are no completed questionnaires yet. Complete one before starting this check.</p>
              <Link href="/assessment" className="mt-2 inline-flex items-center gap-1 font-semibold text-indigo-300 underline">
                Go to Questionnaire <ClipboardList className="h-3.5 w-3.5" />
              </Link>
            </div>
          ) : (
            <>
              <label className="block text-xs font-semibold text-slate-300">
                Completed questionnaire (recent results are best for this combined check)
                <select
                  value={assessmentId}
                  onChange={(e) => setAssessmentId(e.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-slate-700 bg-slate-800 p-2.5 text-sm text-slate-200"
                >
                  {assessments.map((a: any) => (
                    <option key={a.id} value={a.id}>
                      PSS-10 {a.total_pss ?? "?"}/40 · {a.created_at ? new Date(a.created_at).toLocaleDateString() : ""}
                    </option>
                  ))}
                </select>
              </label>
              <button
                onClick={start}
                disabled={busy || !assessmentId}
                className="w-full rounded-xl bg-gradient-to-r from-violet-600 to-cyan-500 px-4 py-2.5 text-sm font-bold text-white flex items-center justify-center gap-2 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                {busy ? "Starting…" : "Use Questionnaire & Continue to Voice"}
              </button>
            </>
          )}
        </div>
      )}

      {sessionId && step === "voice" && (
        <div className="rounded-xl border border-slate-700 bg-slate-900/60 p-4 space-y-3">
          <div>
            <h4 className="text-sm font-bold text-white">Step 2 · Voice Stress Check</h4>
            <p className="mt-1 text-xs text-slate-400">
              Record a short spoken sample, or type the words you want evaluated. The voice result is required to continue.
            </p>
          </div>
          <label className="flex items-start gap-2 text-xs text-slate-300 cursor-pointer">
            <input type="checkbox" checked={consentMic} onChange={(e) => setConsentMic(e.target.checked)} className="mt-0.5 accent-violet-400" />
            <span>I consent to microphone use for this voice evaluation. Audio is analyzed for this check and not kept as a recording.</span>
          </label>
          <div className="flex flex-wrap gap-2">
            <button onClick={toggleRecord} disabled={!consentMic || busy}
              className={`flex-1 min-w-36 px-3 py-2.5 rounded-xl text-sm font-semibold border flex items-center justify-center gap-2 disabled:opacity-50 ${
                recording ? "bg-rose-500/15 text-rose-200 border-rose-500/40 animate-pulse" : "bg-indigo-500/15 text-indigo-200 border-indigo-500/40"}`}>
              {recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              {recording ? "Stop recording" : "Record voice"}
            </button>
            {recording && <span className="self-center text-xs text-rose-300">Recording…</span>}
          </div>
          <label className="block text-xs font-semibold text-slate-300">
            Or enter spoken words
            <textarea value={voiceText} onChange={(e) => setVoiceText(e.target.value)} rows={3}
              placeholder="Type what you said…"
              className="mt-1.5 w-full rounded-lg bg-slate-800 border border-slate-700 text-sm text-slate-200 p-2.5 placeholder:text-slate-500" />
          </label>
          <div className="flex flex-wrap justify-between gap-2">
            <button onClick={cancel} className="px-3 py-2 rounded-xl text-xs font-semibold text-slate-300 border border-slate-600 hover:border-rose-400">
              Cancel check
            </button>
            <div className="flex gap-2">
              <button onClick={sendVoiceWords} disabled={busy || !voiceText.trim()}
                className="px-3 py-2 rounded-xl text-xs font-bold bg-teal-500/15 text-teal-200 border border-teal-500/40 disabled:opacity-50">
                {busy ? "Analyzing…" : "Evaluate words"}
              </button>
              <button onClick={() => setStep("face")} disabled={busy || recording || !live?.voice_result}
                className="px-4 py-2 rounded-xl text-xs font-bold bg-gradient-to-r from-violet-600 to-cyan-500 text-white disabled:cursor-not-allowed disabled:opacity-50">
                Continue to Face Scan →
              </button>
            </div>
          </div>
        </div>
      )}

      {sessionId && step === "face" && (
        <div className="rounded-xl border border-slate-700 bg-slate-900/60 p-4 space-y-3">
          <div>
            <h4 className="text-sm font-bold text-white">Step 3 · Face Stress Scan</h4>
            <p className="mt-1 text-xs text-slate-400">
              Analyze a clear, well-lit face frame. This is an experimental expression signal, not a direct measure of stress.
            </p>
          </div>
          <label className="flex items-start gap-2 text-xs text-slate-300 cursor-pointer">
            <input type="checkbox" checked={consentCam} onChange={(e) => setConsentCam(e.target.checked)} className="mt-0.5 accent-violet-400" />
            <span>I consent to camera use for this face evaluation. Frames are analyzed but not stored as images.</span>
          </label>
          {!camOn ? (
            <button onClick={toggleCam} disabled={!consentCam || busy}
              className="w-full rounded-xl border border-violet-500/40 bg-violet-500/15 px-3 py-2.5 text-sm font-semibold text-violet-200 flex items-center justify-center gap-2 disabled:opacity-50">
              <ScanFace className="h-4 w-4" /> Open camera
            </button>
          ) : (
            <div className="mx-auto max-w-2xl space-y-2">
              <video ref={videoRef} autoPlay muted playsInline className="w-full aspect-video rounded-xl border border-slate-700 bg-black object-cover" />
              <div className="flex flex-wrap gap-2">
                <button onClick={snapFace} disabled={busy} className="flex-1 rounded-xl border border-violet-500/40 bg-violet-500/20 px-3 py-2 text-xs font-bold text-violet-200 disabled:opacity-50">
                  {busy ? "Analyzing frame…" : live?.face_result ? "Analyze another frame" : "Analyze this frame"}
                </button>
                <button onClick={toggleCam} className="rounded-xl border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:text-white">Close camera</button>
              </div>
            </div>
          )}
          {!camOn && <video ref={videoRef} className="hidden" />}
          {live?.face_result && (
            <p className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-2.5 text-xs text-emerald-200">
              Face evaluation added ({live.face_result.level ?? "signal received"}). You can analyze another frame or finish the combined check.
            </p>
          )}
          <div className="flex flex-wrap justify-between gap-2">
            <button onClick={() => setStep("voice")} className="px-3 py-2 rounded-xl text-xs font-semibold text-slate-300 border border-slate-600 hover:border-indigo-400">
              ← Back to Voice
            </button>
            <div className="flex gap-2">
              <button onClick={cancel} className="px-3 py-2 rounded-xl text-xs font-semibold text-slate-300 border border-slate-600 hover:border-rose-400">
                Cancel check
              </button>
              <button onClick={finish} disabled={busy || !live?.questionnaire_result || !live?.voice_result || !live?.face_result}
                className="rounded-xl bg-gradient-to-r from-violet-600 to-cyan-500 px-4 py-2.5 text-sm font-bold text-white flex items-center justify-center gap-2 disabled:cursor-not-allowed disabled:opacity-50">
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Flag className="h-4 w-4" />}
                {busy ? "Combining…" : "Finish & combine all 3 results"}
              </button>
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-200 flex gap-2 mb-3">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" /><span>{error}</span>
        </div>
      )}

      {shown && (
        <div className="mt-4 pt-4 border-t border-slate-700/50 space-y-4">
          <div className={`p-4 rounded-2xl border text-center ${LEVEL_STYLE[shown.overall_category] ?? LEVEL_STYLE.Uncertain}`}>
            <p className="text-[11px] uppercase tracking-wider opacity-80">
              {isFinal ? "Unified estimate" : "Provisional estimate"} · {shown.overall_category}
            </p>
            <p className="text-3xl font-extrabold text-white mt-1">
              {shown.overall_estimate != null ? `${Math.round(shown.overall_estimate * 100)}/100` : "—"}
            </p>
            <p className="text-xs mt-1 opacity-80">{shown.overall_note}</p>
            <p className="text-[11px] mt-1 opacity-70">
              Reliability {(100 * (1 - (shown.uncertainty ?? 0))).toFixed(0)}% · {shown.fusion_method}
            </p>
          </div>

          <StressGauge level={shown.overall_category === "Uncertain" ? "Moderate" : shown.overall_category}
            score={shown.overall_estimate != null ? Math.round(shown.overall_estimate * 100) : GAUGE_MAP.Uncertain} />

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            {mods(shown).map((m) => (
              <div key={m.key} className={`rounded-xl border p-2.5 ${m.data ? "border-slate-600 bg-slate-900/70" : "border-slate-800 bg-slate-900/40 opacity-60"}`}>
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-200">{m.label}</span>
                  {m.data
                    ? <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                    : <span className="text-[10px] text-slate-500 flex items-center gap-1"><XCircle className="w-3 h-3" /> not included</span>}
                </div>
                {m.data ? (
                  <>
                    <p className="text-lg font-extrabold text-white mt-0.5">
                      {m.data.score != null ? `${Math.round(m.data.score * 100)}` : "—"}
                      <span className="text-[11px] font-semibold text-slate-400"> · {m.data.level}</span>
                    </p>
                    <p className="text-[11px] text-slate-400">
                      confidence {Math.round((m.data.confidence ?? 0) * 100)}%
                      {m.data.updated_at ? ` · ${new Date(m.data.updated_at * 1000).toLocaleTimeString()}` : ""}
                      {m.data.stale ? " · stale" : ""}
                    </p>
                    {m.key === "questionnaire" && m.data.detail?.interpretation && (
                      <p className="text-[11px] text-slate-300 mt-1">{m.data.detail.interpretation}</p>
                    )}
                    {m.key === "voice" && m.data.detail?.explanation && (
                      <p className="text-[11px] text-slate-300 mt-1 line-clamp-3">{m.data.detail.explanation}</p>
                    )}
                    {m.key === "facial" && m.data.detail?.emotion && (
                      <p className="text-[11px] text-slate-300 mt-1 capitalize">read as: {m.data.detail.emotion}</p>
                    )}
                  </>
                ) : (
                  <p className="text-[11px] text-slate-500 mt-1">Left out — never counted as zero.</p>
                )}
              </div>
            ))}
          </div>

          {(shown.contributing_factors?.length ?? 0) > 0 && (
            <div className="rounded-xl border border-slate-700 bg-slate-900/60 p-3">
              <p className="text-[11px] uppercase tracking-wider text-slate-400 mb-1.5">Why this result (actual evidence)</p>
              <ul className="text-xs text-slate-200 space-y-1 list-disc list-inside">
                {shown.contributing_factors.map((f: any, i: number) => (
                  <li key={i}><span className="text-slate-400">[{f.source}]</span> {f.text}</li>
                ))}
              </ul>
            </div>
          )}

          {(shown.limitations?.length ?? 0) > 0 && (
            <div className="rounded-xl border border-amber-500/25 bg-amber-950/10 p-3">
              <p className="text-[11px] uppercase tracking-wider text-amber-200 mb-1.5">Limitations</p>
              <ul className="text-[11px] text-slate-300 space-y-1 list-disc list-inside">
                {shown.limitations.map((l: string, i: number) => <li key={i}>{l}</li>)}
              </ul>
            </div>
          )}

          {(shown.recommendations?.length ?? 0) > 0 && isFinal && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {shown.recommendations.map((iv: any) => (
                <RagInterventionCard key={iv.id || iv.title} intervention={iv} />
              ))}
            </div>
          )}

          {isFinal && (
            <div className="space-y-2">
              <Link href="/conversation" onClick={talkAboutResult}
                className="flex items-center justify-center gap-2 w-full px-4 py-2.5 rounded-xl text-sm font-bold bg-teal-500/15 text-teal-200 border border-teal-500/40 hover:bg-teal-500/25 transition-all">
                <MessageCircleHeart className="w-4 h-4" /> Talk about this result with the companion
              </Link>
              <button onClick={startAnotherCheck}
                className="w-full rounded-xl border border-slate-600 px-4 py-2 text-xs font-semibold text-slate-300 hover:border-violet-400 hover:text-white">
                Start another combined check
              </button>
            </div>
          )}
        </div>
      )}
    </GlassCard>
  );
};
