"use client";

import { LibraryPanel } from "@/components/library/LibraryPanel";
import { BriefingFeed } from "@/components/briefing/BriefingFeed";
import { ChatAssistant } from "@/components/chat/ChatAssistant";
import { BookOpen, Brain, MessageSquare } from "lucide-react";

export default function Dashboard() {
    return (
        <div className="flex h-screen overflow-hidden">
            {/* Left Sidebar - Library */}
            <aside className="w-80 flex-shrink-0 border-r border-border bg-card flex flex-col">
                <div className="h-14 flex items-center px-4 border-b border-border">
                    <BookOpen className="w-5 h-5 mr-2 text-primary" />
                    <h2 className="font-semibold text-foreground">资源库</h2>
                </div>
                <div className="flex-1 overflow-hidden">
                    <LibraryPanel />
                </div>
            </aside>

            {/* Main Content - Daily Briefing */}
            <main className="flex-1 flex flex-col overflow-hidden">
                <header className="h-14 flex items-center justify-between px-6 border-b border-border bg-card">
                    <div className="flex items-center">
                        <Brain className="w-6 h-6 mr-2 text-primary" />
                        <h1 className="text-xl font-bold text-foreground">
                            Knowledge OS
                        </h1>
                    </div>
                    <div className="text-sm text-muted-foreground">
                        {new Date().toLocaleDateString("zh-CN", {
                            year: "numeric",
                            month: "long",
                            day: "numeric",
                            weekday: "long",
                        })}
                    </div>
                </header>
                <div className="flex-1 overflow-auto">
                    <BriefingFeed />
                </div>
            </main>

            {/* Right Sidebar - Chat */}
            <aside className="w-96 flex-shrink-0 border-l border-border bg-card flex flex-col">
                <div className="h-14 flex items-center px-4 border-b border-border">
                    <MessageSquare className="w-5 h-5 mr-2 text-primary" />
                    <h2 className="font-semibold text-foreground">知识问答</h2>
                </div>
                <div className="flex-1 overflow-hidden">
                    <ChatAssistant />
                </div>
            </aside>
        </div>
    );
}
