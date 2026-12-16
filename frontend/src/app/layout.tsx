import type { Metadata } from "next";
import type { ReactNode } from "react";

import { Nav } from "@/components/Nav";

import "./globals.css";

export const metadata: Metadata = {
  title: "RailGuard AI",
  description: "Research prototype dashboard. Not an operational railway system.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="shell">
          <Nav />
          <div className="content">
            <p className="notice" role="note">
              Research prototype. Not a railway control, signalling or safety system. Scores are
              anomaly indicators, simulator results are synthetic and incident figures are
              historical statistics.
            </p>
            <main>{children}</main>
          </div>
        </div>
      </body>
    </html>
  );
}
