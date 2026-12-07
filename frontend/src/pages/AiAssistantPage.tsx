import { useEffect, useId, useState, type FormEvent, type KeyboardEvent } from 'react';
import { Bot, Cpu, Send, Sparkles } from 'lucide-react';
import {
  askAiAssistant,
  explainWithAi,
  fetchFacilities,
  fetchMedicines,
} from '../api/client';
import { ErrorAlert, LoadingState, SimulationBanner } from '../components';
import type {
  AiFocus,
  AiInsightResponse,
  FacilitySummary,
  MedicineSummary,
} from '../types/supplyChain';

const SUGGESTED_QUESTIONS: string[] = [
  'Which medicines are at the highest risk of stockout?',
  'Which facilities require urgent replenishment?',
  'Where can medicine stock be redistributed?',
  'Which batches are likely to expire?',
  'What procurement actions should be prioritised?',
];

const FOCUS_OPTIONS: Array<{ value: AiFocus; label: string }> = [
  { value: 'network', label: 'Network Brief' },
  { value: 'stockout', label: 'Stockout Risks' },
  { value: 'expiry', label: 'Expiry & FEFO' },
  { value: 'redistribution', label: 'Redistribution' },
  { value: 'procurement', label: 'Procurement' },
];

interface ConversationTurn {
  id: number;
  prompt: string;
  response: AiInsightResponse;
}

