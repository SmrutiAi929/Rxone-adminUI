"use client";

import { useEffect, useState, useRef } from "react";
import { useParams } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { Card } from "@/components/ui/Card";
import { VOICE_NAMES, ACCENTS, LANGUAGES, ENGINE_LABELS } from "@/lib/validation";
import { deriveTemplateFromSample } from "@/lib/samplePayloadDeriver";

// Debounced payload textarea: local state for responsive typing, debounced parent update to avoid full-page re-renders
function PayloadTextarea({
  value,
  onChangeDebounced,
  valueRef,
  ...props
}: {
  value: string;
  onChangeDebounced: (v: string) => void;
  valueRef: React.MutableRefObject<string>;
} & React.ComponentProps<typeof Textarea>) {
  const [local, setLocal] = useState(value);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const DEBOUNCE_MS = 250;

  useEffect(() => {
    setLocal(value);
    valueRef.current = value;
  }, [value, valueRef]);

  const handleChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const v = e.target.value;
    setLocal(v);
    valueRef.current = v;
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => {
      onChangeDebounced(v);
      debounceRef.current = null;
    }, DEBOUNCE_MS);
  };

  return <Textarea {...props} value={local} onChange={handleChange} />;
}

// Canonical key order for RxOne payload (top-level and meta) so template always displays in correct order
const RXONE_TEMPLATE_TOP_KEYS = [
  "call_sid",
  "user_id",
  "agent_id",
  "caller_name",
  "phone",
  "interaction_type",
  "call_purpose",
  "call_outcome",
  "transcript",
  "appointment_booking_details",
  "meta",
] as const;
const META_KEYS = ["channel", "source", "language", "raw_data"] as const;

function normalizeRxOneTemplateOrder(obj: Record<string, unknown>): Record<string, unknown> {
  const result: Record<string, unknown> = {};
  for (const k of RXONE_TEMPLATE_TOP_KEYS) {
    if (!(k in obj)) continue;
    const v = obj[k];
    if (k === "meta" && v && typeof v === "object" && !Array.isArray(v)) {
      const metaResult: Record<string, unknown> = {};
      for (const m of META_KEYS) {
        if (m in (v as Record<string, unknown>)) metaResult[m] = (v as Record<string, unknown>)[m];
      }
      for (const m of Object.keys(v as Record<string, unknown>)) {
        if (!META_KEYS.includes(m as typeof META_KEYS[number])) metaResult[m] = (v as Record<string, unknown>)[m];
      }
      result[k] = metaResult;
    } else {
      result[k] = v;
    }
  }
  for (const k of Object.keys(obj)) {
    if (!RXONE_TEMPLATE_TOP_KEYS.includes(k as (typeof RXONE_TEMPLATE_TOP_KEYS)[number])) result[k] = obj[k];
  }
  return result;
}

// Default RxOne payload template (sent to your endpoint after call – voice AI outcome + transcript)
const DEFAULT_RXONE_TEMPLATE = {
  call_sid: "{call_sid}",
  user_id: "{user_id}",
  agent_id: "{agent_id}",
  caller_name: "{caller_name}",
  phone: "{customer_number}",
  interaction_type: "call",
  call_purpose: "{call_purpose}",
  call_outcome: "{completion_status}",
  transcript: {
    summary: "{transcript_summary}",
    segments: []
  },
  appointment_booking_details: {},
  meta: {
    channel: "voice_ai",
    source: "artemis_telephony",
    language: "en-IN",
    raw_data: {}
  }
};


// Default Exotel payload structure (what Exotel sends – start event / stream)
const DEFAULT_EXOTEL_TEMPLATE = {
  event: "start",
  stream_sid: "a9126601153ca677a2960332408d1a23",
  sequence_number: "1",
  start: {
    stream_sid: "a9126601153ca677a2960332408d1a23",
    call_sid: "0714f50a6dde29d8b885fa9f8d761a23",
    account_sid: "rxone1",
    from: "09556091099",
    to: "01143146492",
    media_format: {
      encoding: "base64",
      sample_rate: "8000",
      bit_rate: "128kbps"
    }
  }
};

interface VoiceAgent {
  id: string;
  name: string;
  slug: string;
  phoneNumber?: string;
  greeting: string;
  accent: keyof typeof ACCENTS;
  language: keyof typeof LANGUAGES;
  voiceName: keyof typeof VOICE_NAMES;
  engine: keyof typeof ENGINE_LABELS;
  isActive: boolean;
  systemInstructions?: string;
  siPayloadTemplate?: object;
  waybeoPayloadTemplate?: object;
  // Webhook endpoints
  siCustomerName?: string;
  siEndpointUrl?: string;
  siAuthHeader?: string;
  waybeoEndpointUrl?: string;
  waybeoAuthHeader?: string;
  rxoneUserId?: string | null;
  rxoneAgentId?: string | null;
  // Saved sample payloads for reference
  siSamplePayload?: object;
  waybeoSamplePayload?: object;
  createdAt: string;
  updatedAt: string;
}

interface WebhookTestResult {
  success: boolean;
  status?: number;
  statusText?: string;
  duration?: number;
  error?: string;
  responseBody?: unknown;
  requestPayload?: unknown;
  curlCommand?: string;
}

