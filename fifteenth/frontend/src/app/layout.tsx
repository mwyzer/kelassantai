import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Santai AI Assistant | Ruang Belajar Kelas Santai",
  description:
    "Ruang tanya-jawab materi kursus Python Fullstack Kelas Santai berbasis dokumen RAG, riwayat percakapan, dan kontrol kuota token harian.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
};

const FOUC_THEME_SCRIPT = `
try {
  var savedScheme = localStorage.getItem("color-scheme");
  var meta = document.querySelector('meta[name="color-scheme"]');
  if (savedScheme === "light" || savedScheme === "dark") {
    if (meta) meta.setAttribute("content", savedScheme);
    document.documentElement.dataset.theme = savedScheme;
  }
} catch (e) {}
`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="id" suppressHydrationWarning>
      <head>
        <meta name="color-scheme" content="light dark" />
        <script dangerouslySetInnerHTML={{ __html: FOUC_THEME_SCRIPT }} />
      </head>
      <body>
        <a href="#konten-utama" className="skip-link">
          Langsung ke area utama
        </a>
        {children}
      </body>
    </html>
  );
}
