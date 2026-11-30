import type React from "react"
import "@/app/globals.css"
import { Inter, JetBrains_Mono, Orbitron } from "next/font/google"
import { ThemeProvider } from "@/components/theme-provider"

// Supporting typography — clean modern sans-serif
const sans = Inter({ subsets: ["latin"], variable: "--font-sans" })
// Terminal / code typography
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono" })
// Display typography — heavy, futuristic, angular; uppercase headlines
const display = Orbitron({ subsets: ["latin"], variable: "--font-display" })

export const metadata = {
  title: "GDG Algiers CTF — Blockchain CTF",
  description: "GDG Algiers CTF blockchain challenge infrastructure",
  generator: "GDG Algiers CTF",
  icons: {
    icon: "/ctf-badge.png",
  },
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`dark ${sans.variable} ${mono.variable} ${display.variable}`}
    >
      <body className="antialiased font-sans">
        <ThemeProvider attribute="class" defaultTheme="dark" enableSystem={false} disableTransitionOnChange>
          {children}
        </ThemeProvider>
      </body>
    </html>
  )
}
