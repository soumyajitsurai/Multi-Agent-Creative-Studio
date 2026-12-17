import type { Metadata } from "next";
import { DM_Sans, Manrope } from "next/font/google";

import "./globals.css";

const sans = DM_Sans({ subsets: ["latin"], weight: ["400", "500", "600", "700"] });
const display = Manrope({
  subsets: ["latin"],
  weight: ["500", "600", "700", "800"],
  variable: "--font-display",
});

export const metadata: Metadata = {
  title: "Creative Studio",
  description: "A campaign brief for one brand.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className={`${sans.className} ${display.variable}`}>{children}</body>
    </html>
  );
}
