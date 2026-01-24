"use client";

import { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import {
  Send,
  Trash2,
  Bot,
  User,
  Loader2,
  BookOpen,
  ExternalLink,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { chatApi, ChatMessage } from "@/lib/api";
import { useAppStore } from "@/stores";

export function ChatAssistant() {
  const { chatMessages, addChatMessage, chatLoading, setChatLoading, clearChatHistory } = useAppStore();
  const [input, setInput] = useState("");
  const [sources, setSources] = useState<any[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [chatMessages]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || chatLoading) return;

    const userMessage: ChatMessage = { role: "user", content: input.trim() };
    addChatMessage(userMessage);
    setInput("");
    setChatLoading(true);
    setSources([]);

    try {
      const response = await chatApi.send({
        message: userMessage.content,
        history: chatMessages,
      });

      const assistantMessage: ChatMessage = {
        role: "assistant",
        content: response.message,
      };
      addChatMessage(assistantMessage);
      setSources(response.sources || []);
    } catch (error) {
      console.error("Chat error:", error);
      addChatMessage({
        role: "assistant",
        content: "抱歉，发生了错误。请稍后再试。",
      });
    } finally {
      setChatLoading(false);
    }
  };

  const handleClear = () => {
    if (chatMessages.length > 0 && confirm("确定要清空对话历史吗？")) {
      clearChatHistory();
      setSources([]);
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-auto p-4 space-y-4">
        {chatMessages.length === 0 ? (
          <div className="text-center py-8">
            <Bot className="w-12 h-12 mx-auto mb-4 text-muted-foreground/50" />
            <h3 className="font-medium mb-2">知识问答助手</h3>
            <p className="text-sm text-muted-foreground">
              基于您的知识库，回答任何问题
            </p>
            <div className="mt-6 space-y-2">
              <p className="text-xs text-muted-foreground">试试问我：</p>
              {["这篇论文的主要贡献是什么？", "解释一下注意力机制", "总结一下今天学到的内容"].map(
                (suggestion) => (
                  <button
                    key={suggestion}
                    onClick={() => setInput(suggestion)}
                    className="block w-full text-left px-3 py-2 text-sm bg-muted rounded-lg hover:bg-muted/80 transition-colors"
                  >
                    {suggestion}
                  </button>
                )
              )}
            </div>
          </div>
        ) : (
          <>
            {chatMessages.map((message, index) => (
              <div
                key={index}
                className={cn(
                  "flex gap-3",
                  message.role === "user" ? "flex-row-reverse" : ""
                )}
              >
                <div
                  className={cn(
                    "flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center",
                    message.role === "user" ? "bg-primary" : "bg-muted"
                  )}
                >
                  {message.role === "user" ? (
                    <User className="w-4 h-4 text-primary-foreground" />
                  ) : (
                    <Bot className="w-4 h-4 text-muted-foreground" />
                  )}
                </div>
                <div
                  className={cn(
                    "max-w-[80%] rounded-lg px-4 py-3",
                    message.role === "user"
                      ? "bg-primary text-primary-foreground"
                      : "bg-muted"
                  )}
                >
                  {message.role === "assistant" ? (
                    <div className="prose-content prose-sm">
                      <ReactMarkdown>{message.content}</ReactMarkdown>
                    </div>
                  ) : (
                    <p className="text-sm">{message.content}</p>
                  )}
                </div>
              </div>
            ))}

            {/* Sources */}
            {sources.length > 0 && (
              <div className="p-3 bg-muted/50 rounded-lg">
                <h4 className="text-xs font-medium mb-2 flex items-center gap-1">
                  <BookOpen className="w-3 h-3" />
                  参考来源
                </h4>
                <div className="space-y-1">
                  {sources.map((source, index) => (
                    <div
                      key={index}
                      className="text-xs text-muted-foreground flex items-center gap-2"
                    >
                      <span className="font-medium">{source.concept}</span>
                      {source.source_asset && (
                        <span className="text-primary">
                          来自: {source.source_asset}
                        </span>
                      )}
                      <span className="text-muted-foreground/70">
                        相似度: {Math.round(source.similarity * 100)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Loading indicator */}
            {chatLoading && (
              <div className="flex gap-3">
                <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center">
                  <Bot className="w-4 h-4 text-muted-foreground" />
                </div>
                <div className="bg-muted rounded-lg px-4 py-3">
                  <Loader2 className="w-4 h-4 animate-spin" />
                </div>
              </div>
            )}
          </>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="p-4 border-t border-border">
        <form onSubmit={handleSubmit} className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="输入问题..."
            className="flex-1 px-4 py-2 bg-muted rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary"
            disabled={chatLoading}
          />
          <button
            type="submit"
            disabled={!input.trim() || chatLoading}
            className="p-2 bg-primary text-primary-foreground rounded-lg hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            <Send className="w-5 h-5" />
          </button>
          <button
            type="button"
            onClick={handleClear}
            className="p-2 hover:bg-muted rounded-lg transition-colors"
            title="清空对话"
          >
            <Trash2 className="w-5 h-5 text-muted-foreground" />
          </button>
        </form>
        <p className="text-xs text-muted-foreground mt-2 text-center">
          基于 RAG 技术，从您的知识库中检索相关信息
        </p>
      </div>
    </div>
  );
}
