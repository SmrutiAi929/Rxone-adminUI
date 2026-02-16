"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Image from "next/image";
import { useSession } from "next-auth/react";
import { SidebarNav } from "@/components/SidebarNav";
import { Topbar } from "@/components/Topbar";

// Top branding: text only (RxOne). Pragya logo at bottom.
const CUSTOMER_NAME = process.env.NEXT_PUBLIC_CUSTOMER_NAME || "RxOne";

export function AppShell({ children }: { children: React.ReactNode }) {
  const [mounted, setMounted] = useState(false);
  const { data: session } = useSession();

  useEffect(() => {
    setMounted(true);
  }, []);

  const customerName = CUSTOMER_NAME;

  return (
    <div className="min-h-screen">
      <div className="mx-auto flex max-w-7xl gap-6 px-4 py-6 sm:px-6 lg:px-8">
        <aside className="hidden w-64 shrink-0 lg:block">
          <div className="sticky top-6 flex flex-col rounded-2xl border border-slate-200 bg-white shadow-sm" style={{ minHeight: "calc(100vh - 3rem)" }}>
            {/* RxOne - text only for now */}
            <div className="p-4 border-b border-slate-100 min-h-[72px] flex items-center justify-center">
              <span className="text-xl font-semibold text-slate-800">{customerName}</span>
            </div>

            {/* VoiceAgent Admin */}
            <div className="p-4">
              <Link href="/" className="block rounded-xl px-2 py-2 hover:bg-slate-50">
                <div className="text-sm font-semibold text-slate-900">VoiceAgent Admin</div>
                <div className="text-xs text-slate-500">Configuration & analytics</div>
              </Link>
              <div className="mt-4">
                <SidebarNav />
              </div>
            </div>

            {/* Spacer to push footer to bottom */}
            <div className="flex-1" />

            {/* Powered by Pragya */}
            <div className="p-4 border-t border-slate-100">
              <div className="flex flex-col items-center gap-2 py-2">
                <span className="text-xs text-slate-400">Powered by</span>
                <Image
                  src="/logos/pragyalogo.png"
                  alt="Pragya"
                  width={100}
                  height={28}
                  className="object-contain"
                />
              </div>
            </div>
          </div>
        </aside>

        <div className="min-w-0 flex-1">
          <Topbar />
          <div className="mt-6">{children}</div>
        </div>
      </div>
    </div>
  );
}
