import { useEffect, useRef, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useConversationSocket } from "../hooks/useConversationSocket";
import { startMicCapture } from "../lib/micCapture";

export function ConversationPage() {
  const { token } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const { level, scenario } = location.state || {};

  const {
    connected,
    messages,
    error,
    clearError,
    waitingForReply,
    start,
    sendAudioChunk,
    endUtterance,
    sendUserText,
    replay,
    stop,
  } = useConversationSocket(token);

  const [started, setStarted] = useState(false);
  const [recording, setRecording] = useState(false);
  const [textInput, setTextInput] = useState("");
  const stopMicRef = useRef(null);
  const transcriptEndRef = useRef(null);

  useEffect(() => {
    if (connected && !started && level && scenario) {
      start(level, scenario);
      setStarted(true);
    }
  }, [connected, started, level, scenario, start]);

  useEffect(() => {
    transcriptEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    return () => {
      stopMicRef.current?.();
    };
  }, []);

  if (!level || !scenario) {
    return <Navigate to="/" replace />;
  }

  async function handleTalkStart() {
    if (recording) return;
    clearError();
    stopMicRef.current = await startMicCapture(sendAudioChunk);
    setRecording(true);
  }

  function handleTalkEnd() {
    if (!recording) return;
    stopMicRef.current?.();
    stopMicRef.current = null;
    setRecording(false);
    endUtterance();
  }

  function handleTextSubmit(e) {
    e.preventDefault();
    if (!textInput.trim()) return;
    sendUserText(textInput.trim());
    setTextInput("");
  }

  function handleStop() {
    stop();
    navigate("/");
  }

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-1 flex-col px-4 py-6">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">{scenario}</h1>
          <p className="text-sm text-slate-500">Level: {level}</p>
        </div>
        <button
          onClick={handleStop}
          className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-600 hover:bg-slate-50"
        >
          Stop
        </button>
      </div>

      {error && (
        <div className="mb-4 rounded-md border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-4 flex-1 space-y-3 overflow-y-auto rounded-lg border border-slate-200 bg-white p-4">
        {messages.length === 0 && (
          <p className="text-sm text-slate-400">Waiting for the conversation to start...</p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <button
              onClick={() => m.messageId && replay(m.messageId)}
              disabled={!m.messageId}
              className={`max-w-[80%] rounded-lg px-4 py-2 text-left text-sm ${
                m.role === "user"
                  ? "bg-brand-600 text-white"
                  : "bg-slate-100 text-slate-800 hover:bg-slate-200"
              } ${m.messageId ? "cursor-pointer" : "cursor-default"}`}
              title={m.messageId ? "Click to replay audio" : undefined}
            >
              {m.text}
            </button>
          </div>
        ))}
        {waitingForReply && <p className="text-sm text-slate-400">Thinking...</p>}
        <div ref={transcriptEndRef} />
      </div>

      <div className="flex flex-col gap-3">
        <button
          onMouseDown={handleTalkStart}
          onMouseUp={handleTalkEnd}
          onTouchStart={handleTalkStart}
          onTouchEnd={handleTalkEnd}
          disabled={!connected || waitingForReply}
          className={`rounded-full py-4 text-center font-medium text-white transition ${
            recording ? "bg-red-600" : "bg-brand-600 hover:bg-brand-700"
          } disabled:opacity-50`}
        >
          {recording ? "Recording... release to send" : "Hold to talk"}
        </button>

        <form onSubmit={handleTextSubmit} className="flex gap-2">
          <input
            type="text"
            value={textInput}
            onChange={(e) => setTextInput(e.target.value)}
            placeholder="Or type instead..."
            className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          />
          <button
            type="submit"
            disabled={waitingForReply}
            className="rounded-md bg-slate-800 px-4 py-2 text-sm font-medium text-white hover:bg-slate-900 disabled:opacity-50"
          >
            Send
          </button>
        </form>
      </div>
    </div>
  );
}
