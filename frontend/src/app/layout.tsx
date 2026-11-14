import type { Metadata } from "next";
import type { ReactNode } from "react";
import { SessionProvider } from "@/components/session";
import { Shell } from "@/components/shell";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "MedGuard AI", template: "%s | MedGuard AI" },
  description: "Plataforma acadêmica de monitoramento clínico multimodal com dados sintéticos.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="pt-BR"><body><SessionProvider><Shell>{children}</Shell></SessionProvider></body></html>;
}
