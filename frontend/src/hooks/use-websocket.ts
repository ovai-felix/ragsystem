"use client";

import { useRef, useCallback, useEffect, useState } from "react";
import { WS_URL } from "@/lib/api";
import type { WSClientMessage, WSServerMessage } from "@/lib/types";

interface UseWebSocketOptions {
  token: string;
  onTranscript?: (text: string, isFinal: boolean) => void;
  onAudioChunk?: (data: string) => void;
  onAudioDone?: () => void;
  onTextResponse?: (answer: string, citations: unknown[]) => void;
  onError?: (message: string) => void;
}

interface UseWebSocketReturn {
  connect: () => void;
  disconnect: () => void;
  sendAudioStart: (sessionId: string, voiceId: string) => void;
  sendAudioChunk: (data: string) => void;
  sendAudioEnd: () => void;
  sendInterrupt: () => void;
  isConnected: boolean;
}

const MAX_RETRIES = 3;
const PING_INTERVAL = 30_000;

export function useWebSocket({
  token,
  onTranscript,
  onAudioChunk,
  onAudioDone,
  onTextResponse,
  onError,
}: UseWebSocketOptions): UseWebSocketReturn {
  const wsRef = useRef<WebSocket | null>(null);
  const retriesRef = useRef(0);
  const pingIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const intentionalCloseRef = useRef(false);
  const [isConnected, setIsConnected] = useState(false);

  // Store callbacks in refs to avoid reconnect on callback change
  const callbacksRef = useRef({
    onTranscript,
    onAudioChunk,
    onAudioDone,
    onTextResponse,
    onError,
  });
  callbacksRef.current = {
    onTranscript,
    onAudioChunk,
    onAudioDone,
    onTextResponse,
    onError,
  };

  const cleanup = useCallback(() => {
    if (pingIntervalRef.current) {
      clearInterval(pingIntervalRef.current);
      pingIntervalRef.current = null;
    }
  }, []);

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    intentionalCloseRef.current = false;
    const ws = new WebSocket(`${WS_URL}/voice/ws?token=${encodeURIComponent(token)}`);
    wsRef.current = ws;

    ws.onopen = () => {
      setIsConnected(true);
      retriesRef.current = 0;

      // Start ping keepalive
      pingIntervalRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "ping" }));
        }
      }, PING_INTERVAL);
    };

    ws.onmessage = (event) => {
      try {
        const msg: WSServerMessage = JSON.parse(event.data);
        const cb = callbacksRef.current;
        switch (msg.type) {
          case "transcript":
            cb.onTranscript?.(msg.text, msg.is_final);
            break;
          case "audio_chunk":
            cb.onAudioChunk?.(msg.data);
            break;
          case "audio_done":
            cb.onAudioDone?.();
            break;
          case "text_response":
            cb.onTextResponse?.(msg.answer, msg.citations);
            break;
          case "error":
            cb.onError?.(msg.message);
            break;
          case "pong":
            break;
        }
      } catch {
        // ignore parse errors
      }
    };

    ws.onclose = () => {
      setIsConnected(false);
      cleanup();

      // Auto-reconnect with backoff
      if (!intentionalCloseRef.current && retriesRef.current < MAX_RETRIES) {
        retriesRef.current++;
        const delay = Math.min(1000 * 2 ** retriesRef.current, 10_000);
        setTimeout(() => connect(), delay);
      }
    };

    ws.onerror = () => {
      // onclose will fire after this
    };
  }, [token, cleanup]);

  const disconnect = useCallback(() => {
    intentionalCloseRef.current = true;
    cleanup();
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setIsConnected(false);
  }, [cleanup]);

  const send = useCallback((msg: WSClientMessage) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(msg));
    }
  }, []);

  const sendAudioStart = useCallback(
    (sessionId: string, voiceId: string) => {
      send({ type: "audio_start", session_id: sessionId, voice_id: voiceId });
    },
    [send],
  );

  const sendAudioChunk = useCallback(
    (data: string) => {
      send({ type: "audio_chunk", data });
    },
    [send],
  );

  const sendAudioEnd = useCallback(() => {
    send({ type: "audio_end" });
  }, [send]);

  const sendInterrupt = useCallback(() => {
    send({ type: "interrupt" });
  }, [send]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      intentionalCloseRef.current = true;
      cleanup();
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [cleanup]);

  return {
    connect,
    disconnect,
    sendAudioStart,
    sendAudioChunk,
    sendAudioEnd,
    sendInterrupt,
    isConnected,
  };
}
