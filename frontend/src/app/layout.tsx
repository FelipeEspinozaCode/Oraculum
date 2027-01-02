import type { Metadata, Viewport } from "next";
import { Cinzel, Manrope } from "next/font/google";
import type { ReactNode } from "react";

import { SiteFooter } from "@/components/layout/SiteFooter";
import { SiteHeader } from "@/components/layout/SiteHeader";
import { WizardBackdrop } from "@/components/scene/WizardBackdrop";
import { AppProviders } from "@/providers/AppProviders";

import "./globals.css";

const displayFont = Cinzel({
  subsets: ["latin"],
  variable: "--font-cinzel",
  display: "swap",
});

const bodyFont = Manrope({
  subsets: ["latin"],
  variable: "--font-manrope",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "Oraculum — Un espejo para tus preguntas",
    template: "%s · Oraculum",
  },
  description:
    "Tarot, runas y carta astral en un espacio de introspección oscuro y ceremonial. Elige el lenguaje con el que quieres preguntar.",
  applicationName: "Oraculum",
};

export const viewport: Viewport = {
  themeColor: "#09080c",
  colorScheme: "dark",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="es" className={`${displayFont.variable} ${bodyFont.variable}`}>
      <body className="min-h-dvh bg-ink font-body text-parchment antialiased">
        <a
          href="#contenido"
          className="sr-only z-50 rounded-full bg-parchment px-4 py-2 text-sm font-semibold text-ink focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
        >
          Saltar al contenido
        </a>
        <AppProviders>
          <WizardBackdrop />
          <div className="relative z-10 flex min-h-dvh flex-col">
            <SiteHeader />
            <div id="contenido" tabIndex={-1} className="flex flex-1 flex-col outline-none">
              {children}
            </div>
            <SiteFooter />
          </div>
        </AppProviders>
      </body>
    </html>
  );
}
