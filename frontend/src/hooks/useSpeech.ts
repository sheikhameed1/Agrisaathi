import { useCallback, useRef, useState } from "react";
import { api } from "../api/endpoints";
import type { Language } from "../types/api";

interface SpeechRecognitionInstance {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  start: () => void;
  stop: () => void;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((ev?: { error?: string }) => void) | null;
  onend: (() => void) | null;
}

type SpeechCtor = new () => SpeechRecognitionInstance;

function cleanForSpeech(text: string): string {
  return text
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/[*_`~]/g, "")
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/^\s*[-•]\s+/gm, "")
    .replace(/\s{2,}/g, " ")
    .trim();
}

export function useSpeech(language: Language, rate = 1.0) {
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [heardText, setHeardText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const recRef = useRef<SpeechRecognitionInstance | null>(null);
  const mediaRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const speak = useCallback(
    (text: string) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
      const cleaned = cleanForSpeech(text);
      if (!cleaned) return;
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(cleaned);
      const speechLanguage = language === "hi" ? "hi-IN" : "en-IN";
      utter.lang = speechLanguage;
      const voice = window.speechSynthesis
        .getVoices()
        .find((candidate) => candidate.lang.toLowerCase() === speechLanguage.toLowerCase());
      if (voice) utter.voice = voice;
      utter.rate = rate;
      utter.onstart = () => setSpeaking(true);
      utter.onend = () => setSpeaking(false);
      utter.onerror = () => setSpeaking(false);
      window.speechSynthesis.speak(utter);
    },
    [language, rate]
  );

  const stopSpeaking = useCallback(() => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
  }, []);

  const startGeminiFallback = useCallback(
    async (onTranscript: (text: string) => void) => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const recorder = new MediaRecorder(stream);
        chunksRef.current = [];
        recorder.ondataavailable = (e) => {
          if (e.data.size > 0) chunksRef.current.push(e.data);
        };
        recorder.onstop = async () => {
          stream.getTracks().forEach((tr) => tr.stop());
          const blob = new Blob(chunksRef.current, { type: "audio/webm" });
          try {
            const res = await api.transcribeAudio(blob, language);
            if (res.transcript) {
              setHeardText(res.transcript);
              onTranscript(res.transcript);
            }
          } catch {
            setError(
              language === "hi"
                ? "आवाज़ समझ नहीं आई। कृपया लिखकर पूछें।"
                : "Could not transcribe audio. Please type your question."
            );
          } finally {
            setListening(false);
          }
        };
        mediaRef.current = recorder;
        recorder.start();
        setListening(true);
      } catch {
        setError(
          language === "hi"
            ? "माइक्रोफ़ोन की अनुमति दें या कीबोर्ड से लिखें।"
            : "Please allow microphone access or use the keyboard."
        );
        setListening(false);
      }
    },
    [language]
  );

  const toggleListening = useCallback(
    (onTranscript: (text: string) => void) => {
      setError(null);
      if (listening) {
        recRef.current?.stop();
        if (mediaRef.current && mediaRef.current.state !== "inactive") {
          mediaRef.current.stop();
        }
        setListening(false);
        return;
      }

      const w = window as unknown as {
        SpeechRecognition?: SpeechCtor;
        webkitSpeechRecognition?: SpeechCtor;
      };
      const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;

      if (Ctor) {
        const rec = new Ctor();
        rec.lang = language === "hi" ? "hi-IN" : "en-IN";
        rec.interimResults = false;
        rec.maxAlternatives = 1;
        rec.onresult = (ev) => {
          const text = ev.results?.[0]?.[0]?.transcript?.trim() || "";
          if (text) {
            setHeardText(text);
            onTranscript(text);
          }
        };
        rec.onerror = (ev) => {
          setListening(false);
          const code = ev?.error;
          if (code === "aborted" || code === "no-speech") {
            return;
          }
          void startGeminiFallback(onTranscript);
        };
        rec.onend = () => setListening(false);
        recRef.current = rec;
        try {
          rec.start();
          setListening(true);
          return;
        } catch {
          void startGeminiFallback(onTranscript);
          return;
        }
      }

      void startGeminiFallback(onTranscript);
    },
    [language, listening, startGeminiFallback]
  );

  return { listening, speaking, heardText, error, speak, stopSpeaking, toggleListening };
}
