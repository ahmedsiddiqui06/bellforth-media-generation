import type { Metadata } from "next";
import { Inter } from "next/font/google";

import { BrandBanner } from "@/components/brand/brand-banner";
import { BrandFooter } from "@/components/brand/brand-footer";
import { BrandNav } from "@/components/brand/brand-nav";
import { Toaster } from "@/components/ui/sonner";
import { QueryProvider } from "@/lib/query-provider";

import "./globals.css";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
});

export const metadata: Metadata = {
  title: "Bellforth Content Pipeline — Review Dashboard",
  description:
    "Review, approve, and reject AI-generated social posts from the Bellforth content pipeline.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${inter.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col bg-background font-sans text-foreground">
        <QueryProvider>
          <BrandBanner />
          <BrandNav />
          <main className="flex-1">{children}</main>
          <BrandFooter />
          <Toaster />
        </QueryProvider>
      </body>
    </html>
  );
}
