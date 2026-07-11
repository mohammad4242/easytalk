import { useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";

export function SettingsPage() {
  const { token } = useAuth();
  const [provider, setProvider] = useState("groq");
  const [apiKey, setApiKey] = useState("");
  const [status, setStatus] = useState(null);
  const [message, setMessage] = useState(null);
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.getApiKeyStatus(token).then(setStatus).catch((e) => setError(e.message));
  }, [token]);

  async function handleSave(e) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setSaving(true);
    try {
      const result = await api.setApiKey(token, provider, apiKey);
      setStatus(result);
      setApiKey("");
      setMessage("API key saved.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    setError(null);
    setMessage(null);
    try {
      const result = await api.deleteApiKey(token);
      setStatus(result);
      setMessage("API key removed.");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="mx-auto w-full max-w-lg px-4 py-10">
      <h1 className="mb-2 text-2xl font-semibold text-slate-900">Settings</h1>
      <p className="mb-6 text-sm text-slate-500">
        EasyEnglish uses your own LLM API key (Groq or Gemini) to power conversations. Your key is
        encrypted before storage and used only for your own requests.
      </p>

      {status && (
        <div className="mb-6 rounded-md border border-slate-200 bg-slate-50 px-4 py-3 text-sm">
          {status.has_key ? (
            <span className="text-emerald-700">
              Key set for <strong>{status.provider}</strong>.
            </span>
          ) : (
            <span className="text-slate-500">No API key set yet.</span>
          )}
        </div>
      )}

      <form onSubmit={handleSave} className="flex flex-col gap-4">
        <div>
          <label className="mb-1 block text-sm font-medium text-slate-700">Provider</label>
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          >
            <option value="groq">Groq (recommended - fastest)</option>
            <option value="gemini">Gemini</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block text-sm font-medium text-slate-700">
            Please enter your API key
          </label>
          <input
            type="password"
            required
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder={provider === "groq" ? "gsk_..." : "AIza..."}
            className="w-full rounded-md border border-slate-300 px-3 py-2 font-mono text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          />
        </div>

        {message && <p className="text-sm text-emerald-600">{message}</p>}
        {error && <p className="text-sm text-red-600">{error}</p>}

        <div className="flex gap-2">
          <button
            type="submit"
            disabled={saving}
            className="rounded-md bg-brand-600 px-4 py-2 font-medium text-white hover:bg-brand-700 disabled:opacity-50"
          >
            {saving ? "Saving..." : "Save key"}
          </button>
          {status?.has_key && (
            <button
              type="button"
              onClick={handleDelete}
              className="rounded-md border border-red-200 px-4 py-2 font-medium text-red-600 hover:bg-red-50"
            >
              Remove key
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
