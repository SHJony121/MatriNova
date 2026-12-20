import { useEffect, useRef, useState } from "react";

export function useBanglaTTS() {
  const [speaking, setSpeaking] = useState(false),
    [loading, setLoading] = useState(false),
    [fallback, setFallback] = useState(""),
    [, setVoiceTick] = useState(0);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const blobUrlRef = useRef<string | null>(null);

  const stopAudio = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (blobUrlRef.current) {
      URL.revokeObjectURL(blobUrlRef.current);
      blobUrlRef.current = null;
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
    setLoading(false);
  };

  useEffect(() => {
    const synth = "speechSynthesis" in window ? window.speechSynthesis : null;
    const onVoicesChanged = () => setVoiceTick((t) => t + 1);
    synth?.addEventListener?.("voiceschanged", onVoicesChanged);
    return () => {
      synth?.removeEventListener?.("voiceschanged", onVoicesChanged);
      stopAudio();
    };
  }, []);

  const playUrl = (url: string, isBlob: boolean, text: string) => {
    const audio = new Audio(url);
    audioRef.current = audio;
    if (isBlob) blobUrlRef.current = url;
    audio.onended = () => stopAudio();
    audio.onerror = () => {
      stopAudio();
      setFallback(text);
    };
    setLoading(false);
    setSpeaking(true);
    audio.play().catch(() => {
      stopAudio();
      setFallback(text);
    });
  };

  /** `serverText` is what may leave the device if it has no Bangla voice of its own: no names. */
  const speak = (text: string, { audioSrc, serverText }: { audioSrc?: string; serverText: string }) => {
    setFallback("");
    if (speaking || loading) {
      stopAudio();
      return;
    }

    // 1. Pre-generated offline Bangla MP3 (AudioGuide chapters)
    if (audioSrc) {
      playUrl(audioSrc, false, text);
      return;
    }

    // 2. Native browser Bangla Web Speech voice (100% offline on Android/phones with bn voice)
    if ("speechSynthesis" in window) {
      const voice = window.speechSynthesis
        .getVoices()
        .find((v) => /^bn([-_]|$)/i.test(v.lang));
      if (voice) {
        try {
          window.speechSynthesis.cancel();
          const utterance = new SpeechSynthesisUtterance(text);
          utterance.voice = voice;
          utterance.lang = voice.lang;
          utterance.rate = 0.86;
          utterance.onend = () => setSpeaking(false);
          utterance.onerror = () => {
            setSpeaking(false);
            setFallback(text);
          };
          setSpeaking(true);
          window.speechSynthesis.speak(utterance);
          return;
        } catch {
          setSpeaking(false);
        }
      }
    }

    // 3. Server fallback for browsers without a Bangla voice. The server passes the text to Google.
    setLoading(true);
    fetch("/api/tts/speak", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: serverText }),
    })
      .then((res) => {
        if (!res.ok) throw new Error("tts unavailable");
        return res.blob();
      })
      .then((blob) => {
        const url = URL.createObjectURL(blob);
        playUrl(url, true, text);
      })
      .catch(() => {
        stopAudio();
        setFallback(text);
      });
  };

  return { speak, speaking, loading, fallback };
}
