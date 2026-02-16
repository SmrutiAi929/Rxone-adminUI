"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { useSession } from "next-auth/react";

interface ExtractedField {
  fieldName: string;
  fieldLabel: string;
  value: string;
  attempts: number;
  attemptsDetails: string | unknown[] | null;
  remarks: string | null;
  needsReview: boolean;
}

interface CallForReview {
  id: string;
  callId: string | null;
  voiceAgent: { id: string; name: string; slug: string } | null;
  startedAt: string;
  endedAt: string | null;
  durationSec: number | null;
  outcome: string | null;
  sentiment: string | null;
  reviewStatus: string;
  extractedFields: ExtractedField[];
  fieldsNeedingReview: number;
  totalFields: number;
  dataQualityScore: number;
  existingLabels: number;
}

interface DataLabelForm {
  fieldName: string;
  fieldLabel: string;
  originalValue: string;
  correctedValue: string;
  correctionReason: string;
  isCorrect: boolean;
  attemptNumber: number;
  notes: string;
}

export default function HumanReviewPage() {
  const params = useParams();
  const { data: session } = useSession();
  const [calls, setCalls] = useState<CallForReview[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedCall, setSelectedCall] = useState<CallForReview | null>(null);
  const [labels, setLabels] = useState<Record<string, DataLabelForm>>({});
  const [submitting, setSubmitting] = useState(false);
  const [statusFilter, setStatusFilter] = useState("PENDING");

  const fetchCallsForReview = async () => {
    setLoading(true);
    try {
      const queryParams = new URLSearchParams({
        voiceAgentId: params.id as string,
        status: statusFilter,
        limit: "50",
      });
      const res = await fetch(`/api/calls/review?${queryParams}`);
      const data = await res.json();
      setCalls(data.calls || []);
    } catch (error) {
      console.error("Error fetching calls:", error);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchCallsForReview();
  }, [params.id, statusFilter]);

  const handleSelectCall = (call: CallForReview) => {
    setSelectedCall(call);
    const initial: Record<string, DataLabelForm> = {};
    call.extractedFields.forEach((field) => {
      initial[field.fieldName] = {
        fieldName: field.fieldName,
        fieldLabel: field.fieldLabel,
        originalValue: field.value || "",
        correctedValue: field.value || "",
        correctionReason: "",
        isCorrect: !!field.value?.trim() && field.attempts === 1,
        attemptNumber: field.attempts,
        notes: "",
      };
    });
    setLabels(initial);
  };

  const handleLabelChange = (
    fieldName: string,
    key: keyof DataLabelForm,
    value: string | number | boolean
  ) => {
    setLabels((prev) => ({
      ...prev,
      [fieldName]: { ...prev[fieldName], [key]: value },
    }));
  };

  const handleSubmitLabels = async () => {
    if (!selectedCall) return;

    setSubmitting(true);
    try {
      const labelsToSubmit = Object.values(labels).filter(
        (label) =>
          label.correctedValue !== label.originalValue ||
          !label.isCorrect
      );

      if (labelsToSubmit.length === 0) {
        alert("No changes to submit. Correct at least one field or mark as correct.");
        setSubmitting(false);
        return;
      }

      const res = await fetch(`/api/calls/${selectedCall.id}/labels`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          labels: labelsToSubmit.map((l) => ({
            fieldName: l.fieldName,
            fieldLabel: l.fieldLabel,
            originalValue: l.originalValue,
            correctedValue: l.correctedValue,
            correctionReason: l.correctionReason || undefined,
            isCorrect: l.isCorrect,
            attemptNumber: l.attemptNumber,
            notes: l.notes || undefined,
          })),
          labeledBy: (session?.user as { email?: string })?.email || "anonymous",
        }),
      });

      const data = await res.json();
      if (data.success) {
        setSelectedCall(null);
        fetchCallsForReview();
      } else {
        alert("Failed to submit labels: " + (data.error || "Unknown error"));
      }
    } catch (error) {
      console.error("Error submitting labels:", error);
      alert("Failed to submit labels");
    }
    setSubmitting(false);
  };

  const handleMarkAsNoIssues = async (callId: string) => {
    try {
      const res = await fetch("/api/calls/review", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          callSessionId: callId,
          reviewStatus: "NO_ISSUES",
          reviewedBy: (session?.user as { email?: string })?.email || "anonymous",
        }),
      });
      if (res.ok) fetchCallsForReview();
    } catch (error) {
      console.error("Error updating status:", error);
    }
  };

  const formatDuration = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}m ${secs}s`;
  };

  const getQualityColor = (score: number) => {
    if (score >= 80) return "text-green-600";
    if (score >= 60) return "text-amber-600";
    return "text-red-600";
  };

  const getAttemptBadge = (attempts: number) => {
    if (attempts === 1) return <span className="text-green-600 font-medium">✓ 1st</span>;
    if (attempts === 2) return <span className="text-amber-600 font-medium">⚠ 2nd</span>;
    if (attempts >= 3) return <span className="text-red-600 font-medium">⚠ 3rd+</span>;
    return <span className="text-slate-400">✗ None</span>;
  };

  const formatAttemptsDetails = (details: string | unknown[] | null) => {
    if (details == null) return null;
    if (typeof details === "string") return details;
    if (Array.isArray(details) && details.length > 0) {
      const first = details[0] as Record<string, unknown>;
      if (first && typeof first === "object" && "start_time" in first) {
        return `1st: ${(first as { start_time?: string }).start_time ?? ""}`;
      }
    }
    return null;
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Human Review</h1>
        <p className="text-sm text-slate-500 mt-1">
          Review and label data extractions to improve VoiceAgent accuracy.
        </p>
      </div>

      <div className="flex items-center gap-2">
        <label className="text-sm text-slate-600">Status:</label>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 border border-slate-300 rounded-md text-sm"
        >
          <option value="PENDING">Pending Review</option>
          <option value="IN_REVIEW">In Review</option>
          <option value="REVIEWED">Reviewed</option>
        </select>
      </div>

      {!selectedCall && (
        <Card className="p-5">
          <h2 className="font-medium text-slate-800 mb-4">
            Calls Needing Review ({calls.length})
          </h2>
          {loading ? (
            <p className="text-slate-500">Loading...</p>
          ) : calls.length === 0 ? (
            <p className="text-slate-500">No calls need review.</p>
          ) : (
            <ul className="space-y-3">
              {calls.map((call) => (
                <li
                  key={call.id}
                  className="flex flex-wrap items-center justify-between gap-2 p-3 border border-slate-200 rounded-lg"
                >
                  <div>
                    <span className="font-mono text-sm">{call.callId ?? call.id}</span>
                    <span className={`ml-2 text-sm font-medium ${getQualityColor(call.dataQualityScore)}`}>
                      {call.dataQualityScore}% Quality
                    </span>
                    <span className="ml-2 text-slate-500 text-sm">
                      {call.fieldsNeedingReview}/{call.totalFields} fields need review
                    </span>
                  </div>
                  <div className="text-slate-500 text-sm">
                    {new Date(call.startedAt).toLocaleString()} · {formatDuration(call.durationSec ?? 0)}
                  </div>
                  <div className="flex gap-2 w-full sm:w-auto">
                    {call.extractedFields.slice(0, 4).map((field) => (
                      <span key={field.fieldName} className="text-xs text-slate-600">
                        {field.fieldLabel}: {field.value?.trim() || "—"} {getAttemptBadge(field.attempts)}
                      </span>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    <Button variant="primary" onClick={() => handleSelectCall(call)}>
                      Review
                    </Button>
                    <Button variant="secondary" onClick={() => handleMarkAsNoIssues(call.id)}>
                      No Issues
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      {selectedCall && (
        <Card className="p-5">
          <h2 className="font-medium text-slate-800 mb-4">
            Reviewing Call: {selectedCall.callId ?? selectedCall.id}
          </h2>
          <p className="text-sm text-slate-500 mb-4">
            {new Date(selectedCall.startedAt).toLocaleString()} · {formatDuration(selectedCall.durationSec ?? 0)}
          </p>

          <div className="flex gap-2 mb-6">
            <Button variant="secondary" onClick={() => setSelectedCall(null)}>
              ← Back to List
            </Button>
          </div>

          <div className="space-y-4">
            {selectedCall.extractedFields.map((field) => {
              const label = labels[field.fieldName];
              if (!label) return null;

              return (
                <div key={field.fieldName} className="border border-slate-200 rounded-lg p-4 space-y-2">
                  <div className="flex items-center gap-2">
                    <span className="font-medium">{field.fieldLabel}</span>
                    {getAttemptBadge(field.attempts)}
                    {field.remarks && (
                      <span className="text-slate-500 text-sm">({field.remarks})</span>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={label.isCorrect}
                      onChange={(e) => handleLabelChange(field.fieldName, "isCorrect", e.target.checked)}
                      className="w-4 h-4"
                    />
                    <span className="text-sm">Original is correct</span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <div>
                      <label className="block text-xs text-slate-500 mb-1">Original Value</label>
                      <Input value={label.originalValue} readOnly className="bg-slate-50" />
                    </div>
                    <div>
                      <label className="block text-xs text-slate-500 mb-1">Corrected Value *</label>
                      <Input
                        value={label.correctedValue}
                        onChange={(e) => handleLabelChange(field.fieldName, "correctedValue", e.target.value)}
                        className={!label.isCorrect ? "border-green-500" : ""}
                      />
                    </div>
                  </div>
                  {!label.isCorrect && (
                    <>
                      <div>
                        <label className="block text-xs text-slate-500 mb-1">Correction Reason</label>
                        <select
                          value={label.correctionReason}
                          onChange={(e) => handleLabelChange(field.fieldName, "correctionReason", e.target.value)}
                          className="w-full px-3 py-2 border border-slate-300 rounded-md text-sm"
                        >
                          <option value="">Select reason...</option>
                          <option value="misheard">Misheard / Speech recognition error</option>
                          <option value="pronunciation">Pronunciation issue</option>
                          <option value="accent">Accent / dialect issue</option>
                          <option value="noise">Background noise</option>
                          <option value="unclear">Unclear speech</option>
                          <option value="context">Context misunderstanding</option>
                          <option value="other">Other</option>
                        </select>
                      </div>
                      <div>
                        <label className="block text-xs text-slate-500 mb-1">Additional Notes (optional)</label>
                        <Textarea
                          value={label.notes}
                          onChange={(e) => handleLabelChange(field.fieldName, "notes", e.target.value)}
                          rows={2}
                          placeholder="Add context about what the user said..."
                          className="w-full px-3 py-2 border border-slate-300 rounded-md text-sm"
                        />
                      </div>
                    </>
                  )}
                  {formatAttemptsDetails(field.attemptsDetails) && (
                    <p className="text-xs text-slate-500">
                      Attempt History: {formatAttemptsDetails(field.attemptsDetails)}
                    </p>
                  )}
                </div>
              );
            })}
          </div>

          <div className="flex gap-2 mt-6">
            <Button variant="secondary" onClick={() => setSelectedCall(null)}>
              Cancel
            </Button>
            <Button variant="primary" onClick={handleSubmitLabels} disabled={submitting}>
              {submitting ? "Submitting..." : "Submit Labels"}
            </Button>
          </div>
        </Card>
      )}
    </div>
  );
}
