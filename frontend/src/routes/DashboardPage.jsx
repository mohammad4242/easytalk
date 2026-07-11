import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { LEVELS, SCENARIO_PRESETS } from "../lib/scenarios";

export function DashboardPage() {
  const { token } = useAuth();
  const navigate = useNavigate();

  const [level, setLevel] = useState("basic");
  const [scenarioId, setScenarioId] = useState(SCENARIO_PRESETS[0].id);
  const [customScenario, setCustomScenario] = useState("");
  const [hasKey, setHasKey] = useState(null);

  useEffect(() => {
    api.getApiKeyStatus(token).then((s) => setHasKey(s.has_key));
  }, [token]);

  function handleStart(e) {
    e.preventDefault();
    const scenario =
      scenarioId === "custom" ? customScenario.trim() : SCENARIO_PRESETS.find((s) => s.id === scenarioId).value;

    if (!scenario) return;

    navigate("/conversation", { state: { level, scenario } });
  }

  return (
    <div className="mx-auto w-full max-w-lg px-4 py-10">
      <h1 className="mb-2 text-2xl font-semibold text-slate-900">Start a conversation</h1>
      <p className="mb-6 text-sm text-slate-500">
        Pick your level and a scenario, then start talking with your AI tutor.
      </p>

      {hasKey === false && (
        <div className="mb-6 rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          You need to add an LLM API key before starting a conversation.{" "}
          <Link to="/settings" className="font-medium underline">
            Go to Settings
          </Link>
        </div>
      )}

      <form onSubmit={handleStart} className="flex flex-col gap-5">
        <div>
          <label className="mb-1 block text-sm font-medium text-slate-700">Level</label>
          <select
            value={level}
            onChange={(e) => setLevel(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          >
            {LEVELS.map((l) => (
              <option key={l.value} value={l.value}>
                {l.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-sm font-medium text-slate-700">Scenario</label>
          <select
            value={scenarioId}
            onChange={(e) => setScenarioId(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          >
            {SCENARIO_PRESETS.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
            <option value="custom">Custom scenario...</option>
          </select>
        </div>

        {scenarioId === "custom" && (
          <div>
            <label className="mb-1 block text-sm font-medium text-slate-700">
              Describe your scenario
            </label>
            <textarea
              value={customScenario}
              onChange={(e) => setCustomScenario(e.target.value)}
              rows={3}
              placeholder="e.g. negotiating a salary raise with my manager"
              className="w-full rounded-md border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            />
          </div>
        )}

        <button
          type="submit"
          disabled={hasKey === false}
          className="rounded-md bg-brand-600 px-4 py-2 font-medium text-white hover:bg-brand-700 disabled:opacity-50"
        >
          Start conversation
        </button>
      </form>
    </div>
  );
}
