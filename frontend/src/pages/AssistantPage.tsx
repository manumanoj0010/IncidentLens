import { useState, type FormEvent, useRef, useEffect } from "react";
import { Bot, Send, FileText, Clock, Shield, Lightbulb } from "lucide-react";
import { useIncidents } from "@/hooks/useIncidents";
import { useAskQuestion, useQueryHistory } from "@/hooks/useAssistant";
import type { InvestigationAnswer } from "@/types";

const SUGGESTED_QUESTIONS = [
  "Why did this incident occur?",
  "What changed before the incident?",
  "Which deployment caused this?",
  "Have we seen this before?",
  "What should we check next?",
];

export function AssistantPage() {
  const [selectedIncident, setSelectedIncident] = useState("");
  const [question, setQuestion] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const { data: incidentsData } = useIncidents({ page: 1, page_size: 50 });
  const askMutation = useAskQuestion(selectedIncident);
  const { data: historyData } = useQueryHistory(selectedIncident || undefined);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [historyData, askMutation.data]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!question.trim() || !selectedIncident) return;
    const q = question;
    setQuestion("");
    await askMutation.mutateAsync(q);
  }

  function handleSuggestion(q: string) {
    if (!selectedIncident) return;
    setQuestion("");
    askMutation.mutate(q);
  }

  // Show history in chronological order (oldest first)
  const messages = [...(historyData?.items ?? [])].reverse();

  return (
    <div className="flex flex-col h-[calc(100vh-8rem)]">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-2xl font-bold text-white">AI Assistant</h1>
          <p className="text-slate-400 mt-1">
            Ask investigation questions about active incidents
          </p>
        </div>
        <div className="w-72">
          <select
            className="input-field text-sm"
            value={selectedIncident}
            onChange={(e) => setSelectedIncident(e.target.value)}
          >
            <option value="">Select an incident...</option>
            {incidentsData?.items.map((inc) => (
              <option key={inc.id} value={inc.id}>
                [{inc.severity}] {inc.title}
              </option>
            ))}
          </select>
        </div>
      </div>

      {!selectedIncident ? (
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <Bot className="h-16 w-16 text-slate-600 mx-auto mb-4" />
            <p className="text-slate-400 text-lg">Select an incident to begin investigation</p>
          </div>
        </div>
      ) : (
        <>
          {/* Messages */}
          <div className="flex-1 overflow-y-auto space-y-4 mb-4 pr-2">
            {messages.length === 0 && !askMutation.isPending && (
              <div className="text-center py-8">
                <Bot className="h-12 w-12 text-brand-500/50 mx-auto mb-4" />
                <p className="text-slate-400 mb-6">Ask a question about this incident</p>
                <div className="flex flex-wrap justify-center gap-2">
                  {SUGGESTED_QUESTIONS.map((sq) => (
                    <button
                      key={sq}
                      onClick={() => handleSuggestion(sq)}
                      className="text-sm bg-dark-1 border border-dark-2 text-slate-300 px-3 py-1.5 rounded-lg hover:border-brand-500/30 transition-colors"
                    >
                      {sq}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((msg) => (
              <AnswerCard key={msg.id} answer={msg} />
            ))}

            {askMutation.isPending && (
              <div className="bg-dark-1 border border-dark-2 rounded-xl p-4">
                <div className="flex items-center gap-3">
                  <div className="h-5 w-5 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
                  <span className="text-slate-400 text-sm">
                    Retrieving evidence and analyzing...
                  </span>
                </div>
              </div>
            )}

            {askMutation.isError && (
              <div className="bg-red-500/10 border border-red-500/20 text-red-400 text-sm rounded-lg px-4 py-3">
                Failed to get response. Please try again.
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Input */}
          <form onSubmit={handleSubmit} className="flex gap-3">
            <input
              type="text"
              className="input-field flex-1"
              placeholder="Ask about this incident... (e.g., Why did payroll fail?)"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              disabled={askMutation.isPending}
            />
            <button
              type="submit"
              disabled={!question.trim() || askMutation.isPending}
              className="btn-primary px-5"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </>
      )}
    </div>
  );
}

function AnswerCard({ answer }: { answer: InvestigationAnswer }) {
  return (
    <div className="space-y-3">
      {/* Question */}
      <div className="flex justify-end">
        <div className="bg-brand-600/20 border border-brand-500/20 rounded-xl px-4 py-2.5 max-w-[80%]">
          <p className="text-sm text-slate-200">{answer.question}</p>
        </div>
      </div>

      {/* Answer */}
      <div className="bg-dark-1 border border-dark-2 rounded-xl p-4">
        <div className="prose prose-invert prose-sm max-w-none">
          <div className="text-sm text-slate-300 whitespace-pre-wrap leading-relaxed">
            {answer.answer}
          </div>
        </div>

        {/* Meta footer */}
        <div className="flex flex-wrap items-center gap-4 mt-4 pt-3 border-t border-dark-2 text-xs text-slate-500">
          {answer.confidence && (
            <span className="flex items-center gap-1">
              <Shield className="h-3.5 w-3.5" />
              {answer.confidence}
            </span>
          )}
          <span className="flex items-center gap-1">
            <Clock className="h-3.5 w-3.5" />
            {answer.context_events_used} events
          </span>
          <span className="flex items-center gap-1">
            <FileText className="h-3.5 w-3.5" />
            {answer.context_chunks_used} docs
          </span>
          {answer.citations.length > 0 && (
            <span className="flex items-center gap-1">
              <Lightbulb className="h-3.5 w-3.5" />
              {answer.citations.length} citations
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
