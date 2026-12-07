import type { Metadata } from "next";
import { DM_Sans, Sora } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/ThemeProvider";

const dmSans = DM_Sans({ subsets: ["latin"], variable: "--font-dm-sans", display: "swap" });
const sora = Sora({ subsets: ["latin"], variable: "--font-sora", display: "swap" });

export const metadata: Metadata = {
  title: "NestWorth — Know what a home is worth",
  description: "Plain-English US home price estimator and 50-state + DC housing market overview.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${dmSans.variable} ${sora.variable}`}>
      <body className="min-h-screen bg-[#F7F8FA] dark:bg-slate-950 text-slate-900 dark:text-slate-100 antialiased selection:bg-[#E0F2FE] selection:text-[#1E40AF]">
        <ThemeProvider>{children}</ThemeProvider>
      </body>
    </html>
  );
}
