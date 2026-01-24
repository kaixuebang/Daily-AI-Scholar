"use client";

import { useCallback, useEffect, useState } from "react";
import { useDropzone } from "react-dropzone";
import {
  FileText,
  Book,
  Presentation,
  Music,
  Video,
  Upload,
  Trash2,
  RefreshCw,
  Search,
  AlertCircle,
  CheckCircle,
  Clock,
  Loader2,
} from "lucide-react";
import { cn, formatFileSize, formatDate, getAssetTypeLabel, getStatusColor } from "@/lib/utils";
import { assetsApi, Asset } from "@/lib/api";
import { useAppStore } from "@/stores";

const typeIcons: Record<string, React.ElementType> = {
  paper: FileText,
  textbook: Book,
  slides: Presentation,
  lecture_notes: FileText,
  audio: Music,
  video: Video,
  other: FileText,
};

const statusIcons: Record<string, React.ElementType> = {
  pending: Clock,
  processing: Loader2,
  ready: CheckCircle,
  failed: AlertCircle,
};

export function LibraryPanel() {
  const { assets, setAssets, assetsLoading, setAssetsLoading, addAsset: addAssetToStore } = useAppStore();
  const [searchQuery, setSearchQuery] = useState("");
  const [uploadDialogOpen, setUploadDialogOpen] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);

  // Fetch assets on mount
  useEffect(() => {
    fetchAssets();
  }, []);

  const fetchAssets = async () => {
    setAssetsLoading(true);
    try {
      const response = await assetsApi.list({ search: searchQuery || undefined });
      setAssets(response.items);
    } catch (error) {
      console.error("Failed to fetch assets:", error);
    } finally {
      setAssetsLoading(false);
    }
  };

  // Dropzone for file upload
  const onDrop = useCallback((acceptedFiles: File[]) => {
    if (acceptedFiles.length > 0) {
      setUploadFile(acceptedFiles[0]);
      setUploadDialogOpen(true);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "application/pdf": [".pdf"],
      "audio/*": [".mp3", ".wav", ".m4a"],
      "video/*": [".mp4", ".mov", ".avi"],
    },
    maxSize: 100 * 1024 * 1024, // 100MB
    multiple: false,
  });

  const handleUpload = async (title: string, type: string) => {
    if (!uploadFile) return;

    setUploading(true);
    try {
      const result = await assetsApi.upload(uploadFile, { title, type });
      addAssetToStore(result);
      setUploadDialogOpen(false);
      setUploadFile(null);
      fetchAssets();
    } catch (error) {
      console.error("Upload failed:", error);
      alert("上传失败: " + (error instanceof Error ? error.message : "未知错误"));
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (asset: Asset) => {
    if (!confirm(`确定要删除 "${asset.title}" 吗？`)) return;

    try {
      await assetsApi.delete(asset.id);
      fetchAssets();
    } catch (error) {
      console.error("Delete failed:", error);
    }
  };

  const filteredAssets = assets.filter(
    (asset) =>
      asset.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      asset.original_filename.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="flex flex-col h-full">
      {/* Search */}
      <div className="p-3 border-b border-border">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <input
            type="text"
            placeholder="搜索资源..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-3 py-2 bg-muted rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-primary"
          />
        </div>
      </div>

      {/* Upload Area */}
      <div className="p-3 border-b border-border">
        <div
          {...getRootProps()}
          className={cn(
            "border-2 border-dashed rounded-lg p-4 text-center cursor-pointer transition-colors",
            isDragActive ? "border-primary bg-primary/5" : "border-muted-foreground/25 hover:border-primary/50"
          )}
        >
          <input {...getInputProps()} />
          <Upload className="w-8 h-8 mx-auto mb-2 text-muted-foreground" />
          <p className="text-sm text-muted-foreground">
            {isDragActive ? "放开以上传" : "拖拽文件到此处或点击上传"}
          </p>
          <p className="text-xs text-muted-foreground mt-1">支持 PDF、音频、视频</p>
        </div>
      </div>

      {/* Asset List */}
      <div className="flex-1 overflow-auto">
        {assetsLoading ? (
          <div className="flex items-center justify-center h-32">
            <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
          </div>
        ) : filteredAssets.length === 0 ? (
          <div className="text-center py-8 text-muted-foreground">
            <FileText className="w-12 h-12 mx-auto mb-2 opacity-50" />
            <p>暂无资源</p>
            <p className="text-xs mt-1">上传文件开始使用</p>
          </div>
        ) : (
          <div className="divide-y divide-border">
            {filteredAssets.map((asset) => {
              const TypeIcon = typeIcons[asset.type] || FileText;
              const StatusIcon = statusIcons[asset.status] || Clock;

              return (
                <div
                  key={asset.id}
                  className="p-3 hover:bg-muted/50 transition-colors group"
                >
                  <div className="flex items-start gap-3">
                    <div className="p-2 bg-primary/10 rounded-lg">
                      <TypeIcon className="w-5 h-5 text-primary" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <h3 className="font-medium text-sm truncate">{asset.title}</h3>
                      <div className="flex items-center gap-2 mt-1">
                        <span className={cn("text-xs px-2 py-0.5 rounded-full", getStatusColor(asset.status))}>
                          <StatusIcon className={cn("w-3 h-3 inline mr-1", asset.status === "processing" && "animate-spin")} />
                          {asset.status === "ready" ? "就绪" : asset.status === "processing" ? "处理中" : asset.status === "pending" ? "待处理" : "失败"}
                        </span>
                        <span className="text-xs text-muted-foreground">
                          {getAssetTypeLabel(asset.type)}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 mt-1 text-xs text-muted-foreground">
                        <span>{formatFileSize(asset.file_size)}</span>
                        <span>•</span>
                        <span>{formatDate(asset.created_at)}</span>
                        {asset.knowledge_unit_count > 0 && (
                          <>
                            <span>•</span>
                            <span>{asset.knowledge_unit_count} 知识点</span>
                          </>
                        )}
                      </div>
                    </div>
                    <button
                      onClick={() => handleDelete(asset)}
                      className="opacity-0 group-hover:opacity-100 p-1.5 hover:bg-destructive/10 rounded transition-all"
                    >
                      <Trash2 className="w-4 h-4 text-destructive" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Upload Dialog */}
      {uploadDialogOpen && uploadFile && (
        <UploadDialog
          file={uploadFile}
          uploading={uploading}
          onUpload={handleUpload}
          onCancel={() => {
            setUploadDialogOpen(false);
            setUploadFile(null);
          }}
        />
      )}
    </div>
  );
}

function UploadDialog({
  file,
  uploading,
  onUpload,
  onCancel,
}: {
  file: File;
  uploading: boolean;
  onUpload: (title: string, type: string) => void;
  onCancel: () => void;
}) {
  const [title, setTitle] = useState(file.name.replace(/\.[^/.]+$/, ""));
  const [type, setType] = useState("paper");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onUpload(title, type);
  };

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="bg-card rounded-lg shadow-xl w-full max-w-md p-6">
        <h2 className="text-lg font-semibold mb-4">上传资源</h2>
        <form onSubmit={handleSubmit}>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-1">文件</label>
              <p className="text-sm text-muted-foreground px-3 py-2 bg-muted rounded">
                {file.name} ({formatFileSize(file.size)})
              </p>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">标题</label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full px-3 py-2 border border-input rounded-md focus:outline-none focus:ring-2 focus:ring-primary"
                required
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">类型</label>
              <select
                value={type}
                onChange={(e) => setType(e.target.value)}
                className="w-full px-3 py-2 border border-input rounded-md focus:outline-none focus:ring-2 focus:ring-primary"
              >
                <option value="paper">论文</option>
                <option value="textbook">教材</option>
                <option value="slides">讲义</option>
                <option value="lecture_notes">笔记</option>
                <option value="audio">音频</option>
                <option value="video">视频</option>
                <option value="other">其他</option>
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-3 mt-6">
            <button
              type="button"
              onClick={onCancel}
              className="px-4 py-2 text-sm rounded-md hover:bg-muted"
              disabled={uploading}
            >
              取消
            </button>
            <button
              type="submit"
              disabled={uploading || !title}
              className="px-4 py-2 text-sm bg-primary text-primary-foreground rounded-md hover:bg-primary/90 disabled:opacity-50"
            >
              {uploading ? (
                <>
                  <Loader2 className="w-4 h-4 inline mr-2 animate-spin" />
                  上传中...
                </>
              ) : (
                "上传"
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
