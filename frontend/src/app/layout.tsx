import type { Metadata } from "next";
import { EB_Garamond, Manrope } from "next/font/google";
import "./globals.css";
import { AppProvider } from "@/context/AppContext";
import { Navbar } from "@/components/Navbar";
import { Toast } from "@/components/Toast";
import { AuthProvider } from "@/lib/auth/AuthContext";

const ebGaramond = EB_Garamond({
  variable: "--font-headline",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
});

const manrope = Manrope({
  variable: "--font-body",
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700", "800"],
});

export const metadata: Metadata = {
  title: "MUJ INTURNS | Internship matching (student project)",
  description:
    "A student project (PBL-3): course-integrated internship matching. Not an official Manipal University Jaipur service.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      className={`${ebGaramond.variable} ${manrope.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col font-sans bg-[#FAF8F5] text-[#2A2421]">
        <AuthProvider>
          <AppProvider>
            <Navbar />
            <main className="flex-1">{children}</main>
            <Toast />
          </AppProvider>
        </AuthProvider>
      </body>
    </html>
  );
}

