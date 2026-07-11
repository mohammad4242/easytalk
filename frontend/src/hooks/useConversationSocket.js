import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Implements the WebSocket wire protocol documented in AGENTS.md:
 * Client -> Server: start / binary PCM / end_utterance / user_text / replay / stop
 * Server -> Client: opening / transcript / assistant_text / replay_audio / error
 *   (anything with audio is a JSON header frame immediately followed by a
 *   binary WAV frame)
 */
export function useConversationSocket(token) {
  const wsRef = useRef(null);
  const pendingAudioHeaderRef = useRef(null);

  const [connected, setConnected] = useState(false);
  const [messages, setMessages] = useState([]);
  const [error, setError] = useState(null);
  const [waitingForReply, setWaitingForReply] = useState(false);

  const connect = useCallback(() => {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${protocol}//${window.location.host}/ws/conversation?token=${token}`);

    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);

    ws.onmessage = (event) => {
      if (typeof event.data === "string") {
        const data = JSON.parse(event.data);

        if (data.type === "error") {
          setError(data.message);
          setWaitingForReply(false);
          return;
        }

        if (data.type === "transcript") {
          setMessages((prev) => [...prev, { role: "user", text: data.text }]);
          return;
        }

        if (["opening", "assistant_text", "replay_audio"].includes(data.type)) {
          pendingAudioHeaderRef.current = data;
          return;
        }
      } else {
        // Binary frame: the WAV audio for the most recent header message.
        const header = pendingAudioHeaderRef.current;
        pendingAudioHeaderRef.current = null;
        setWaitingForReply(false);
        setError(null); // clear any stale error now that a reply succeeded

        const blob = new Blob([event.data], { type: "audio/wav" });
        const audioUrl = URL.createObjectURL(blob);

        if (header?.type === "replay_audio") {
          // Just play it, don't add a new message bubble.
          const audio = new Audio(audioUrl);
          audio.play();
          return;
        }

        setMessages((prev) => [
          ...prev,
          {
            role: "assistant",
            text: header?.text ?? "",
            messageId: header?.message_id,
            audioUrl,
          },
        ]);

        const audio = new Audio(audioUrl);
        audio.play();
      }
    };

    wsRef.current = ws;
  }, [token]);

  useEffect(() => {
    connect();
    return () => wsRef.current?.close();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const send = useCallback((payload) => {
    wsRef.current?.send(JSON.stringify(payload));
  }, []);

  const start = useCallback(
    (level, scenario) => {
      setWaitingForReply(true);
      send({ type: "start", level, scenario });
    },
    [send],
  );

  const sendAudioChunk = useCallback((arrayBuffer) => {
    wsRef.current?.send(arrayBuffer);
  }, []);

  const endUtterance = useCallback(() => {
    setError(null);
    setWaitingForReply(true);
    send({ type: "end_utterance" });
  }, [send]);

  const sendUserText = useCallback(
    (text) => {
      setError(null);
      setMessages((prev) => [...prev, { role: "user", text }]);
      setWaitingForReply(true);
      send({ type: "user_text", text });
    },
    [send],
  );

  const replay = useCallback(
    (messageId) => {
      send({ type: "replay", message_id: messageId });
    },
    [send],
  );

  const stop = useCallback(() => {
    send({ type: "stop" });
  }, [send]);

  return {
    connected,
    messages,
    error,
    clearError: () => setError(null),
    waitingForReply,
    start,
    sendAudioChunk,
    endUtterance,
    sendUserText,
    replay,
    stop,
  };
}
