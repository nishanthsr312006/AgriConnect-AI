import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  Bot,
  CheckCircle,
  Mic,
  MicOff,
  Send,
  Sparkles,
  Volume2,
  Wrench,
  X,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiFetch, speakText, startBrowserSpeechRecognition } from "../lib/api";

interface ChatMessage {
  id: string;
  sender: "user" | "assistant";
  text: string;
  toolCalls?: string[];
  proposedAction?: {
    type: string;
    label: string;
    payload: Record<string, unknown>;
  } | null;
}

const QUICK_CHIPS = [
  "What is Tomato price & 14-day forecast?",
  "Which mandi is best for Onion?",
  "Recommend the best bid for my listing",
  "List 500 kg tomatoes at 30 rupees",
  "Explain my reward points & offers",
];

export const AiAssistantDrawer: React.FC = () => {
  const { t } = useTranslation();
  const {
    user,
    language,
    aiOpen,
    setAiOpen,
    aiInitialPrompt,
    pushToast,
    refreshUser,
  } = useApp();
  const navigate = useNavigate();

  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      sender: "assistant",
      text: "Namaste! Ask me about live mandi prices, 7/14/30-day forecasts, best market net of transport, your best bid, or speak a command like 'list 500 kg tomatoes at 30 rupees'.",
    },
  ]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [activeTools, setActiveTools] = useState<string[]>([]);
  const [listening, setListening] = useState(false);
  const [voiceReply, setVoiceReply] = useState(true);
  const stopVoiceRef = useRef<(() => void) | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (aiInitialPrompt && aiOpen) {
      setInput(aiInitialPrompt);
    }
  }, [aiInitialPrompt, aiOpen]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, activeTools]);

  const sendMessage = async (textToSend?: string) => {
    const query = (textToSend ?? input).trim();
    if (!query || streaming) return;

    const userMsg: ChatMessage = { id: `u-${Date.now()}`, sender: "user", text: query };
    const botId = `a-${Date.now()}`;
    setMessages((prev) => [...prev, userMsg, { id: botId, sender: "assistant", text: "" }]);
    if (!textToSend) setInput("");
    setStreaming(true);
    setActiveTools([]);

    try {
      const apiBase = import.meta.env.VITE_API_URL || "";
      const token = localStorage.getItem("agriconnect_token");
      const resp = await fetch(`${apiBase}/api/agent/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ message: query, language }),
      });

      if (!resp.ok || !resp.body) throw new Error("Agent unavailable");

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finalReply = "";
      let finalTools: string[] = [];
      let proposedAction: ChatMessage["proposedAction"] = null;

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n");
        buffer = events.pop() || "";
        for (const ev of events) {
          const line = ev.trim();
          if (!line.startsWith("data:")) continue;
          const payload = JSON.parse(line.slice(5).trim());
          if (payload.type === "tool_call") {
            setActiveTools((prev) => [...prev, payload.tool]);
          } else if (payload.type === "token") {
            finalReply += payload.content;
            setMessages((prev) =>
              prev.map((m) => (m.id === botId ? { ...m, text: finalReply } : m))
            );
          } else if (payload.type === "done" && payload.result) {
            finalReply = payload.result.reply;
            finalTools = payload.result.tool_calls || [];
            proposedAction = payload.result.proposed_action || null;
          }
        }
      }

      setMessages((prev) =>
        prev.map((m) =>
          m.id === botId
            ? { ...m, text: finalReply, toolCalls: finalTools, proposedAction }
            : m
        )
      );
      if (voiceReply && finalReply) {
        speakText(finalReply, language);
      }
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === botId
            ? { ...m, text: err instanceof Error ? err.message : "Could not reach AI assistant." }
            : m
        )
      );
    } finally {
      setStreaming(false);
      setActiveTools([]);
    }
  };

  const handleVoiceToggle = () => {
    if (listening && stopVoiceRef.current) {
      stopVoiceRef.current();
      setListening(false);
      return;
    }
    setListening(true);
    const stop = startBrowserSpeechRecognition(
      language,
      (transcript) => {
        setListening(false);
        setInput(transcript);
        sendMessage(transcript);
      },
      (err) => {
        setListening(false);
        pushToast({ title: "Voice Input", body: err, tone: "info" });
      },
    );
    if (!stop) setListening(false);
    else stopVoiceRef.current = stop;
  };

  const handleConfirmProposal = async (action: NonNullable<ChatMessage["proposedAction"]>) => {
    if (action.type === "create_listing") {
      if (!user || user.role !== "farmer") {
        pushToast({ title: "Farmer login required", body: "Sign in as a farmer to publish listings.", tone: "warning" });
        navigate("/auth");
        return;
      }
      try {
        const p = action.payload;
        await apiFetch("/api/listings", {
          method: "POST",
          body: JSON.stringify({
            ...p,
            harvest_date: new Date().toISOString().slice(0, 10),
          }),
        });
        await refreshUser();
        pushToast({ title: "Listing Published!", body: `${p.quantity_kg} kg ${p.crop_name} is now live (+25 pts)!`, tone: "success" });
        setAiOpen(false);
        navigate("/farmer");
      } catch (err) {
        pushToast({ title: "Failed", body: err instanceof Error ? err.message : "Error", tone: "error" });
      }
    } else if (action.type === "review_bid") {
      setAiOpen(false);
      navigate("/farmer");
    }
  };

  return (
    <>
      {/* Floating Mic / AI Button on Every Screen */}
      <button
        type="button"
        onClick={() => setAiOpen(true)}
        aria-label="Open Voice & AI Assistant"
        className="fixed bottom-5 end-5 z-40 flex h-14 items-center gap-2 rounded-full bg-emerald-600 px-5 text-white shadow-xl ring-4 ring-emerald-500/20 transition hover:scale-105 hover:bg-emerald-700"
      >
        <Mic className="h-6 w-6" />
        <span className="text-sm font-bold">{t("action.speak")}</span>
      </button>

      {aiOpen && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/40 backdrop-blur-xs">
          <div className="flex h-full w-full max-w-md flex-col bg-white shadow-2xl dark:bg-slate-950">
            <div className="flex items-center justify-between border-b border-slate-200 bg-emerald-700 px-4 py-3 text-white dark:border-slate-800">
              <div className="flex items-center gap-2">
                <Bot className="h-5 w-5" />
                <div>
                  <div className="text-sm font-bold">{t("agent.title")}</div>
                  <div className="text-[11px] text-emerald-100">LangGraph • Grounded DB & XGBoost Tools</div>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setVoiceReply((v) => !v)}
                  title="Toggle spoken replies"
                  className={`rounded-lg p-1.5 ${voiceReply ? "bg-emerald-600 text-white" : "text-emerald-200 hover:bg-emerald-800"}`}
                >
                  <Volume2 className="h-4 w-4" />
                </button>
                <button onClick={() => setAiOpen(false)} className="rounded-lg p-1 hover:bg-emerald-800">
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            {/* Quick Action Chips */}
            <div className="flex gap-1.5 overflow-x-auto border-b border-slate-100 px-3 py-2 dark:border-slate-800">
              {QUICK_CHIPS.map((chip) => (
                <button
                  key={chip}
                  onClick={() => sendMessage(chip)}
                  className="shrink-0 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-medium text-emerald-800 hover:bg-emerald-100 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-300"
                >
                  {chip}
                </button>
              ))}
            </div>

            {/* Messages */}
            <div className="flex-1 space-y-3 overflow-y-auto p-4">
              {messages.map((m) => (
                <div key={m.id} className={`flex flex-col ${m.sender === "user" ? "items-end" : "items-start"}`}>
                  {m.toolCalls && m.toolCalls.length > 0 && (
                    <div className="mb-1 flex flex-wrap gap-1">
                      {m.toolCalls.map((tc) => (
                        <span
                          key={tc}
                          className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-mono-num text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                        >
                          <Wrench className="h-2.5 w-2.5 text-emerald-600" />
                          {tc}
                        </span>
                      ))}
                    </div>
                  )}
                  <div
                    className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                      m.sender === "user"
                        ? "bg-emerald-600 text-white"
                        : "bg-slate-100 text-slate-800 dark:bg-slate-900 dark:text-slate-100"
                    }`}
                  >
                    {m.text || (
                      <span className="inline-flex items-center gap-1.5 text-xs text-slate-400">
                        <Sparkles className="h-3.5 w-3.5 animate-spin" /> Running grounded tools...
                      </span>
                    )}
                  </div>
                  {m.proposedAction && (
                    <button
                      onClick={() => handleConfirmProposal(m.proposedAction!)}
                      className="mt-1.5 inline-flex items-center gap-1.5 rounded-xl bg-amber-500 px-3 py-1.5 text-xs font-bold text-slate-950 shadow hover:bg-amber-400"
                    >
                      <CheckCircle className="h-4 w-4" />
                      {m.proposedAction.label}
                    </button>
                  )}
                </div>
              ))}

              {activeTools.length > 0 && (
                <div className="flex flex-wrap gap-1 text-xs text-emerald-600">
                  {activeTools.map((tc) => (
                    <span key={tc} className="animate-pulse rounded bg-emerald-50 px-2 py-0.5 dark:bg-emerald-950">
                      Calling {tc}...
                    </span>
                  ))}
                </div>
              )}
              <div ref={endRef} />
            </div>

            {/* Composer */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendMessage();
              }}
              className="border-t border-slate-200 p-3 dark:border-slate-800"
            >
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleVoiceToggle}
                  className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl transition ${
                    listening
                      ? "animate-pulse bg-rose-600 text-white"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-200"
                  }`}
                  title="Voice input"
                >
                  {listening ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
                </button>
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder={t("agent.placeholder")}
                  className="h-11 flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900"
                />
                <button
                  type="submit"
                  disabled={streaming || !input.trim()}
                  className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-emerald-600 text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  <Send className="h-4 w-4" />
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
};
