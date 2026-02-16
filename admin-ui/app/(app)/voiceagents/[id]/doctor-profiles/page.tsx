"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { Card } from "@/components/ui/Card";

interface DoctorProfile {
  id: string;
  doctorName: string;
  pronunciation: string | null;
  phonetic: string | null;
  vehicleType: string | null;
  department: string | null;
  fee: string | null;
  timing: unknown;
  panelTiming: string | null;
  coordinatorName: string | null;
  coordinatorContact: string | null;
  echsCghs: string | null;
  appointmentGivenBy: string | null;
  notes: string | null;
  maxAppointmentsOrRestrictions: string | null;
  keyFeatures: string | null;
  displayOrder: number;
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
}

const EMPTY_FORM = {
  doctorName: "",
  pronunciation: "",
  phonetic: "",
  vehicleType: "",
  keyFeatures: "",
  displayOrder: 0,
  isActive: true,
};

/** Format timing for display: supports string, array of strings, or array of { days, time } objects */
function formatTiming(timing: unknown): string {
  if (timing == null) return "—";
  if (typeof timing === "string") return timing;
  if (Array.isArray(timing)) {
    const parts = timing.map((entry) => {
      if (entry == null) return "";
      if (typeof entry === "string") return entry;
      if (typeof entry === "object" && entry !== null && "days" in entry && "time" in entry) {
        const e = entry as { days?: string; time?: string };
        return `${e.days ?? "—"}: ${e.time ?? "—"}`;
      }
      return typeof entry === "object" ? JSON.stringify(entry) : String(entry);
    });
    return parts.filter(Boolean).join(" • ") || "—";
  }
  if (typeof timing === "object") {
    const o = timing as Record<string, unknown>;
    if (o.days != null && o.time != null) return `${o.days}: ${o.time}`;
    return JSON.stringify(timing);
  }
  return String(timing);
}

