import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LoRa Dashboard",
  description: "Real-time LoRa sensor mesh monitoring",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-gray-950 text-gray-100">
        <nav className="border-b border-gray-800 px-6 py-4">
          <div className="flex items-center justify-between max-w-7xl mx-auto">
            <h1 className="text-xl font-bold text-green-400">LoRa Dashboard</h1>
            <span className="text-sm text-gray-500">Sensor Mesh Monitor</span>
          </div>
        </nav>
        <main className="max-w-7xl mx-auto px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
