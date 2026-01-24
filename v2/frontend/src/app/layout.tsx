import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
    title: "Knowledge OS - Daily AI Scholar v2.0",
    description: "个人知识操作系统 - 智能学术阅读助手",
    keywords: ["知识管理", "学术论文", "AI助手", "每日简报"],
};

export default function RootLayout({
    children,
}: Readonly<{
    children: React.ReactNode;
}>) {
    return (
        <html lang="zh-CN" suppressHydrationWarning>
            <body className={inter.className}>
                <div className="min-h-screen bg-background antialiased">
                    {children}
                </div>
            </body>
        </html>
    );
}