export default function DoctorProfilesPage() {
  const params = useParams();
  const [doctors, setDoctors] = useState<DoctorProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");

  const loadDoctors = useCallback(async () => {
    try {
      const res = await fetch(`/api/voiceagents/${params.id}/doctor-profiles`);
      if (res.ok) {
        const data = await res.json();
        setDoctors(data);
      }
    } catch (err) {
      console.error("Failed to load doctor profiles:", err);
    }
  }, [params.id]);

  useEffect(() => {
    loadDoctors().finally(() => setLoading(false));
  }, [loadDoctors]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSaving(true);
    try {
      const res = await fetch(`/api/voiceagents/${params.id}/doctor-profiles`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...form,
          displayOrder: form.displayOrder ?? doctors.length,
        }),
      });
      if (res.ok) {
        setForm(EMPTY_FORM);
        setShowForm(false);
        await loadDoctors();
      } else {
        const data = await res.json();
        setError(data.error || "Failed to add doctor");
      }
    } catch {
      setError("Network error");
    }
    setSaving(false);
  };

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingId) return;
    setError(null);
    setSaving(true);
    try {
      const res = await fetch(
        `/api/voiceagents/${params.id}/doctor-profiles/${editingId}`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(form),
        }
      );
      if (res.ok) {
        setForm(EMPTY_FORM);
        setEditingId(null);
        setShowForm(false);
        await loadDoctors();
      } else {
        const data = await res.json();
        setError(data.error || "Failed to update doctor");
      }
    } catch {
      setError("Network error");
    }
    setSaving(false);
  };

  const handleEdit = (d: DoctorProfile) => {
    setEditingId(d.id);
    setForm({
      doctorName: d.doctorName,
      pronunciation: d.pronunciation || "",
      phonetic: d.phonetic || "",
      vehicleType: d.vehicleType || "",
      keyFeatures: d.keyFeatures || "",
      displayOrder: d.displayOrder,
      isActive: d.isActive,
    });
    setShowForm(true);
    setError(null);
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Are you sure you want to delete this doctor profile?")) return;
    setDeletingId(id);
    try {
      const res = await fetch(
        `/api/voiceagents/${params.id}/doctor-profiles/${id}`,
        { method: "DELETE" }
      );
      if (res.ok) await loadDoctors();
    } catch (err) {
      console.error("Failed to delete doctor:", err);
    }
    setDeletingId(null);
  };

  const handleCancel = () => {
    setShowForm(false);
    setEditingId(null);
    setForm(EMPTY_FORM);
    setError(null);
  };

  const filteredDoctors = doctors.filter(
    (d) =>
      d.doctorName.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (d.department || "").toLowerCase().includes(searchTerm.toLowerCase())
  );
  const activeCount = doctors.filter((d) => d.isActive).length;

  if (loading) return <p className="text-slate-500">Loading doctor profiles...</p>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Doctor Profiles</h2>
          <p className="text-sm text-slate-500">
            {activeCount} active profile{activeCount !== 1 ? "s" : ""} &middot;
            Auto-injected into system instructions (e.g. Artemis Demo)
          </p>
        </div>
        <Button
          onClick={() => {
            setShowForm(true);
            setEditingId(null);
            setForm({ ...EMPTY_FORM, displayOrder: doctors.length });
          }}
        >
          + Add Doctor
        </Button>
      </div>

      <div className="flex items-center gap-3">
        <Input
          type="search"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          placeholder="Search by doctor name or department..."
          className="max-w-sm"
        />
        {searchTerm && (
          <span className="text-sm text-slate-500">
            {filteredDoctors.length} of {doctors.length} profile{doctors.length !== 1 ? "s" : ""}
          </span>
        )}
      </div>

      {showForm && (
        <Card className="p-6 border-indigo-200 bg-indigo-50/30">
          <h3 className="text-sm font-semibold text-slate-800 mb-4">
            {editingId ? "Edit Doctor" : "Add New Doctor"}
          </h3>
          {error && (
            <div className="mb-4 rounded-md bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700">
              {error}
            </div>
          )}
          <form onSubmit={editingId ? handleUpdate : handleAdd} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Doctor Name *</label>
                <Input
                  value={form.doctorName}
                  onChange={(e) => setForm({ ...form, doctorName: e.target.value })}
                  placeholder="e.g. Dr. Sharma"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Pronunciation</label>
                <Input
                  value={form.pronunciation}
                  onChange={(e) => setForm({ ...form, pronunciation: e.target.value })}
                  placeholder="Optional"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Display Order</label>
                <Input
                  type="number"
                  value={form.displayOrder}
                  onChange={(e) =>
                    setForm({ ...form, displayOrder: parseInt(e.target.value) || 0 })
                  }
                  min={0}
                />
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Key Features / Notes</label>
              <Textarea
                value={form.keyFeatures}
                onChange={(e) => setForm({ ...form, keyFeatures: e.target.value })}
                rows={3}
                placeholder="Specialisation, OPD days, etc."
              />
            </div>
            <div className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.isActive}
                onChange={(e) => setForm({ ...form, isActive: e.target.checked })}
                className="rounded border-slate-300"
              />
              <span className="text-sm text-slate-700">Active (Visible to Bot)</span>
            </div>
            <div className="flex justify-end gap-3 pt-2">
              <Button type="button" onClick={handleCancel} className="bg-slate-100 text-slate-700 hover:bg-slate-200">
                Cancel
              </Button>
              <Button type="submit" disabled={saving || !form.doctorName.trim()}>
                {saving ? "Saving..." : editingId ? "Update" : "Add Doctor"}
              </Button>
            </div>
          </form>
        </Card>
      )}

      <div className="space-y-4">
        {filteredDoctors.map((d) => (
          <Card key={d.id} className={`p-5 ${!d.isActive ? "opacity-60" : ""}`}>
            <div className="flex items-start justify-between">
              <div className="flex-1 space-y-2">
                <div className="flex items-center gap-3">
                  <h3 className="font-semibold text-slate-900">{d.doctorName}</h3>
                  {!d.isActive && (
                    <span className="bg-slate-100 text-slate-500 px-2 py-0.5 rounded text-[10px] font-bold uppercase">Inactive</span>
                  )}
                </div>
                <div className="flex flex-wrap gap-3 text-sm text-slate-600">
                  {d.department && <span>Dept: {d.department}</span>}
                  {d.fee != null && d.fee !== "" && <span>Fee: {d.fee}</span>}
                  {d.panelTiming && <span>Panel: {d.panelTiming}</span>}
                  {d.coordinatorName && <span>Coordinator: {d.coordinatorName}</span>}
                </div>
                {expandedId === d.id && (
                  <div className="mt-3 pt-3 border-t border-slate-100 space-y-3 text-xs text-slate-600">
                    <div className="grid gap-2">
                      <div><span className="font-medium text-slate-500">Timing (available days & time):</span></div>
                      <div className="text-slate-700">{formatTiming(d.timing)}</div>
                    </div>
                    <div><span className="font-medium text-slate-500">Panel timing:</span> {d.panelTiming || "—"}</div>
                    <div><span className="font-medium text-slate-500">Fee:</span> {d.fee || "—"}</div>
                    <div><span className="font-medium text-slate-500">Coordinator:</span> {d.coordinatorName || "—"} {d.coordinatorContact ? `(${d.coordinatorContact})` : ""}</div>
                    <div><span className="font-medium text-slate-500">ECHS/CGHS:</span> {d.echsCghs || "—"}</div>
                    <div className="pt-2 border-t border-slate-100">
                      <div className="font-medium text-slate-500 mb-1">Appointment</div>
                      <div className="grid gap-1 pl-0">
                        <div><span className="text-slate-500">Given by:</span> {d.appointmentGivenBy || "—"}</div>
                        <div><span className="text-slate-500">Notes:</span> {d.notes || "—"}</div>
                        <div><span className="text-slate-500">Max appointments / restrictions:</span> {d.maxAppointmentsOrRestrictions || "—"}</div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
              <div className="flex items-center gap-2 ml-4">
                <button
                  type="button"
                  onClick={() => setExpandedId(expandedId === d.id ? null : d.id)}
                  className="text-xs text-indigo-600 hover:text-indigo-800 font-medium"
                >
                  {expandedId === d.id ? "Hide details" : "Show details"}
                </button>
                <button onClick={() => handleEdit(d)} className="text-xs text-indigo-600 hover:text-indigo-800 font-medium">Edit</button>
                <button onClick={() => handleDelete(d.id)} disabled={deletingId === d.id} className="text-xs text-red-500 hover:text-red-700 font-medium">Delete</button>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
