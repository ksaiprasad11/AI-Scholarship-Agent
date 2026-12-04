import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { SiteNav } from "@/components/SiteNav";
import { Toaster } from "@/components/ui/sonner";
import { AgentationWrapper } from "@/components/AgentationWrapper";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "AI Scholarship Agent",
  description: "Self-learning browser agent for scholarship applications",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full bg-background text-foreground">
        <div className="flex min-h-screen">
          {/* Sidebar */}
          <SiteNav />

          {/* Main content */}
          <div className="flex flex-1 flex-col">
            <main className="flex-1 p-6 md:p-8">{children}</main>
          </div>
        </div>
        <Toaster richColors position="top-right" />
        <AgentationWrapper />
      </body>
    </html>
  );
}