export default function ConfigurationPage() {
  const params = useParams();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [agent, setAgent] = useState<VoiceAgent | null>(null);
  
  // Form state
  const [form, setForm] = useState({
    name: "",
    phoneNumber: "",
    greeting: "",
    accent: "INDIAN" as keyof typeof ACCENTS,
    language: "ENGLISH" as keyof typeof LANGUAGES,
    voiceName: "ANANYA" as keyof typeof VOICE_NAMES,
    engine: "PRIMARY" as keyof typeof ENGINE_LABELS,
    isActive: true,
  });
  const [systemInstructions, setSystemInstructions] = useState("");
  const [siPayloadTemplate, setSiPayloadTemplate] = useState("");
  const [waybeoPayloadTemplate, setWaybeoPayloadTemplate] = useState("");
  // Refs hold latest payload value so Save uses current text without waiting for debounce; debounce reduces re-renders while typing
  const siPayloadRef = useRef("");
  const waybeoPayloadRef = useRef("");
  const [templateNotice, setTemplateNotice] = useState<string | null>(null);
  const [templateNoticeType, setTemplateNoticeType] = useState<"success" | "warning" | null>(null);
  // Webhook endpoint state
  const [siCustomerName, setSiCustomerName] = useState("");
  const [siEndpointUrl, setSiEndpointUrl] = useState("");
  const [siAuthHeader, setSiAuthHeader] = useState("");
  const [waybeoEndpointUrl, setWaybeoEndpointUrl] = useState("");
  const [waybeoAuthHeader, setWaybeoAuthHeader] = useState("");
  const [rxoneUserId, setRxoneUserId] = useState("");
  const [rxoneAgentId, setRxoneAgentId] = useState("");
  // Sample payload state
  const [siSamplePayload, setSiSamplePayload] = useState("");
  const [waybeoSamplePayload, setWaybeoSamplePayload] = useState("");
  const [siDeriveResult, setSiDeriveResult] = useState<{ mapped: string[]; literal: string[]; autoFixes: string[] } | null>(null);
  const [waybeoDeriveResult, setWaybeoDeriveResult] = useState<{ mapped: string[]; literal: string[]; autoFixes: string[] } | null>(null);
  const [deriveError, setDeriveError] = useState<string | null>(null);
  // Test webhook state
  const [siTestLoading, setSiTestLoading] = useState(false);
  const [waybeoTestLoading, setWaybeoTestLoading] = useState(false);
  const [siTestResult, setSiTestResult] = useState<WebhookTestResult | null>(null);
  const [waybeoTestResult, setWaybeoTestResult] = useState<WebhookTestResult | null>(null);
  
  const [activeTab, setActiveTab] = useState<"settings" | "technical" | "si" | "waybeo">("settings");

  useEffect(() => {
    fetch(`/api/voiceagents/${params.id}`)
      .then((r) => r.json())
      .then((data: VoiceAgent) => {
        setAgent(data);
        setForm({
          name: data.name || "",
          phoneNumber: data.phoneNumber || "",
          greeting: data.greeting || "",
          accent: data.accent || "INDIAN",
          language: data.language || "ENGLISH",
          voiceName: data.voiceName || "ANANYA",
          engine: data.engine || "PRIMARY",
          isActive: data.isActive ?? true,
        });
        setSystemInstructions(data.systemInstructions || "");
        const siInit = data.siPayloadTemplate
          ? JSON.stringify(normalizeRxOneTemplateOrder(data.siPayloadTemplate as Record<string, unknown>), null, 2)
          : JSON.stringify(DEFAULT_RXONE_TEMPLATE, null, 2);
        const waybeoInit = data.waybeoPayloadTemplate
          ? JSON.stringify(data.waybeoPayloadTemplate, null, 2)
          : JSON.stringify(DEFAULT_EXOTEL_TEMPLATE, null, 2);
        setSiPayloadTemplate(siInit);
        setWaybeoPayloadTemplate(waybeoInit);
        siPayloadRef.current = siInit;
        waybeoPayloadRef.current = waybeoInit;
        // Set webhook endpoints
        setSiCustomerName(data.siCustomerName || "");
        setSiEndpointUrl(data.siEndpointUrl || "");
        setSiAuthHeader(data.siAuthHeader || "");
        setWaybeoEndpointUrl(data.waybeoEndpointUrl || "");
        setWaybeoAuthHeader(data.waybeoAuthHeader || "");
        setRxoneUserId(data.rxoneUserId || "");
        setRxoneAgentId(data.rxoneAgentId || "");
        // Load saved sample payloads
        if (data.siSamplePayload) {
          setSiSamplePayload(JSON.stringify(data.siSamplePayload, null, 2));
        }
        if (data.waybeoSamplePayload) {
          setWaybeoSamplePayload(JSON.stringify(data.waybeoSamplePayload, null, 2));
        }
      })
      .finally(() => setLoading(false));
  }, [params.id]);

  const handleSave = async () => {
    setSaving(true);
    setSaved(false);
    setTemplateNotice(null);
    setTemplateNoticeType(null);
    
    let siTemplate = null;
    let waybeoTemplate = null;
    // Use ref so we have the latest typed value even before debounce flushes
    const siRaw = siPayloadRef.current || siPayloadTemplate;
    const waybeoRaw = waybeoPayloadRef.current || waybeoPayloadTemplate;

    try {
      const parsed = JSON.parse(siRaw);
      siTemplate =
        typeof parsed === "object" && parsed !== null && !Array.isArray(parsed)
          ? normalizeRxOneTemplateOrder(parsed as Record<string, unknown>)
          : parsed;
    } catch {
      alert("Invalid JSON in RxOne Payload Template");
      setSaving(false);
      return;
    }
    
    try {
      waybeoTemplate = JSON.parse(waybeoRaw);
    } catch {
      alert("Invalid JSON in Exotel Payload Template");
      setSaving(false);
      return;
    }
    
    // Parse sample payloads for saving
    // Include when user has content OR when DB already has a value (to preserve it)
    let siSample: object | undefined = undefined;
    let waybeoSample: object | undefined = undefined;
    
    if (siSamplePayload.trim()) {
      try { 
        siSample = JSON.parse(siSamplePayload); 
      } catch (e) { 
        console.warn("[Save] RxOne sample payload is not valid JSON:", e);
      }
    }
    if (waybeoSamplePayload.trim()) {
      try { 
        waybeoSample = JSON.parse(waybeoSamplePayload); 
      } catch (e) { 
        console.warn("[Save] Exotel sample payload is not valid JSON:", e);
      }
    }

    const patchBody: Record<string, unknown> = {
      ...form,
      systemInstructions,
      siPayloadTemplate: siTemplate,
      waybeoPayloadTemplate: waybeoTemplate,
      siCustomerName: siCustomerName || null,
      siEndpointUrl: siEndpointUrl || null,
      siAuthHeader: siAuthHeader || null,
      waybeoEndpointUrl: waybeoEndpointUrl || null,
      waybeoAuthHeader: waybeoAuthHeader || null,
      rxoneUserId: rxoneUserId.trim() || null,
      rxoneAgentId: rxoneAgentId.trim() || null,
    };
    // Include sample payloads when they have content
    if (siSample !== undefined) patchBody.siSamplePayload = siSample;
    if (waybeoSample !== undefined) patchBody.waybeoSamplePayload = waybeoSample;

    // DEBUG: Log RxOne/Exotel sample textarea state and what we're sending
    console.log("[Save] RxOne sample textarea length:", siSamplePayload.length, "| trimmed:", siSamplePayload.trim().length);
    console.log("[Save] Exotel sample textarea length:", waybeoSamplePayload.length, "| trimmed:", waybeoSamplePayload.trim().length);
    console.log("[Save] patchBody has siSamplePayload:", "siSamplePayload" in patchBody, "waybeoSamplePayload:", "waybeoSamplePayload" in patchBody);
    
    const res = await fetch(`/api/voiceagents/${params.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patchBody),
    });
    if (res.ok) {
      const result = await res.json();
      const updated = result?.voiceAgent ?? result;
      
      // DEBUG: Log what we got back
      console.log("[Save] Response siSamplePayload:", updated.siSamplePayload ? "EXISTS" : "NULL");
      console.log("[Save] Response waybeoSamplePayload:", updated.waybeoSamplePayload ? "EXISTS" : "NULL");
      
      setAgent(updated);

      const siValidation = result?.templateValidation?.si;
      const waybeoValidation = result?.templateValidation?.waybeo;
      const issues = [
        ...(siValidation?.unknownPlaceholders ?? []).map((item: string) => `RxOne: ${item}`),
        ...(waybeoValidation?.unknownPlaceholders ?? []).map((item: string) => `Exotel: ${item}`),
      ];

      if (issues.length > 0) {
        setTemplateNotice(
          `Template saved, but these fields are not available from transcripts: ${issues.join(", ")}`
        );
        setTemplateNoticeType("warning");
      } else {
        const cacheClear = result?.cacheClear;
        if (cacheClear?.success) {
          setTemplateNotice("Saved. Runtime changes are live on next call.");
          setTemplateNoticeType("success");
        } else {
          setTemplateNotice(
            "Saved, but telephony cache was not cleared. New calls may use stale config until cache clear/restart."
          );
          setTemplateNoticeType("warning");
        }
      }

      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } else {
      // Show error to user if save fails
      const errorBody = await res.json().catch(() => ({}));
      console.error("[Save] PATCH failed:", res.status, errorBody);
      alert(`Save failed (${res.status}): ${errorBody?.error || "Unknown error"}`);
    }
    setSaving(false);
  };

  const resetSiTemplate = () => {
    const s = JSON.stringify(DEFAULT_RXONE_TEMPLATE, null, 2);
    setSiPayloadTemplate(s);
    siPayloadRef.current = s;
  };

  const resetWaybeoTemplate = () => {
    const w = JSON.stringify(DEFAULT_EXOTEL_TEMPLATE, null, 2);
    setWaybeoPayloadTemplate(w);
    waybeoPayloadRef.current = w;
  };

  const handleDeriveSiTemplate = () => {
    setDeriveError(null);
    setSiDeriveResult(null);
    try {
      const result = deriveTemplateFromSample(siSamplePayload);
      const s = JSON.stringify(result.template, null, 2);
      setSiPayloadTemplate(s);
      siPayloadRef.current = s;
      setSiDeriveResult({ 
        mapped: result.mappedFields, 
        literal: result.literalFields,
        autoFixes: result.autoFixes || []
      });
    } catch (e: unknown) {
      setDeriveError(e instanceof Error ? e.message : "Invalid JSON");
    }
  };

  const handleDeriveWaybeoTemplate = () => {
    setDeriveError(null);
    setWaybeoDeriveResult(null);
    try {
      const result = deriveTemplateFromSample(waybeoSamplePayload);
      const w = JSON.stringify(result.template, null, 2);
      setWaybeoPayloadTemplate(w);
      waybeoPayloadRef.current = w;
      setWaybeoDeriveResult({ 
        mapped: result.mappedFields, 
        literal: result.literalFields,
        autoFixes: result.autoFixes || []
      });
    } catch (e: unknown) {
      setDeriveError(e instanceof Error ? e.message : "Invalid JSON");
    }
  };

  const handleTestSiWebhook = async () => {
    if (!siEndpointUrl) {
      setSiTestResult({ success: false, error: "Please enter a RxOne Endpoint URL first" });
      return;
    }

    let payload;
    try {
      payload = JSON.parse(siPayloadRef.current || siPayloadTemplate);
    } catch {
      setSiTestResult({ success: false, error: "Invalid JSON in payload template" });
      return;
    }

    setSiTestLoading(true);
    setSiTestResult(null);

    try {
      const response = await fetch(`/api/voiceagents/${params.id}/test-webhook`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          webhookType: "si",
          endpointUrl: siEndpointUrl,
          authHeader: siAuthHeader || undefined,
          payload,
          customerName: siCustomerName || form.name,
        }),
      });
      const result = await response.json();
      setSiTestResult(result);
    } catch (e) {
      setSiTestResult({ 
        success: false, 
        error: e instanceof Error ? e.message : "Failed to test webhook" 
      });
    } finally {
      setSiTestLoading(false);
    }
  };

  const handleTestWaybeoWebhook = async () => {
    if (!waybeoEndpointUrl) {
      setWaybeoTestResult({ success: false, error: "Please enter an Exotel Endpoint URL first" });
      return;
    }

    let payload;
    try {
      payload = JSON.parse(waybeoPayloadRef.current || waybeoPayloadTemplate);
    } catch {
      setWaybeoTestResult({ success: false, error: "Invalid JSON in Exotel payload template" });
      return;
    }

    setWaybeoTestLoading(true);
    setWaybeoTestResult(null);

    try {
      const response = await fetch(`/api/voiceagents/${params.id}/test-webhook`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          webhookType: "waybeo",
          endpointUrl: waybeoEndpointUrl,
          authHeader: waybeoAuthHeader || undefined,
          payload,
          customerName: siCustomerName || form.name,
        }),
      });
      const result = await response.json();
      setWaybeoTestResult(result);
    } catch (e) {
      setWaybeoTestResult({ 
        success: false, 
        error: e instanceof Error ? e.message : "Failed to test webhook" 
      });
    } finally {
      setWaybeoTestLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="animate-pulse text-slate-400">Loading...</div>
      </div>
    );
  }

  if (!agent) {
    return <p className="text-red-500">VoiceAgent not found</p>;
  }

  // System Instructions tab hidden for now (sensitive; will expose in a better way later)
  const tabs = [
    { id: "settings" as const, label: "General Settings" },
    // { id: "instructions" as const, label: "System Instructions" }, // hidden
    { id: "technical" as const, label: "Technical" },
    { id: "si" as const, label: "RxOne Payload" },
    { id: "waybeo" as const, label: "Exotel Payload" },
  ];

  return (
    <div className="space-y-6">
      {templateNotice && templateNoticeType && (
        <div
          className={`rounded-md border px-4 py-3 text-sm ${
            templateNoticeType === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-700"
              : "border-amber-200 bg-amber-50 text-amber-700"
          }`}
        >
          {templateNotice}
        </div>
      )}
      {/* Tab Navigation */}
      <div className="border-b border-slate-200">
        <nav className="flex gap-6">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`pb-3 text-sm font-medium border-b-2 transition-colors ${
                activeTab === tab.id
                  ? "border-indigo-500 text-indigo-600"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* General Settings Tab */}
      {activeTab === "settings" && (
        <Card className="p-6 space-y-6">
          <div className="flex items-center justify-between border-b border-slate-100 pb-4">
            <div>
              <h2 className="text-lg font-semibold text-slate-900">General Settings</h2>
              <p className="text-sm text-slate-500">Core settings for this VoiceAgent</p>
            </div>
            <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${
              form.isActive ? "bg-emerald-100 text-emerald-700" : "bg-slate-100 text-slate-500"
            }`}>
              <span className={`h-1.5 w-1.5 rounded-full ${form.isActive ? "bg-emerald-500" : "bg-slate-400"}`} />
              {form.isActive ? "Active" : "Inactive"}
            </span>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Name</label>
              <Input
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="e.g. RxOne VoiceAgent"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Inbound Phone Number</label>
              <Input
                value={form.phoneNumber}
                onChange={(e) => setForm({ ...form, phoneNumber: e.target.value })}
                placeholder="+91 9876543210"
              />
              <p className="mt-1 text-xs text-slate-400">The phone number callers dial to reach this VoiceAgent</p>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1.5">Greeting Message</label>
            <Textarea
              value={form.greeting}
              onChange={(e) => setForm({ ...form, greeting: e.target.value })}
              rows={3}
              placeholder="Hello! Welcome to..."
            />
            <p className="mt-1 text-xs text-slate-400">The first message spoken when a call connects</p>
          </div>

          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Voice</label>
              <select
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm shadow-sm focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500"
                value={form.voiceName}
                onChange={(e) => setForm({ ...form, voiceName: e.target.value as keyof typeof VOICE_NAMES })}
              >
                {Object.entries(VOICE_NAMES).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Accent</label>
              <select
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm shadow-sm focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500"
                value={form.accent}
                onChange={(e) => setForm({ ...form, accent: e.target.value as keyof typeof ACCENTS })}
              >
                {Object.entries(ACCENTS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Language</label>
              <select
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm shadow-sm focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500"
                value={form.language}
                onChange={(e) => setForm({ ...form, language: e.target.value as keyof typeof LANGUAGES })}
              >
                {Object.entries(LANGUAGES).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Engine</label>
              <select
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm shadow-sm focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500"
                value={form.engine}
                onChange={(e) => setForm({ ...form, engine: e.target.value as keyof typeof ENGINE_LABELS })}
              >
                {Object.entries(ENGINE_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-3 pt-2">
            <input
              type="checkbox"
              id="isActive"
              checked={form.isActive}
              onChange={(e) => setForm({ ...form, isActive: e.target.checked })}
              className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            <label htmlFor="isActive" className="text-sm text-slate-700">
              VoiceAgent is active and accepting calls
            </label>
          </div>

          <div className="border-t border-slate-100 pt-4">
            <p className="text-xs text-slate-400">
              Created {new Date(agent.createdAt).toLocaleDateString()} · Last updated {new Date(agent.updatedAt).toLocaleDateString()}
            </p>
          </div>
        </Card>
      )}

      {/* System Instructions tab hidden for now — content kept for when we re-enable */}

      {/* Technical Tab */}
      {activeTab === "technical" && (
        <Card className="p-6 space-y-6">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Technical Configuration</h2>
            <p className="mt-1 text-sm text-slate-500">
              Technical details and endpoints for this VoiceAgent.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="bg-slate-50 rounded-lg p-4 space-y-3">
              <h3 className="text-sm font-semibold text-slate-700">Agent Identifier</h3>
              <div className="space-y-2">
                <div className="flex justify-between items-center">
                  <span className="text-sm text-slate-500">Slug:</span>
                  <code className="bg-white px-2 py-1 rounded border text-sm font-mono">{agent.slug}</code>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-sm text-slate-500">Name:</span>
                  <span className="text-sm font-medium text-slate-700">{form.name}</span>
                </div>
              </div>
            </div>

            <div className="bg-slate-50 rounded-lg p-4 space-y-3">
              <h3 className="text-sm font-semibold text-slate-700">Telephony Endpoint</h3>
              <div className="space-y-2">
                <div className="text-sm text-slate-500">WSS URL (Exotel) for this agent:</div>
                <code className="block bg-white px-2 py-2 rounded border text-xs font-mono break-all">
                  {(() => {
                    const base = (process.env.NEXT_PUBLIC_TELEPHONY_WSS_BASE || "wss://rxoneva.pragyaa.ai/exotel").replace(/\/?$/, "");
                    return `${base}?agent=${agent.slug}`;
                  })()}
                </code>
                <p className="text-xs text-slate-500">Each voice agent uses the same base; <code>?agent={agent.slug}</code> identifies this agent.</p>
                <p className="text-xs text-slate-500">Default base: <code>wss://rxoneva.pragyaa.ai/exotel</code>. Override with NEXT_PUBLIC_TELEPHONY_WSS_BASE in .env.local if needed.</p>
              </div>
            </div>

            <div className="bg-slate-50 rounded-lg p-4 space-y-3">
              <h3 className="text-sm font-semibold text-slate-700">Data Storage</h3>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-slate-500">Base Directory:</span>
                  <code className="bg-white px-2 py-0.5 rounded border font-mono text-xs">/data/{agent.slug}/</code>
                </div>
                <div className="text-slate-500 text-xs space-y-1">
                  <div>• <code>transcripts/</code> — Conversation transcripts</div>
                  <div>• <code>rxone/</code> — RxOne webhook payloads</div>
                  <div>• <code>exotel/</code> — Exotel callback payloads</div>
                </div>
                <p className="text-xs text-slate-500 mt-1">Location is per agent: /data/&lt;agent_slug&gt;/ (e.g. /data/giva/, /data/gsdm/).</p>
              </div>
            </div>

            <div className="bg-slate-50 rounded-lg p-4 space-y-3">
              <h3 className="text-sm font-semibold text-slate-700">Post-Call Actions</h3>
              <div className="text-sm text-slate-500 space-y-1">
                <div className="flex items-center gap-2">
                  <span className="w-2 h-2 bg-emerald-500 rounded-full"></span>
                  Save transcript to file
                </div>
                <div className="flex items-center gap-2">
                  <span className="w-2 h-2 bg-emerald-500 rounded-full"></span>
                  Generate & save RxOne payload
                </div>
                <div className="flex items-center gap-2">
                  <span className="w-2 h-2 bg-emerald-500 rounded-full"></span>
                  Generate & save Exotel payload
                </div>
                <div className="flex items-center gap-2">
                  <span className="w-2 h-2 bg-emerald-500 rounded-full"></span>
                  Push to Admin UI database
                </div>
              </div>
            </div>
          </div>
        </Card>
      )}

      {/* RxOne Payload Template Tab */}
      {activeTab === "si" && (
        <Card className="p-6 space-y-5">
          <div className="flex items-start justify-between">
            <div>
              <h2 className="text-lg font-semibold text-slate-900">RxOne Payload Template</h2>
              <p className="mt-1 text-sm text-slate-500">
                JSON structure for RxOne webhook payload (sent to your endpoint after each call). Use placeholders like{" "}
                <code className="bg-slate-100 px-1 rounded">{"{call_sid}"}</code>,{" "}
                <code className="bg-slate-100 px-1 rounded">{"{user_id}"}</code>,{" "}
                <code className="bg-slate-100 px-1 rounded">{"{agent_id}"}</code>,{" "}
                <code className="bg-slate-100 px-1 rounded">{"{caller_name}"}</code>,{" "}
                <code className="bg-slate-100 px-1 rounded">{"{transcript_summary}"}</code>. meta.raw_data can hold the full Exotel start event.
              </p>
            </div>
            <Button variant="secondary" onClick={resetSiTemplate} className="text-xs">
              Reset to Default
            </Button>
          </div>

          {/* Webhook Endpoint Configuration (per agent: endpoint URL and Bearer can differ per voice agent) */}
          <div className="bg-indigo-50 border border-indigo-200 rounded-lg p-4 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h4 className="text-sm font-semibold text-indigo-800">Webhook Configuration</h4>
                <p className="text-xs text-indigo-600 mt-0.5">Endpoint URL and Authorization (Bearer) are for this agent only. Set the correct values for each voice agent (GIVA, GSDM, Artemis, etc.).</p>
              </div>
              <Button
                variant="secondary"
                onClick={handleTestSiWebhook}
                disabled={siTestLoading || !siEndpointUrl}
                className="text-xs"
              >
                {siTestLoading ? "Testing..." : "🧪 Test Webhook"}
              </Button>
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-indigo-700 mb-1">
                  RxOne User ID
                </label>
                <Input
                  value={rxoneUserId}
                  onChange={(e) => setRxoneUserId(e.target.value)}
                  placeholder="bf340db3-512a-456f-be1f-d1dbd3ca93a6"
                  className="text-sm font-mono"
                />
                <p className="mt-1 text-xs text-indigo-600">
                  Sent as user_id in RxOne payload (same for all agents)
                </p>
              </div>
              <div>
                <label className="block text-xs font-medium text-indigo-700 mb-1">
                  RxOne Agent ID
                </label>
                <Input
                  value={rxoneAgentId}
                  onChange={(e) => setRxoneAgentId(e.target.value)}
                  placeholder="e.g. 6978b2ea64b7d02ee9042b25"
                  className="text-sm font-mono"
                />
                <p className="mt-1 text-xs text-indigo-600">
                  Sent as agent_id in RxOne payload (unique per agent)
                </p>
              </div>
            </div>
            <div className="grid gap-4 md:grid-cols-3">
              <div>
                <label className="block text-xs font-medium text-indigo-700 mb-1">
                  Customer Name <span className="text-red-500">*</span>
                </label>
                <Input
                  value={siCustomerName}
                  onChange={(e) => setSiCustomerName(e.target.value)}
                  placeholder="RxOne"
                  className="text-sm"
                />
                <p className="mt-1 text-xs text-indigo-600">
                  Account identifier passed in payload (e.g., &quot;RxOne&quot;, &quot;GIVA&quot;)
                </p>
              </div>
              <div>
                <label className="block text-xs font-medium text-indigo-700 mb-1">
                  RxOne Endpoint URL
                </label>
                <Input
                  value={siEndpointUrl}
                  onChange={(e) => setSiEndpointUrl(e.target.value)}
                  placeholder="https://prod-us.rxone.app/api/fast/rova/webhook/save/interaction"
                  className="text-sm"
                />
                <p className="mt-1 text-xs text-indigo-600">
                  POST request will be sent here after each call
                </p>
              </div>
              <div>
                <label className="block text-xs font-medium text-indigo-700 mb-1">
                  Authorization Header
                </label>
                <Input
                  value={siAuthHeader}
                  onChange={(e) => setSiAuthHeader(e.target.value)}
                  placeholder="Bearer &lt;token&gt; or Basic &lt;token&gt;"
                  className="text-sm font-mono"
                />
                <p className="mt-1 text-xs text-indigo-600">
                  Sent as Authorization header (e.g., &quot;Bearer xxx&quot;) for this agent&apos;s RxOne endpoint
                </p>
              </div>
            </div>

            {/* Test Result */}
            {siTestResult && (
              <div className={`rounded-lg p-4 space-y-3 ${
                siTestResult.success 
                  ? "bg-emerald-50 border border-emerald-200" 
                  : "bg-red-50 border border-red-200"
              }`}>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className={`text-lg ${siTestResult.success ? "text-emerald-600" : "text-red-600"}`}>
                      {siTestResult.success ? "✅" : "❌"}
                    </span>
                    <span className={`font-semibold text-sm ${siTestResult.success ? "text-emerald-800" : "text-red-800"}`}>
                      {siTestResult.success 
                        ? `Success: ${siTestResult.status} ${siTestResult.statusText}`
                        : `Failed: ${siTestResult.error || `${siTestResult.status} ${siTestResult.statusText}`}`
                      }
                    </span>
                  </div>
                  {siTestResult.duration && (
                    <span className="text-xs text-slate-500">{siTestResult.duration}ms</span>
                  )}
                </div>

                {siTestResult.responseBody !== undefined && siTestResult.responseBody !== null && (
                  <div>
                    <div className="text-xs font-medium text-slate-600 mb-1">Response:</div>
                    <pre className="bg-white rounded p-2 text-xs overflow-auto max-h-32 border">
                      {typeof siTestResult.responseBody === "string" 
                        ? siTestResult.responseBody 
                        : JSON.stringify(siTestResult.responseBody, null, 2)
                      }
                    </pre>
                  </div>
                )}

                {siTestResult.curlCommand && (
                  <details className="text-xs">
                    <summary className="cursor-pointer text-slate-600 hover:text-slate-800">
                      View cURL command
                    </summary>
                    <pre className="mt-2 bg-slate-800 text-slate-100 rounded p-3 overflow-auto text-xs">
                      {siTestResult.curlCommand}
                    </pre>
                  </details>
                )}
              </div>
            )}
          </div>

          {/* Sample Payload Box */}
          <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-4 space-y-3">
            <div className="flex items-start justify-between">
              <div>
                <h4 className="text-sm font-semibold text-emerald-800">Paste Sample Payload</h4>
                <p className="text-xs text-emerald-600 mt-0.5">
                  Paste a real or dummy RxOne payload with sample values. The system will auto-derive the template
                  by replacing known values with dynamic placeholders. You can update this anytime to change the format.
                </p>
              </div>
              <Button
                variant="secondary"
                onClick={handleDeriveSiTemplate}
                disabled={!siSamplePayload.trim()}
                className="text-xs shrink-0 ml-3"
              >
                Derive Template
              </Button>
            </div>
            <Textarea
              value={siSamplePayload}
              onChange={(e) => { setSiSamplePayload(e.target.value); setSiDeriveResult(null); setDeriveError(null); }}
              rows={12}
              placeholder='Paste a sample RxOne payload, e.g.:\n{"call_sid":"...","user_id":"...","agent_id":"...","caller_name":"Kuna","phone":"+919556091099","call_outcome":"successful","transcript":{"summary":"..."},...}'
              className="font-mono text-xs leading-relaxed"
            />
            {/* Status indicator for RxOne sample */}
            <div className="flex items-center justify-between text-xs">
              <span className={siSamplePayload.trim() ? "text-emerald-600" : "text-slate-400"}>
                {siSamplePayload.trim() 
                  ? `✅ ${siSamplePayload.trim().length} chars — will be saved with "Save All Changes"`
                  : "⬜ Empty — paste a sample payload above"}
              </span>
              {siSamplePayload.trim() && (() => {
                try { JSON.parse(siSamplePayload); return <span className="text-emerald-600">Valid JSON ✓</span>; }
                catch { return <span className="text-red-500">⚠️ Invalid JSON — will NOT be saved</span>; }
              })()}
            </div>
            {deriveError && activeTab === "si" && (
              <div className="bg-red-50 border border-red-200 rounded px-3 py-2 text-xs text-red-700">
                {deriveError}
              </div>
            )}
            {siDeriveResult && (
              <div className="bg-emerald-100 border border-emerald-300 rounded px-3 py-2 text-xs text-emerald-800 space-y-1">
                <div className="font-medium">Template derived successfully</div>
                {siDeriveResult.autoFixes.length > 0 && (
                  <div className="text-blue-700 bg-blue-50 px-2 py-1 rounded">
                    ✨ Auto-corrected: {siDeriveResult.autoFixes.join(", ")}
                  </div>
                )}
                <div>{siDeriveResult.mapped.length} fields auto-mapped to dynamic placeholders</div>
                {siDeriveResult.literal.length > 0 && (
                  <div className="text-emerald-600">
                    {siDeriveResult.literal.length} fields kept as literal values: {siDeriveResult.literal.join(", ")}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
            <h4 className="text-sm font-semibold text-blue-800 mb-2">Available Placeholders (RxOne payload)</h4>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-2 text-xs text-blue-700">
              <code>{"{call_sid}"}</code>
              <code>{"{user_id}"}</code>
              <code>{"{agent_id}"}</code>
              <code>{"{caller_name}"}</code>
              <code>{"{customer_number}"}</code>
              <code>{"{call_purpose}"}</code>
              <code>{"{completion_status}"}</code>
              <code>{"{transcript_summary}"}</code>
              <code>{"{start_time}"}</code>
              <code>{"{end_time}"}</code>
              <code>{"{duration_sec}"}</code>
              <code>{"{recording_url}"}</code>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-2">
              RxOne Payload Template
              <span className="text-xs text-slate-400 font-normal ml-2">
                (call_sid, user_id, agent_id, caller_name, phone, transcript, meta.raw_data; auto-derived from sample or editable)
              </span>
            </label>
            <PayloadTextarea
              value={siPayloadTemplate}
              onChangeDebounced={setSiPayloadTemplate}
              valueRef={siPayloadRef}
              rows={25}
              placeholder='{"call_sid":"...","user_id":"...","agent_id":"...","caller_name":"...","phone":"...","call_outcome":"...","transcript":{"summary":"...","segments":[]},"meta":{"channel":"voice_ai","source":"artemis_telephony","raw_data":{}}}'
              className="font-mono text-xs leading-relaxed"
            />
          </div>
        </Card>
      )}

      {/* Exotel Payload Template Tab */}
      {activeTab === "waybeo" && (
        <Card className="p-6 space-y-5">
          <div className="flex items-start justify-between">
            <div>
              <h2 className="text-lg font-semibold text-slate-900">Exotel Payload Template</h2>
              <p className="mt-1 text-sm text-slate-500">
                Exotel start event (event: &quot;start&quot;) with stream_sid, call_sid, account_sid, from, to, media_format. This is what Exotel sends when the stream starts. The full object can be stored in RxOne payload meta.raw_data.
              </p>
            </div>
            <Button variant="secondary" onClick={resetWaybeoTemplate} className="text-xs">
              Reset to Default
            </Button>
          </div>

          {/* Exotel webhook reference (per agent) */}
          <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 space-y-4">
            <div>
              <h4 className="text-sm font-semibold text-amber-800">Exotel start event (incoming)</h4>
              <p className="text-xs text-amber-600 mt-0.5">Endpoint URL and Authorization (Bearer) are for this agent. Set per voice agent if different.</p>
            </div>
            <p className="text-xs text-amber-700">
              Exotel sends a start event with event, stream_sid, sequence_number and start (call_sid, account_sid, from, to, media_format). This template matches that structure; the full object can be stored in RxOne payload meta.raw_data.
            </p>
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-amber-700 mb-1">
                  Exotel / Callback Endpoint URL
                </label>
                <Input
                  value={waybeoEndpointUrl}
                  onChange={(e) => setWaybeoEndpointUrl(e.target.value)}
                  placeholder="https://your-server.com/exotel-callback"
                  className="text-sm"
                />
                <p className="mt-1 text-xs text-amber-600">
                  Optional: endpoint that receives Exotel webhook (for reference)
                </p>
              </div>
              <div>
                <label className="block text-xs font-medium text-amber-700 mb-1">
                  Authorization Header
                </label>
                <Input
                  value={waybeoAuthHeader}
                  onChange={(e) => setWaybeoAuthHeader(e.target.value)}
                  placeholder="Bearer your-token"
                  className="text-sm font-mono"
                />
                <p className="mt-1 text-xs text-amber-600">
                  If Exotel sends Authorization header
                </p>
              </div>
            </div>

            {/* Test Result */}
            {waybeoTestResult && (
              <div className={`rounded-lg p-4 space-y-3 ${
                waybeoTestResult.success 
                  ? "bg-emerald-50 border border-emerald-200" 
                  : "bg-red-50 border border-red-200"
              }`}>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className={`text-lg ${waybeoTestResult.success ? "text-emerald-600" : "text-red-600"}`}>
                      {waybeoTestResult.success ? "✅" : "❌"}
                    </span>
                    <span className={`font-semibold text-sm ${waybeoTestResult.success ? "text-emerald-800" : "text-red-800"}`}>
                      {waybeoTestResult.success 
                        ? `Success: ${waybeoTestResult.status} ${waybeoTestResult.statusText}`
                        : `Failed: ${waybeoTestResult.error || `${waybeoTestResult.status} ${waybeoTestResult.statusText}`}`
                      }
                    </span>
                  </div>
                  {waybeoTestResult.duration && (
                    <span className="text-xs text-slate-500">{waybeoTestResult.duration}ms</span>
                  )}
                </div>

                {waybeoTestResult.responseBody !== undefined && waybeoTestResult.responseBody !== null && (
                  <div>
                    <div className="text-xs font-medium text-slate-600 mb-1">Response:</div>
                    <pre className="bg-white rounded p-2 text-xs overflow-auto max-h-32 border">
                      {typeof waybeoTestResult.responseBody === "string" 
                        ? waybeoTestResult.responseBody 
                        : JSON.stringify(waybeoTestResult.responseBody, null, 2)
                      }
                    </pre>
                  </div>
                )}

                {waybeoTestResult.curlCommand && (
                  <details className="text-xs">
                    <summary className="cursor-pointer text-slate-600 hover:text-slate-800">
                      View cURL command
                    </summary>
                    <pre className="mt-2 bg-slate-800 text-slate-100 rounded p-3 overflow-auto text-xs">
                      {waybeoTestResult.curlCommand}
                    </pre>
                  </details>
                )}
              </div>
            )}
          </div>

          {/* Sample Payload Box - Exotel */}
          <div className="bg-teal-50 border border-teal-200 rounded-lg p-4 space-y-3">
            <div className="flex items-start justify-between">
              <div>
                <h4 className="text-sm font-semibold text-teal-800">Paste Sample Exotel Payload</h4>
                <p className="text-xs text-teal-600 mt-0.5">
                  Paste a real Exotel start event payload. The system will auto-derive the template
                  by replacing known values with dynamic placeholders. You can update this anytime to match Exotel&apos;s format.
                </p>
              </div>
              <Button
                variant="secondary"
                onClick={handleDeriveWaybeoTemplate}
                disabled={!waybeoSamplePayload.trim()}
                className="text-xs shrink-0 ml-3"
              >
                Derive Template
              </Button>
            </div>
            <Textarea
              value={waybeoSamplePayload}
              onChange={(e) => { setWaybeoSamplePayload(e.target.value); setWaybeoDeriveResult(null); setDeriveError(null); }}
              rows={12}
              placeholder='Paste Exotel start event JSON, e.g.:\n{"event":"start","stream_sid":"...","start":{"call_sid":"...","from":"09556091099","to":"01143146492","media_format":{"encoding":"base64","sample_rate":"8000"}}}'
              className="font-mono text-xs leading-relaxed"
            />
            {/* Status indicator for Exotel sample */}
            <div className="flex items-center justify-between text-xs">
              <span className={waybeoSamplePayload.trim() ? "text-teal-600" : "text-slate-400"}>
                {waybeoSamplePayload.trim()
                  ? `✅ ${waybeoSamplePayload.trim().length} chars — will be saved with "Save All Changes"`
                  : "⬜ Empty — paste a sample payload above"}
              </span>
              {waybeoSamplePayload.trim() && (() => {
                try { JSON.parse(waybeoSamplePayload); return <span className="text-teal-600">Valid JSON ✓</span>; }
                catch { return <span className="text-red-500">⚠️ Invalid JSON — will NOT be saved</span>; }
              })()}
            </div>
            {deriveError && activeTab === "waybeo" && (
              <div className="bg-red-50 border border-red-200 rounded px-3 py-2 text-xs text-red-700">
                {deriveError}
              </div>
            )}
            {waybeoDeriveResult && (
              <div className="bg-teal-100 border border-teal-300 rounded px-3 py-2 text-xs text-teal-800 space-y-1">
                <div className="font-medium">Template derived successfully</div>
                {waybeoDeriveResult.autoFixes.length > 0 && (
                  <div className="text-blue-700 bg-blue-50 px-2 py-1 rounded">
                    ✨ Auto-corrected: {waybeoDeriveResult.autoFixes.join(", ")}
                  </div>
                )}
                <div>{waybeoDeriveResult.mapped.length} fields auto-mapped to dynamic placeholders</div>
                {waybeoDeriveResult.literal.length > 0 && (
                  <div className="text-teal-600">
                    {waybeoDeriveResult.literal.length} fields kept as literal values: {waybeoDeriveResult.literal.join(", ")}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="bg-amber-50/50 border border-amber-100 rounded-lg p-4">
            <h4 className="text-sm font-semibold text-amber-800 mb-2">Exotel start event fields</h4>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-2 text-xs text-amber-700">
              <code>event</code>
              <code>stream_sid</code>
              <code>sequence_number</code>
              <code>start.call_sid</code>
              <code>start.account_sid</code>
              <code>start.from</code>
              <code>start.to</code>
              <code>start.media_format</code>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-2">
              Exotel Payload Template
              <span className="text-xs text-slate-400 font-normal ml-2">
                (event, stream_sid, start.call_sid, start.from, start.to, start.media_format; what Exotel sends when stream starts)
              </span>
            </label>
            <PayloadTextarea
              value={waybeoPayloadTemplate}
              onChangeDebounced={setWaybeoPayloadTemplate}
              valueRef={waybeoPayloadRef}
              rows={25}
              placeholder='{"event":"start","stream_sid":"...","sequence_number":"1","start":{"stream_sid":"...","call_sid":"...","account_sid":"rxone1","from":"09556091099","to":"01143146492","media_format":{"encoding":"base64","sample_rate":"8000","bit_rate":"128kbps"}}}'
              className="font-mono text-xs leading-relaxed"
            />
          </div>
        </Card>
      )}

      {/* Save Button - Always visible */}
      <div className="flex items-center justify-between p-4 bg-white border border-slate-200 rounded-lg sticky bottom-4">
        <div>
          {saved && (
            <span className="text-sm text-emerald-600 flex items-center gap-1.5">
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
              Saved successfully
            </span>
          )}
        </div>
        <Button onClick={handleSave} disabled={saving}>
          {saving ? "Saving..." : "Save All Changes"}
        </Button>
      </div>
    </div>
  );
}
