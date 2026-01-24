import { create } from "zustand";
import { Asset, ChatMessage, DailyBriefing } from "@/lib/api";

interface AppState {
  // Assets
  assets: Asset[];
  selectedAsset: Asset | null;
  assetsLoading: boolean;
  setAssets: (assets: Asset[]) => void;
  setSelectedAsset: (asset: Asset | null) => void;
  setAssetsLoading: (loading: boolean) => void;
  addAsset: (asset: Asset) => void;
  removeAsset: (id: string) => void;

  // Briefing
  todayBriefing: DailyBriefing | null;
  briefingLoading: boolean;
  setTodayBriefing: (briefing: DailyBriefing | null) => void;
  setBriefingLoading: (loading: boolean) => void;

  // Chat
  chatMessages: ChatMessage[];
  chatLoading: boolean;
  addChatMessage: (message: ChatMessage) => void;
  setChatLoading: (loading: boolean) => void;
  clearChatHistory: () => void;
}

export const useAppStore = create<AppState>((set) => ({
  // Assets
  assets: [],
  selectedAsset: null,
  assetsLoading: false,
  setAssets: (assets) => set({ assets }),
  setSelectedAsset: (asset) => set({ selectedAsset: asset }),
  setAssetsLoading: (loading) => set({ assetsLoading: loading }),
  addAsset: (asset) => set((state) => ({ assets: [asset, ...state.assets] })),
  removeAsset: (id) => set((state) => ({ assets: state.assets.filter((a) => a.id !== id) })),

  // Briefing
  todayBriefing: null,
  briefingLoading: false,
  setTodayBriefing: (briefing) => set({ todayBriefing: briefing }),
  setBriefingLoading: (loading) => set({ briefingLoading: loading }),

  // Chat
  chatMessages: [],
  chatLoading: false,
  addChatMessage: (message) => set((state) => ({ chatMessages: [...state.chatMessages, message] })),
  setChatLoading: (loading) => set({ chatLoading: loading }),
  clearChatHistory: () => set({ chatMessages: [] }),
}));
