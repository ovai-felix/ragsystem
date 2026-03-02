"use client";

import { useRef, useState, useCallback, useEffect } from "react";

interface UseAudioPlayerReturn {
  playChunk: (base64Mp3: string) => void;
  stop: () => void;
  isPlaying: boolean;
}

export function useAudioPlayer(): UseAudioPlayerReturn {
  const audioContextRef = useRef<AudioContext | null>(null);
  const queueRef = useRef<AudioBuffer[]>([]);
  const currentSourceRef = useRef<AudioBufferSourceNode | null>(null);
  const nextStartTimeRef = useRef(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const playingRef = useRef(false);

  const getAudioContext = useCallback(() => {
    if (!audioContextRef.current || audioContextRef.current.state === "closed") {
      audioContextRef.current = new AudioContext();
    }
    if (audioContextRef.current.state === "suspended") {
      audioContextRef.current.resume();
    }
    return audioContextRef.current;
  }, []);

  const scheduleNext = useCallback(() => {
    const ctx = audioContextRef.current;
    if (!ctx || queueRef.current.length === 0) {
      if (queueRef.current.length === 0 && playingRef.current) {
        playingRef.current = false;
        setIsPlaying(false);
      }
      return;
    }

    const buffer = queueRef.current.shift()!;
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(ctx.destination);

    const startTime = Math.max(ctx.currentTime, nextStartTimeRef.current);
    source.start(startTime);
    nextStartTimeRef.current = startTime + buffer.duration;
    currentSourceRef.current = source;

    if (!playingRef.current) {
      playingRef.current = true;
      setIsPlaying(true);
    }

    source.onended = () => {
      if (currentSourceRef.current === source) {
        currentSourceRef.current = null;
      }
      scheduleNext();
    };
  }, []);

  const playChunk = useCallback(
    (base64Mp3: string) => {
      const ctx = getAudioContext();
      const binary = atob(base64Mp3);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) {
        bytes[i] = binary.charCodeAt(i);
      }

      ctx.decodeAudioData(bytes.buffer.slice(0)).then((buffer) => {
        queueRef.current.push(buffer);
        // If nothing is currently playing, start scheduling
        if (!currentSourceRef.current) {
          scheduleNext();
        }
      }).catch(() => {
        // Skip un-decodable chunks
      });
    },
    [getAudioContext, scheduleNext],
  );

  const stop = useCallback(() => {
    queueRef.current = [];
    if (currentSourceRef.current) {
      try {
        currentSourceRef.current.stop();
      } catch {
        // already stopped
      }
      currentSourceRef.current = null;
    }
    nextStartTimeRef.current = 0;
    playingRef.current = false;
    setIsPlaying(false);
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      queueRef.current = [];
      if (currentSourceRef.current) {
        try {
          currentSourceRef.current.stop();
        } catch {
          // noop
        }
      }
      if (audioContextRef.current && audioContextRef.current.state !== "closed") {
        audioContextRef.current.close();
      }
    };
  }, []);

  return { playChunk, stop, isPlaying };
}
