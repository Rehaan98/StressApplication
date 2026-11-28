"use client";

import React from "react";
import { Layers } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Sidebar } from "@/components/Sidebar";
import { MultimodalPanel } from "@/components/MultimodalPanel";

export default function StressCheckPage() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <Navbar />
      <div className="flex flex-1">
        <Sidebar />
        <main className="flex-1 p-5 md:p-8 max-w-7xl mx-auto w-full space-y-6">
          <section className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-3xl bg-gradient-to-r from-violet-900/40 via-slate-900 to-cyan-900/30 border border-violet-500/30">
            <div className="flex items-center gap-4">
              <div className="w-14 h-14 rounded-2xl bg-gradient-to-tr from-violet-600 to-cyan-400 flex items-center justify-center">
                <Layers className="w-7 h-7 text-white" />
              </div>
              <div>
                <h1 className="text-2xl md:text-3xl font-extrabold text-white">Stress Check</h1>
                <p className="text-sm text-slate-300 mt-1">
                  Combine questionnaire, voice, and facial inputs in one synchronized check.
                </p>
              </div>
            </div>
          </section>

          <MultimodalPanel />
        </main>
      </div>
    </div>
  );
}
