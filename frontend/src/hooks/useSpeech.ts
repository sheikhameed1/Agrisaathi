import { useCallback, useRef, useState } from "react";
import { api } from "../api/endpoints";
import type { Language } from "../types/api";

interface SpeechRecognitionInstance {
  lang: string;
  continuous: boolean;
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
  const [transcribing, setTranscribing] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [heardText, setHeardText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const recRef = useRef<SpeechRecognitionInstance | null>(null);
  const mediaRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const manualActiveRef = useRef(false);
  const speechTranscriptRef = useRef("");
  const onStopResolveRef = useRef<((text: string) => void) | null>(null);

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

  const startRecorder = useCallback(async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        chunksRef.current = [];
        let transcript = "";
        if (blob.size > 0) {
          setTranscribing(true);
          try {
            const res = await api.transcribeAudio(blob, language);
            transcript = (res.transcript || "").trim();
            if (transcript) {
              setHeardText(transcript);
            }
          } catch {
            setError(
              language === "hi"
                ? "आवाज़ समझ नहीं आई। कृपया लिखकर पूछें।"
                : "Could not transcribe audio. Please type your question."
            );
          } finally {
            setTranscribing(false);
          }
        }
        setListening(false);
        const resolve = onStopResolveRef.current;
        onStopResolveRef.current = null;
        if (resolve) resolve(transcript);
      };
      mediaRef.current = recorder;
      manualActiveRef.current = true;
      recorder.start(250);
      setListening(true);
    } catch {
      manualActiveRef.current = false;
      setError(
        language === "hi"
          ? "माइक्रोफ़ोन की अनुमति दें या कीबोर्ड से लिखें।"
          : "Please allow microphone access or use the keyboard."
      );
      setListening(false);
    }
  }, [language]);

  const stopAndTranscribe = useCallback((): Promise<string> => {
    manualActiveRef.current = false;
    if (mediaRef.current && mediaRef.current.state !== "inactive") {
      return new Promise<string>((resolve) => {
        onStopResolveRef.current = resolve;
        mediaRef.current?.stop();
      });
    }
    if (recRef.current) {
      recRef.current.stop();
      setListening(false);
      const text = speechTranscriptRef.current.trim();
      speechTranscriptRef.current = "";
      return Promise.resolve(text);
    }
    setListening(false);
    return Promise.resolve("");
  }, []);

  const toggleListening = useCallback(
    (onTranscript: (text: string) => void) => {
      setError(null);
      if (listening) {
        void stopAndTranscribe().then((text) => {
          if (text) onTranscript(text);
        });
        return;
      }

      if (typeof navigator !== "undefined" && typeof navigator.mediaDevices?.getUserMedia === "function" && typeof MediaRecorder !== "undefined") {
        void startRecorder();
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
        rec.continuous = true;
        rec.interimResults = false;
        rec.maxAlternatives = 1;
        speechTranscriptRef.current = "";
        manualActiveRef.current = true;
        rec.onresult = (ev) => {
          let latest = "";
          for (let i = 0; i < ev.results.length; i++) {
            const part = ev.results[i]?.[0]?.transcript?.trim();
            if (part) latest = latest ? `${latest} ${part}` : part;
          }
          if (latest) {
            speechTranscriptRef.current = latest;
            setHeardText(latest);
          }
        };
        rec.onerror = (ev) => {
          const code = ev?.error;
          if (code === "no-speech" && manualActiveRef.current) return;
          manualActiveRef.current = false;
          setListening(false);
        };
        rec.onend = () => {
          if (manualActiveRef.current) {
            try {
              rec.start();
              return;
            } catch {
              manualActiveRef.current = false;
            }
          }
          setListening(false);
        };
        recRef.current = rec;
        try {
          rec.start();
          setListening(true);
          return;
        } catch {
          manualActiveRef.current = false;
          setListening(false);
        }
      }
    },
    [language, listening, startRecorder, stopAndTranscribe]
  );

  return {
    listening,
    transcribing,
    speaking,
    heardText,
    error,
    speak,
    stopSpeaking,
    toggleListening,
    stopAndTranscribe,
  };
}
