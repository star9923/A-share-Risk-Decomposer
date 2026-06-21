import "./globals.css";
import type { ReactNode } from "react";

export const metadata = {
  title: "A-share Risk Decomposer",
  description: "Local research workbench for A-share risk decomposition.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
