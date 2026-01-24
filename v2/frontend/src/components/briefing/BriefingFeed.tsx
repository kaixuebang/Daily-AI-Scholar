"use client";

import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import {
  Sparkles,
  BookOpen,
  Lightbulb,
  RefreshCw,
  Clock,
  Loader2,
  CalendarDays,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { briefingApi, DailyBriefing } from "@/lib/api";
import { useAppStore } from "@/stores";

export function BriefingFeed() {
  const { todayBriefing, setTodayBriefing, briefingLoading, setBriefingLoading } = useAppStore();
  const [featuredAssets, setFeaturedAssets] = useState<any[]>([]);
  const [featuredKnowledge, setFeaturedKnowledge] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchBriefing();
  }, []);

  const fetchBriefing = async () => {
    setBriefingLoading(true);
    setError(null);
    try {
      const response = await briefingApi.getToday();
      if (response) {
        setTodayBriefing(response.briefing);
        setFeaturedAssets(response.featured_assets_details || []);
        setFeaturedKnowledge(response.featured_knowledge_details || []);
      }
    } catch (err) {
      console.error("Failed to fetch briefing:", err);
      setError("无法加载今日简报");
    } finally {
      setBriefingLoading(false);
    }
  };

  const handleGenerate = async () => {
    setBriefingLoading(true);
    try {
      await briefingApi.generate();
      await fetchBriefing();
    } catch (err) {
      console.error("Failed to generate briefing:", err);
      setError("生成简报失败");
    } finally {
      setBriefingLoading(false);
    }
  };

  if (briefingLoading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center">
          <Loader2 className="w-8 h-8 animate-spin text-primary mx-auto mb-4" />
          <p className="text-muted-foreground">加载中...</p>
        </div>
      </div>
    );
  }

  if (!todayBriefing) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center max-w-md">
          <CalendarDays className="w-16 h-16 mx-auto mb-4 text-muted-foreground/50" />
          <h2 className="text-xl font-semibold mb-2">今日简报尚未生成</h2>
          <p className="text-muted-foreground mb-6">
            点击下方按钮生成今日的学习简报，获取个性化的学习推荐。
          </p>
          <button
            onClick={handleGenerate}
            className="inline-flex items-center px-6 py-3 bg-primary text-primary-foreground rounded-lg hover:bg-primary/90 transition-colors"
          >
            <Sparkles className="w-5 h-5 mr-2" />
            生成今日简报
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto py-8 px-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Sparkles className="w-6 h-6 text-primary" />
            {todayBriefing.title}
          </h1>
          <p className="text-muted-foreground mt-1">
            {new Date(todayBriefing.briefing_date).toLocaleDateString("zh-CN", {
              year: "numeric",
              month: "long",
              day: "numeric",
            })}
          </p>
        </div>
        <button
          onClick={fetchBriefing}
          className="p-2 hover:bg-muted rounded-lg transition-colors"
          title="刷新"
        >
          <RefreshCw className="w-5 h-5" />
        </button>
      </div>

      {/* Featured Assets */}
      {featuredAssets.length > 0 && (
        <section className="mb-8">
          <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-primary" />
            今日推荐资源
          </h2>
          <div className="grid gap-4 md:grid-cols-2">
            {featuredAssets.map((asset) => (
              <div
                key={asset.id}
                className="p-4 bg-card border border-border rounded-lg hover:shadow-md transition-shadow"
              >
                <h3 className="font-medium mb-1">{asset.title}</h3>
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <span className="px-2 py-0.5 bg-primary/10 text-primary rounded">
                    {asset.type}
                  </span>
                  <span className={cn(
                    "px-2 py-0.5 rounded",
                    asset.status === "ready" ? "bg-green-100 text-green-800" : "bg-yellow-100 text-yellow-800"
                  )}>
                    {asset.status === "ready" ? "就绪" : "处理中"}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Featured Knowledge */}
      {featuredKnowledge.length > 0 && (
        <section className="mb-8">
          <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
            <Lightbulb className="w-5 h-5 text-primary" />
            重点知识点
          </h2>
          <div className="space-y-3">
            {featuredKnowledge.map((unit) => (
              <div
                key={unit.id}
                className="p-4 bg-card border border-border rounded-lg"
              >
                <h3 className="font-medium text-primary mb-2">{unit.concept_name}</h3>
                <p className="text-sm text-muted-foreground line-clamp-3">
                  {unit.definition}
                </p>
                <div className="mt-2">
                  <span className="text-xs text-muted-foreground">
                    重要性: {Math.round(unit.importance_score * 100)}%
                  </span>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Summary Content */}
      <section className="mb-8">
        <h2 className="text-lg font-semibold mb-4">📝 简报内容</h2>
        <div className="prose-content bg-card border border-border rounded-lg p-6">
          <ReactMarkdown>{todayBriefing.summary_md}</ReactMarkdown>
        </div>
      </section>

      {/* Status */}
      <div className="flex items-center justify-between text-sm text-muted-foreground pt-4 border-t border-border">
        <div className="flex items-center gap-4">
          <span className="flex items-center gap-1">
            <Clock className="w-4 h-4" />
            生成于 {new Date(todayBriefing.created_at).toLocaleTimeString("zh-CN")}
          </span>
          {todayBriefing.is_sent && (
            <span className="text-green-600">✓ 邮件已发送</span>
          )}
        </div>
        <span>
          共 {todayBriefing.featured_assets.length} 资源，
          {todayBriefing.featured_knowledge_units.length} 知识点
        </span>
      </div>
    </div>
  );
}
