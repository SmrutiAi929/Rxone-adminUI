"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useParams } from "next/navigation";
import { ReactNode } from "react";
import { useSession } from "next-auth/react";

// RxOne agents: hide Voice and VMN Mapping tabs (not used for healthcare)
const RXONE_SLUGS = ["giva", "gsdm", "rova", "artemis", "artemis-demo"];

// All available tabs (healthcare tabs shown only for the relevant agent slug; slugExclude = hide for those slugs)
const allTabs = [
  { segment: "", label: "Overview", roles: ["ADMIN", "USER"] },
  { segment: "/calls", label: "Calls", roles: ["ADMIN", "USER"] },
  { segment: "/instructions", label: "Configuration", roles: ["ADMIN"] },
  { segment: "/doctor-profiles", label: "Doctor Profiles", roles: ["ADMIN"], slugOnly: ["artemis-demo", "artemis"] },
  { segment: "/maternity-schemes", label: "Maternity Schemes", roles: ["ADMIN"], slugOnly: ["giva"] },
  { segment: "/skill-programs", label: "Skill Programs", roles: ["ADMIN"], slugOnly: ["gsdm"] },
  { segment: "/callflow", label: "Call Flow", roles: ["ADMIN"] },
  { segment: "/guardrails", label: "Guardrails", roles: ["ADMIN"] },
  { segment: "/voice", label: "Voice", roles: ["ADMIN"], slugExclude: RXONE_SLUGS },
  { segment: "/telephony", label: "Telephony", roles: ["ADMIN"] },
  { segment: "/vmn-mapping", label: "VMN Mapping", roles: ["ADMIN"], slugExclude: RXONE_SLUGS },
  { segment: "/feedback", label: "Feedback", roles: ["ADMIN", "USER"] },
  { segment: "/review", label: "Human Review", roles: ["ADMIN", "USER"] },
];

export default function VoiceAgentLayout({ children }: { children: ReactNode }) {
  const [mounted, setMounted] = useState(false);
  const [agentSlug, setAgentSlug] = useState<string | null>(null);
  const pathname = usePathname();
  const params = useParams();
  const id = params?.id as string;
  const base = `/voiceagents/${id}`;
  const { data: session } = useSession();

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!id) return;
    fetch(`/api/voiceagents/${id}`)
      .then((r) => r.ok ? r.json() : null)
      .then((data: { slug?: string } | null) => {
        if (data?.slug) setAgentSlug(data.slug);
      })
      .catch(() => setAgentSlug(null));
  }, [id]);

  const userRole = mounted ? (session?.user?.role || "USER") : "USER";

  const tabs = allTabs.filter((tab) => {
    if (!tab.roles.includes(userRole)) return false;
    const t = tab as { slugOnly?: string[]; slugExclude?: string[] };
    if (t.slugExclude && agentSlug != null && t.slugExclude.includes(agentSlug)) return false;
    const slugOnly = t.slugOnly;
    if (!slugOnly) return true;
    return agentSlug != null && slugOnly.includes(agentSlug);
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2 text-sm text-slate-500">
        <Link href="/voiceagents" className="hover:underline">
          VoiceAgents
        </Link>
        <span>/</span>
        <span className="text-slate-700">Details</span>
      </div>

      <nav className="flex gap-1 border-b border-slate-200 overflow-x-auto">
        {tabs.map((tab) => {
          const href = base + tab.segment;
          const active =
            tab.segment === ""
              ? pathname === base
              : pathname.startsWith(base + tab.segment);
          return (
            <Link
              key={tab.segment}
              href={href}
              className={
                "px-4 py-2 text-sm font-medium whitespace-nowrap border-b-2 -mb-px transition " +
                (active
                  ? "border-indigo-600 text-indigo-600"
                  : "border-transparent text-slate-500 hover:text-slate-700")
              }
            >
              {tab.label}
            </Link>
          );
        })}
      </nav>

      {children}
    </div>
  );
}