export function AiAssistantPage() {
  const [facilities, setFacilities] = useState<FacilitySummary[]>([]);
  const [medicines, setMedicines] = useState<MedicineSummary[]>([]);
  const [facilityId, setFacilityId] = useState('');
  const [medicineId, setMedicineId] = useState('');
  const [question, setQuestion] = useState('');
  const [turns, setTurns] = useState<ConversationTurn[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const facId = useId();
  const medId = useId();
  const questionId = useId();

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([fetchFacilities(controller.signal), fetchMedicines(controller.signal)])
      .then(([facData, medData]) => {
        setFacilities(facData);
        setMedicines(medData);
      })
      .catch(() => {
        // Scope filters are optional; main AI endpoint surfaces errors clearly if backend fails.
      });

    // Load initial grounded network summary on mount
    setLoading(true);
    explainWithAi({ focus: 'network' })
      .then((res) => {
        setTurns([
          {
            id: Date.now(),
            prompt: 'Executive Network Decision Brief',
            response: res,
          },
        ]);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : 'Unable to reach AI decision endpoint.');
      })
      .finally(() => setLoading(false));

    return () => controller.abort();
  }, []);

  const runExplain = async (focus: AiFocus, label: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await explainWithAi({
        focus,
        facility_id: facilityId ? Number(facilityId) : undefined,
        medicine_id: medicineId ? Number(medicineId) : undefined,
      });
      setTurns((prev) => [{ id: Date.now(), prompt: label, response: res }, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate explanation.');
    } finally {
      setLoading(false);
    }
  };

  const runAsk = async (queryText: string) => {
    const trimmed = queryText.trim();
    if (trimmed.length < 3) {
      setError('Please enter a question of at least 3 characters.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await askAiAssistant({
        question: trimmed,
        facility_id: facilityId ? Number(facilityId) : undefined,
        medicine_id: medicineId ? Number(medicineId) : undefined,
      });
      setTurns((prev) => [{ id: Date.now(), prompt: trimmed, response: res }, ...prev]);
      setQuestion('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'AI query failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleFormSubmit = (event: FormEvent) => {
    event.preventDefault();
    void runAsk(question);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void runAsk(question);
    }
  };

  return (
    <div className="space-y-6">
      <SimulationBanner notice="AI Decision Intelligence explains live deterministic calculations only. When Google Gemini is unavailable or unconfigured, SROTIVA serves a grounded deterministic fallback automatically." />

      {/* Scope & Focus Controls */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="grid flex-1 gap-3 sm:grid-cols-2">
            <div className="flex flex-col gap-1">
              <label htmlFor={facId} className="text-xs font-semibold text-slate-700">
                Optional Facility Scope
              </label>
              <select
                id={facId}
                value={facilityId}
                onChange={(e) => setFacilityId(e.target.value)}
                className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">Entire network</option>
                {facilities.map((f) => (
                  <option key={f.id} value={String(f.id)}>
                    {f.code} — {f.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor={medId} className="text-xs font-semibold text-slate-700">
                Optional Medicine Scope
              </label>
              <select
                id={medId}
                value={medicineId}
                onChange={(e) => setMedicineId(e.target.value)}
                className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">All medicines</option>
                {medicines.map((m) => (
                  <option key={m.id} value={String(m.id)}>
                    {m.sku} — {m.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {FOCUS_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                disabled={loading}
                onClick={() => void runExplain(opt.value, `Explain: ${opt.label}`)}
                className="inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-[#0f2744] hover:border-teal-600 hover:bg-teal-50 disabled:opacity-50"
              >
                <Sparkles className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {/* Question Form */}
        <form onSubmit={handleFormSubmit} className="mt-5 space-y-3 border-t border-slate-100 pt-4">
          <label htmlFor={questionId} className="block text-xs font-semibold text-slate-700">
            Ask a supply-chain decision question
          </label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <textarea
              id={questionId}
              rows={2}
              value={question}
              onChange={(e) => {
                setQuestion(e.target.value);
                setError(null);
              }}
              onKeyDown={handleKeyDown}
              placeholder="Ask about stockouts, expiry risks, redistribution feasibility, or procurement priorities..."
              className="flex-1 rounded-lg border border-slate-300 p-3 text-sm"
            />
            <button
              type="submit"
              disabled={loading}
              className="inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-lg bg-[#0f2744] px-5 py-2 text-sm font-semibold text-white hover:bg-[#091a30] disabled:opacity-50"
            >
              <Send className="h-4 w-4" aria-hidden="true" />
              <span>{loading ? 'Analyzing...' : 'Ask SROTIVA'}</span>
            </button>
          </div>

          <div className="flex flex-wrap gap-2 pt-1">
            {SUGGESTED_QUESTIONS.map((qText) => (
              <button
                key={qText}
                type="button"
                disabled={loading}
                onClick={() => void runAsk(qText)}
                className="rounded-full border border-teal-200 bg-teal-50/70 px-3 py-1 text-xs font-medium text-teal-900 hover:bg-teal-100 disabled:opacity-50"
              >
                {qText}
              </button>
            ))}
          </div>
        </form>
      </section>

      {error && <ErrorAlert message={error} onDismiss={() => setError(null)} />}
      {loading && <LoadingState message="Synthesizing grounded supply-chain explanation..." />}

      {/* Responses Feed */}
      <section aria-label="AI Decision Briefs" className="space-y-4">
        {turns.map((turn) => {
          const res = turn.response;
          const isGemini = res.provider === 'gemini';
          return (
            <article
              key={turn.id}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <h2 className="text-sm font-bold text-[#0f2744]">{turn.prompt}</h2>
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                      isGemini
                        ? 'border-teal-300 bg-teal-50 text-teal-900'
                        : 'border-slate-300 bg-slate-100 text-slate-800'
                    }`}
                  >
                    {isGemini ? (
                      <Bot className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
                    ) : (
                      <Cpu className="h-3.5 w-3.5 text-slate-600" aria-hidden="true" />
                    )}
                    <span>
                      {isGemini
                        ? `Google Gemini (${res.model_name})`
                        : `Deterministic Fallback (${res.gemini_status})`}
                    </span>
                  </span>
                </div>
              </div>

              <p className="mt-3 text-sm leading-relaxed text-slate-800">{res.summary}</p>

              <div className="mt-4 grid gap-4 md:grid-cols-2">
                <div className="rounded-lg bg-slate-50 p-4">
                  <h3 className="text-xs font-semibold tracking-wide text-[#0f2744] uppercase">
                    Key Grounded Findings
                  </h3>
                  <ul className="mt-2 list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-slate-700">
                    {res.key_findings.map((finding, idx) => (
                      <li key={idx}>{finding}</li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-lg bg-teal-50/50 p-4">
                  <h3 className="text-xs font-semibold tracking-wide text-teal-900 uppercase">
                    Recommended Manager Actions
                  </h3>
                  <ul className="mt-2 list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-slate-800">
                    {res.recommended_actions.map((act, idx) => (
                      <li key={idx}>{act}</li>
                    ))}
                  </ul>
                </div>
              </div>

              <details className="mt-4 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs">
                <summary className="cursor-pointer font-semibold text-slate-700">
                  Inspect Verified Grounded Metrics JSON
                </summary>
                <pre className="mt-2 max-h-64 overflow-auto text-[11px] text-slate-700">
                  {JSON.stringify(res.grounded_metrics, null, 2)}
                </pre>
              </details>
            </article>
          );
        })}
      </section>
    </div>
  );
}
