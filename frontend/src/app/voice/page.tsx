"use client";

import React from "react";
import { Mic, ShieldCheck } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Sidebar } from "@/components/Sidebar";
import { VoicePanel } from "@/components/VoicePanel";

export default function VoiceStressPage() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <Navbar />
      <div className="flex flex-1">
        <Sidebar />
        <main className="flex-1 p-5 md:p-8 max-w-6xl mx-auto w-full space-y-6">
          <section className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-3xl bg-gradient-to-r from-indigo-900/40 via-slate-900 to-cyan-900/30 border border-indigo-500/30">
            <div className="flex items-center gap-4">
              <div className="w-14 h-14 rounded-2xl bg-gradient-to-tr from-indigo-600 to-cyan-400 flex items-center justify-center">
                <Mic className="w-7 h-7 text-white" />
              </div>
              <div>
                <h1 className="text-2xl md:text-3xl font-extrabold text-white">Voice Stress Check</h1>
                <p className="text-sm text-slate-300 mt-1">
                  Speak for a few seconds to review speech tone and word-based indicators.
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2 text-xs text-slate-300 bg-slate-900/70 border border-slate-700 rounded-xl px-3 py-2">
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
              <span>Microphone access is requested only when you start recording.</span>
            </div>
          </section>

          <p className="text-xs text-slate-500">
            Voice analysis is an exploratory wellness signal, not a diagnosis. Results can vary with
            microphone quality, background noise, language, and speaking style.
          </p>

          <VoicePanel />
        </main>
      </div>
    </div>
  );
}
